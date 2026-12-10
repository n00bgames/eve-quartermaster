# EQMBot — EQM 2.6.1

EQMBot adds Discord slash commands backed by EQM’s scoped integration API, with Settings administration, personal account pairing and public corporation/market watches. Released in 2.6.1. Discord activation requires your own application credentials and server policies; installation defaults to paused. Apply migrations **0117_integration_keys → 0118_eqmbot** with the matching app when releasing.

## Activate on the Windows Docker host

1. Create a Discord application in the [Developer Portal](https://discord.com/developers/applications). Obtain its Application ID, General Information public key and bot token. Keep the token private.
2. Preserve EQM’s existing `TOKEN_ENCRYPTION_KEY` and supply it to both backend and bot worker. It protects stored EVE credentials as well as bot/link credentials. Preserve it in migration/backups; do not casually generate a replacement. `FRONTEND_URL` must be the externally reachable HTTPS EQM URL. Settings displays the resulting callback, normally `https://YOUR_EQM_HOST/api/eqmbot/interactions`.
3. After an authorized deployment/migration, start the optional dedicated worker from your existing production Compose project/environment. On this installation:

   ```powershell
   docker compose -p eqm-home --profile eqmbot up -d --build eqmbot-worker
   ```

   Keep any environment/override files you normally use. Add `COMPOSE_PROFILES=eqmbot` to the host’s private `.env` (preserving other enabled profiles) so later normal updates also rebuild the bot worker. There is no new inbound port; Caddy serves the existing HTTPS API. The `eqmbot` queue separates commands from long SDE imports. The API dispatcher recovers pending work every 15 seconds; commands expire after six minutes if a worker cannot complete them. The worker restart policy is `unless-stopped`.
4. Open **Settings → EQMBot → Manage EQMBot** as Host/Admin. Save Application ID, public key and bot token while paused. Paste the displayed interactions endpoint into Discord’s application configuration. Signed PING validation works while paused. EQM verifies Ed25519 signatures over timestamp + raw body, rejecting stale/invalid requests. [Discord interaction delivery](https://github.com/discord/discord-api-docs/blob/main/developers/interactions/overview.mdx).
   The bot does not need a Gateway connection or online presence to pass this check. Save its Application ID and public key in EQM first; the bot may remain paused and needs no bot token just to answer the signed PING. Leave Linked Roles Verification URL blank: v1 uses Profile pairing rather than Discord Linked Roles. For this hosted instance, use the public [Privacy Policy](https://eqm.easyduneadmin.app/privacy-policy.html) and [Terms](https://eqm.easyduneadmin.app/terms-of-service.html) in the Developer Portal. Self-hosters must publish documents for their own operator and data practices.

5. **Generate or rotate public-tools key** stores a 90-day credential without displaying its plaintext. It grants only your currently allowed public scopes, with 60 requests/minute and 60 heavy requests/hour. Alternatively store an existing public-only integration key. Personal scopes are rejected for this shared credential. Expiry, role loss and password changes invalidate it normally; rotate when necessary.
6. **Register Discord commands** explicitly upserts only `/eqm`, preserving unrelated commands. Install the bot with `bot` and `applications.commands` scopes. Permit View Channel, Send Messages and Attach Files in intended channels. HTTP interactions need no gateway or Message Content privileged intent. [Command registration](https://github.com/discord/discord-api-docs/blob/main/developers/interactions/application-commands.mdx), [installation permissions](https://github.com/discord/discord-api-docs/blob/main/developers/platform/oauth2-and-permissions.mdx).
7. Add each server using its ID and label. Enable it and each permitted command; allow role IDs and optionally restrict channels. **Load Discord roles and channels** identifies IDs. Comma-separated IDs work. Explicitly allowing the server ID permits `@everyone`; empty roles deny access. Empty channels permit all channels in that server. Commands and new servers default disabled. Host/Admin controls configuration; possession of a server ID grants no command or personal-data access.
8. Save policies, then enable EQMBot. Test `/eqm help` and a small price/SDE query in an allowed channel. Review **Recent command processing** for pending/error jobs. Real Discord activation/permissions must be verified with your application; automated tests use synthetic signatures and mocked Discord transports.

## Commands

Use `/eqm` followed by a subcommand. Public-data results default to ephemeral replies; `public:true` shares them only when the server explicitly permits public replies. Personal commands have no sharing option and always remain ephemeral, including in servers.

| Subcommand | Use |
| --- | --- |
| `help` | Approved command list and data boundaries |
| `link code:…` | One-time code from your own EQM Profile |
| `intel name:… kind:… days:… refresh:…` | Exact entity resolution and retained public combat evidence; separately scoped bounded refresh |
| `price item:… hub:… quantity:…` | NPC-hub public quote/appraisal |
| `route origin:… destination:…` | Gate route; safer/highsec and avoidance options |
| `jump origin:… destination:… ship:…` | Public range/fuel route; waypoints, avoidance and calibration/conservation levels (default V) |
| `gatecheck origin:… destination:… hours:…` | Public activity along a gate route |
| `system name:… mode:…` | Public PvP/industrial system intel |
| `dscan text:…` | Pasted D-scan with SDE classification |
| `local text:…` | Pasted local/fleet names and public affiliations |
| `sde query:… kind:…` | Item, skill, blueprint or system search |
| `esi kind:… id:…` | Allowlisted public character/corporation/alliance/type/system metadata |
| `pi character:…` | Own cached/projected PI states; omit pilot for all eligible owned pilots |
| `planets near:… resource:… jumps:… metric:…` | Nearby resource ranking with your survey overrides |
| `planet name:…` | Full applicable resource density/index list for an exact planet |
| `skills character:… view:…` | Own queue, SP totals, categories or individual trained skills |

Ambiguity returns choices rather than silently selecting a target/pilot. Larger results include a bounded JSON attachment; results over 2 MiB ask for a narrower request. Names are escaped and automatic mentions disabled. Cache/observation timestamps remain in results. Unknown observations stay unknown. Density percentages and normalized pooled yield indices are distinct. PI/skills read existing snapshots/projections, without initiating character ESI refreshes, inferring injection history or taking in-game actions.

Commands are acknowledged before slow source work. Durable jobs encrypt their inputs and interaction tokens; Redis receives only job IDs. Completion/error/expiry clears encrypted payloads; job metadata is retained one day. [Discord deferred responses](https://github.com/discord/discord-api-docs/blob/main/developers/interactions/receiving-and-responding.mdx).

## Link your own account

Open **Profile → EQMBot account connection**, choose scopes and generate a pairing code. Default selection is your available PI, survey, skill and SDE reads; public intel/refresh is not implicitly granted. Run `/eqm link code:YOUR_CODE` from your own Discord identity within ten minutes. Use an enabled server permitting `link`, or bot DMs if allowed.

Codes are hashed, single-use and shown once. Pairing creates an encrypted owner-bound 90-day key with selected scopes, 30 requests/minute and 12 heavy requests/hour. One EQM account links to one Discord identity. Renewing with that same identity revokes the prior key; switching accounts/identities requires unlinking first. **Unlink Discord account** revokes the paired key. Integration API keys also lists/revokes it. Password/session changes, current role/section changes, ESI consent revocation, ownership transfer and collection opt-out apply normally.

Guild commands require both server role/channel permission and EQM permission. DMs use only the paired key, never the shared public fallback. Personal adapters select only characters owned by the key’s EQM account with an active same-owner ESI token containing normal dataset scopes and collection enabled. Host/Admin cannot read another account’s skills/colonies. Surveys preserve personal > shared > community precedence for the owner without exposing others’ private overrides. Permissions and identity bindings are checked again after slow work, before disclosure.

## Watches

Create explicit watches in Settings for a configured server/channel. Enable each and choose 15–1,440-minute intervals (default 60). Only the shared public credential is used; application, guild and watch must all be enabled. First successful checks establish baselines without alerts. Pausing preserves baseline; changing target/trigger resets it.

- **Corporation killboard:** resolve an exact corporation name, use normal shared refresh cooldowns and the latest 25 retained report records within seven days; send at most five new-to-the-watch records per check. This is bounded observation, not an exhaustive feed. Busy corporations can exceed coverage, and old-looking records may be newly observed.
- **Market item:** choose an SDE type, NPC hub, buy/sell side and threshold crossing or percentage change since the last successful check. Missing/zero quotes preserve baseline. This watches public quotes, not character orders or an executable transaction price.

Database leases coordinate polls and recover abandoned work. Durable delivery IDs plus Discord nonces prevent ordinary duplicate sends. A timeout/server failure after submission can be **uncertain**; those events are not automatically resent. Inspect recent deliveries and the channel. Confirmed pre-send failures can retry. Disabled/superseded watches cannot overwrite a newer cursor; failed polls preserve baselines and respect backoff. [Discord messages and nonces](https://github.com/discord/discord-api-docs/blob/main/developers/resources/message.mdx).

V1 has no private-character watches, quiet hours, general AI/chat interpretation or arbitrary ESI proxy. Deterministic slash commands require no AI key/service.

## Extend the bot

`backend/app/services/eqmbot_registry.py` declares inputs, API scopes and disclosure policy. `eqmbot_operations.py` maps commands to specific integration operations and formats responses. Settings consumes the registry automatically. To add a capability, expose a reviewed scoped API projection, register bounded inputs/handler, add authorization/privacy tests, then explicitly register commands again. New EQM endpoints never become reachable merely because their URLs exist. Private EVE tokens are never sent to Discord.

## Preview captures

Actual React components and real management API with disposable synthetic accounts and mocked Discord transport. Development component previews of the released feature, not a live Discord integration/full authenticated App. [Receipt](../static/ss/v2.6.1/eqmbot-preview/capture-receipt.json).

![Discord application settings](../static/ss/v2.6.1/eqmbot-preview/eqmbot-application-desktop.png)

![Public watch controls](../static/ss/v2.6.1/eqmbot-preview/eqmbot-watches-desktop.png)
