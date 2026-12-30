# EQMBot — EQM 2.7.0

**Organization-name repair (2.7):** report reads may now make a bounded public ESI lookup for missing corporation/alliance names. Existing public names are reused, failures retain IDs with a notice, and old snapshots remain frozen. This is separate from combat/character collection; existing permissions/scopes suffice. [Behavior and limits](releases/v2.7.0.md).

EQMBot adds Discord slash commands backed by EQM’s scoped integration API, with Settings administration, personal account pairing and public corporation/market watches. Released in 2.6.1. Discord activation requires your own application credentials and server policies; installation defaults to paused. Apply migrations **0117_integration_keys → 0118_eqmbot** with the matching app when releasing.

## Activate on the Windows Docker host

**Route-activity update (2.6.4):** both `/eqm route` and `/eqm jump` add per-system three-reported-hour jumps/ship kills/pod kills and the latest three known public killmails. [Coverage, scopes and preview](releases/v2.6.4.md). Released in 2.6.4; no new slash-command options or re-registration step.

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
| `route origin:… destination:…` | Gate route; safer/highsec and avoidance options; three-hour activity/TXT attachments |
| `jump origin:… destination:… ship:…` | Range/fuel route; waypoints, avoidance, calibration/conservation (default V); three-hour activity |
| `gatecheck origin:… destination:… hours:…` | Public activity along a gate route |
| `system name:… mode:…` | Public PvP/industrial system intel |
| `dscan text:…` | Pasted D-scan with SDE classification |
| `local text:…` | Pasted local/fleet names and public affiliations |
| `sde query:… kind:…` | Item, skill, blueprint or system search |
| `esi kind:… id:…` | Allowlisted public character/corporation/alliance/type/system metadata |
| `pi character:…` | Own cached/projected PI states; omit pilot for all eligible owned pilots |
| `planets near:… resource:… jumps:… count:… metric:… sec:… public:…` | Nearby resource ranking; `sec` can be `high`, `low`, `null` or `no null`; default private survey view |
| `planet name:… public:…` | Full applicable resource list for an exact planet; public community option available in 2.7.2 |
| `skills character:… view:…` | Own queue, SP totals, categories or individual trained skills |

Ambiguity returns choices rather than silently selecting a target/pilot. Larger results include a bounded JSON attachment; results over 2 MiB ask for a narrower request. Names are escaped and automatic mentions disabled. Cache/observation timestamps remain in results. Unknown observations stay unknown. Density percentages and normalized pooled yield indices are distinct. PI/skills read existing snapshots/projections, without initiating character ESI refreshes, inferring injection history or taking in-game actions.

