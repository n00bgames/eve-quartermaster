from typing import Annotated, Literal, get_args
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.schemas.integration_key import Scope

Snowflake = Annotated[str, Field(pattern=r'^[0-9]{17,20}$')]


class Strict(BaseModel):model_config=ConfigDict(extra='forbid')


class BotConfigInput(Strict):
    enabled: bool=False
    application_id: str=Field('',pattern=r'^$|^[0-9]{17,20}$')
    public_key: str=Field('',pattern=r'^$|^[0-9a-fA-F]{64}$')
    bot_token: str | None=Field(None,min_length=1,max_length=256)
    public_api_key: str | None=Field(None,min_length=1,max_length=150)
    clear_bot_token: bool=False
    clear_public_api_key: bool=False
    allow_personal_dms: bool=True


class Rule(Strict):
    enabled: bool=False
    role_ids: list[Snowflake]=Field(default_factory=list,max_length=100)
    channel_ids: list[Snowflake]=Field(default_factory=list,max_length=100)


class GuildInput(Strict):
    guild_id: Snowflake
    label: str=Field(min_length=1,max_length=80)
    enabled: bool=False
    allow_public_results: bool=False
    command_rules: dict[str,Rule]=Field(default_factory=dict,max_length=25)


class PairInput(Strict):
    scopes: list[Scope]=Field(min_length=1,max_length=len(get_args(Scope)))

    @model_validator(mode='after')
    def unique_scopes(self):
        if len(self.scopes)!=len(set(self.scopes)):raise ValueError('Choose each scope once')
        return self


class WatchInput(Strict):
    guild_id: Snowflake
    channel_id: Snowflake
    label: str=Field(min_length=1,max_length=80)
    kind: Literal['character_kills','corporation_kills','market']
    enabled: bool=False
    interval_minutes: int=Field(60,ge=5,le=1440,strict=True)
    character_name: str=Field('',max_length=255)
    corporation_name: str=Field('',max_length=255)
    type_id: int | None=Field(None,gt=0,le=2147483647,strict=True)
    hub: Literal['jita','amarr','hek','dodixie','rens']='jita'
    side: Literal['buy','sell']='sell'
    direction: Literal['change','above','below']='change'
    threshold: float | None=Field(None,gt=0,le=1e15,allow_inf_nan=False)
    change_percent: float=Field(5,ge=.1,le=1000,allow_inf_nan=False)

    @model_validator(mode='after')
    def valid_target(self):
        if self.kind=='character_kills' and not self.character_name.strip():raise ValueError('Enter the exact character name')
        if self.kind=='corporation_kills' and not self.corporation_name.strip():raise ValueError('Enter the exact corporation name')
        if self.kind=='market' and not self.type_id:raise ValueError('Choose an SDE item')
        if self.kind=='market' and self.direction in ['above','below'] and self.threshold is None:raise ValueError('Enter a price threshold')
        return self
