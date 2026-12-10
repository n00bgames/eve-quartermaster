"""Fixed Discord REST transport. Secrets never appear in errors or HTTP logs."""
import json
import logging
from urllib.parse import quote
import httpx


class SecretURLFilter(logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        return not ('/webhooks/' in message or '/interactions/' in message)


for logger_name in ['httpx','httpcore.http11','httpcore.http2','httpcore.connection','httpcore.proxy','httpcore.http_proxy','httpcore.socks_proxy']:
    logging.getLogger(logger_name).addFilter(SecretURLFilter())


class DiscordError(Exception):
    def __init__(self, status=502, retry_after=60):
        self.status = status
        self.retry_after = max(1,min(3600,int(retry_after)))
        super().__init__(f'Discord request failed ({status}); check bot permissions/configuration')


class Discord:
    def __init__(self, token):
        self.token = token
        self.client = httpx.AsyncClient(base_url='https://discord.com/api/v10',timeout=15,follow_redirects=False,trust_env=False)

    async def close(self):await self.client.aclose()

    async def request(self, method, path, payload=None, files=None):
        if not path.startswith('/') or '://' in path or '..' in path:raise DiscordError(400)
        headers = {} if path.startswith('/webhooks/') else {'Authorization':'Bot '+self.token}
        kwargs = {'headers':headers}
        if files:
            kwargs.update(data={'payload_json':json.dumps(payload)},files=files)
        elif payload is not None:kwargs['json'] = payload
        try:
            response = await self.client.request(method,path,**kwargs)
            if response.status_code==429:
                try:delay=float(response.json().get('retry_after',60))
                except (ValueError,TypeError):delay=60
                raise DiscordError(429,delay+1)
            if not 200<=response.status_code<300:raise DiscordError(response.status_code)
            return response.json() if response.content else {}
        except (httpx.HTTPError,ValueError) as exc:raise DiscordError() from None

    async def member(self,guild,user):return await self.request('GET',f'/guilds/{guild}/members/{user}')
    async def channel(self,channel):return await self.request('GET',f'/channels/{channel}')
    async def roles(self,guild):return await self.request('GET',f'/guilds/{guild}/roles')
    async def channels(self,guild):return await self.request('GET',f'/guilds/{guild}/channels')

    async def edit_response(self,application_id,token,content,attachment=None):
        payload = {'content':content[:1900],'allowed_mentions':{'parse':[]}}
        files = None
        if attachment:
            attachments=attachment if isinstance(attachment,list) else [('eqm-result.json',attachment,'application/json')]
            payload['attachments']=[{'id':i,'filename':name} for i,(name,_,_) in enumerate(attachments)]
            files={f'files[{i}]':(name,raw,mime) for i,(name,raw,mime) in enumerate(attachments)}
        return await self.request('PATCH',f'/webhooks/{application_id}/{quote(token,safe="")}/messages/@original',payload,files)

    async def send_watch(self,channel,content,nonce):
        return await self.request('POST',f'/channels/{channel}/messages',
            {'content':content[:1900],'allowed_mentions':{'parse':[]},'nonce':nonce[:25],'enforce_nonce':True})