Commands are acknowledged before slow source work. Durable jobs encrypt their inputs and interaction tokens; Redis receives only job IDs. Completion/error/expiry clears encrypted payloads; job metadata is retained one day. [Discord deferred responses](https://github.com/discord/discord-api-docs/blob/main/developers/interactions/receiving-and-responding.mdx).

## Link your own account

Open **Profile → EQMBot account connection**, choose scopes and generate a pairing code. Default selection is your available PI, survey, skill and SDE reads; public intel/refresh is not implicitly granted. Run `/eqm link code:YOUR_CODE` from your own Discord identity within ten minutes. Use an enabled server permitting `link`, or bot DMs if allowed.

Codes are hashed, single-use and shown once. Pairing creates an encrypted owner-bound 90-day key with selected scopes, 30 requests/minute and 12 heavy requests/hour. One EQM account links to one Discord identity. Renewing with that same identity revokes the prior key; switching accounts/identities requires unlinking first. **Unlink Discord account** revokes the paired key. Integration API keys also lists/revokes it. Password/session changes, current role/section changes, ESI consent revocation, ownership transfer and collection opt-out apply normally.

Guild commands require both server role/channel permission and EQM permission. DMs use only the paired key, never the shared public fallback. Personal adapters select only characters owned by the key’s EQM account with an active same-owner ESI token containing normal dataset scopes and collection enabled. Host/Admin cannot read another account’s skills/colonies. Surveys preserve personal > shared > community precedence for the owner without exposing others’ private overrides. Permissions and identity bindings are checked again after slow work, before disclosure.

## Watches

Create explicit watches in Settings for a configured server/channel. Enable each and choose 5–1,440-minute intervals (default 60). Only the shared public credential is used; application, guild and watch must all be enabled. First successful checks establish baselines without alerts. Pausing preserves baseline; changing target/trigger resets it.

- **Character killboard:** resolve an exact character name, use normal shared refresh cooldowns and the latest 25 retained report records within seven days; send at most five new-to-the-watch records per check. This watches only that character, not their corporation.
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

## Watch manager update — EQM 2.6.2

The 2.6.2 update separates **Saved watches** from **Create a watch**. The saved section always appears, including when empty, and lists independent corporation/market watches with edit, pause/enable and confirmed-delete controls. Multiple corporation watches are supported within the existing total limit of 100.

Successful creates/updates reset all fields, selected item/search results and edit state so another watch can be added. Failed submissions preserve the draft. Validation and server errors appear beside the watch editor. Intervals must be whole minutes from 5 to 1,440; a shorter interval is rejected, with no API write. Defaults remain 60 minutes and paused. Character and corporation watches are independent records and never broaden one another's target. There is no polling-limit, schema or production-watch change in this UI update.

[Synthetic previews](screenshots.md#eqmbot-watch-management--eqm-262). Released in 2.6.2.

## Fleet intelligence · EQM 2.8.0

Use `/eqm intel name:Example Alliance kind:alliance` or `/eqm intel name:Example Corporation kind:corporation`. The PDF and JSON include the trailing 180-day assessment even when the main report covers fewer days. Use `public:true` only for an intended channel where public replies are allowed. Replies otherwise remain ephemeral.

The feature is in development. Treat fleet patterns only as intelligence signals. Check individual killmails and current scouting. With refresh permission and sufficient quota, interactive commands can queue missing public history. Run the command again after collection for updated coverage. Read-only keys and `refresh:false` use retained combat data. Scheduled watches do not request historical collection. Existing slash registration is sufficient.

## Intel and scan attachments — EQM 2.6.2

In 2.6.2, `/eqm intel`, `/eqm dscan` and `/eqm local` attach a readable PDF alongside their detailed JSON. Ambiguous name matches return choices in JSON instead of inventing a report. Existing private-by-default responses and current role/channel/key authorization checks still apply to every attachment, including a final check after rendering. Scan PDFs reuse the website layouts without private markings or extra image-source requests.

Intel defaults to automatic bounded collection when its key permits `intel:refresh` and the shared target cooldown is due. Set `refresh:false` for cached combat only; `refresh:true` requires the refresh scope and still honors cooldowns. A read-only key retains cached-only behavior with a clear collection notice. Grant `intel:refresh` to Quafetron's scoped key if it should collect newly requested entities. Heavy quotas and source failures are shown rather than silently presenting an empty cache as an inactive corporation.

Reports separate public ESI corporation membership from observed combat pilots and include UTC combat-hour charts, co-attacker associations with public evidence links, hulls/systems, recorded gang size and available solo/smartbomb evidence. Those are observations, not confirmed online hours or fleet relationships. No notes, saved private scans, internal sightings, private ESI or broad account access is added. See [the API contract extension](integrations-v1.md#report-exports-and-automatic-intel-collection--eqm-262).

## Jump routing update — EQM 2.6.3

Released in 2.6.3. `/eqm jump` shows the actual system chain and numbered legs, distance/fuel and the supplied JDC/JFC levels. Its `eqm-jump-route.txt` attachment contains the complete itinerary, station references and planner notes alongside JSON. Long replies explicitly point to the complete attachment rather than cutting a route silently.

The new optional `routing` choice accepts:

| Choice | Meaning |
| --- | --- |
| `green` | NPC stations with green/safer cyno geometry guidance |
| `non-red` | Avoid systems whose imported NPC station guidance is red-only |
| `any_station` | Imported NPC station targets |
| `keepstar` | Known imported Keepstars at every automatic stop and required waypoint |
| `pos_safe` | Low/null open-space cyno geometry, without requiring NPC stations or verifying a tower/force field/access |

NPC station modes reject supercarriers/titans; choose Keepstar or POS-safe for those hulls. Omitting the new choice preserves the existing defaults, including public open-space supercapital routing. Green/non-red describe station geometry, not system combat safety. Explicit supplied waypoints retain existing semantics in NPC modes; Keepstar mode requires a Keepstar at those waypoints too.

Keepstar routes use private imported Navigation data. Pair your own account in **Profile → EQMBot account connection** with both `navigation:jump` and **`navigation:keepstar`**. This is an explicit opt-in; existing keys are not upgraded. Keepstar replies are always ephemeral even with `public:true`. Shared public bot credentials cannot contain the private scope. Current Navigation permission and the selected key scopes are rechecked before result delivery. Normal Discord command/role/channel rules still apply. The connection UI now exposes all fourteen scopes without the old thirteen-item cap.

After deploying, use **Settings → EQMBot → Register commands** to refresh the Discord slash-command definition and expose the new routing choice. Registration remains an explicit administrator action; deploying this release does not re-register commands or send a Discord message. [API details](integrations-v1.md#jump-routing-update--eqm-263) · [Synthetic captures](screenshots.md#jump-routing--eqm-263).


## Detailed planet lookups - 2.7.2

```text
/eqm planets near:Dudreda resource:Base Metals jumps:10 count:6 public:true
/eqm planets near:Dudreda resource:Base Metals jumps:10 count:6 sec:no null
/eqm planets near:Dudreda resource:Base Metals jumps:3 count:5
/eqm planet name:Dudreda I public:true
```

`count` defaults to five (1-20). `jumps` defaults to three (0-20) and bounds shortest SDE stargate distance before ranking. Rank by density percentages or `metric:measured` for pooled yield indices/sample counts. Resource names and canonical keys are accepted. Only eligible planet types appear; known zero differs from unknown. Equal readings prefer fewer jumps. Results include security, source/survey dates and cache age, with complete TXT and JSON attachments when the Discord preview is shorter.

`sec` optionally filters the nearby search by the planet system's security band: `high` (high-sec), `low` (low-sec), `null` (null-sec) or `no null` (high-sec and low-sec only). The filter is applied before ranking and is included in the returned filters.

Default replies require your paired `pi:resources` scope and preserve private owner/shared/community survey precedence. `public:true` uses a separate `pi:resources:public` key scope and community-only API projection; it never reads personal/shared manual surveys, notes, reported sizes or character location. Server role/channel/public-result rules remain enforced. Colony PI and skills remain private.

After updating, **Register Discord commands** to expose the new options. For public searches, explicitly **Generate or rotate public-tools key** with current PI view permission, or provide a custom replacement public-only key selecting `pi:resources:public`. Existing keys/scopes are unchanged automatically. [Complete behavior, operator steps and synthetic captures](releases/v2.7.2.md).
