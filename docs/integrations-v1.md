# Scoped integration API v1 — EQM 2.8.0

**2.7.4 extension:** detailed planet rankings, security filters, Discord-ready Intel summaries and separate public community-only access are documented below. Version 2.8.0 adds 180-day fleet summaries to corporation and alliance JSON and PDF reports. These routes use retained evidence. Queue monthly collection from Intel Reports or pass `fleet_history=true` for an interactive report. This requires refresh permission and quota to queue work. Cached-only requests never start jobs. A pending result can be requested again later.

**Organization-name repair (2.7):** report reads may now make a bounded public ESI lookup for missing corporation/alliance names. Existing public names are reused, failures retain IDs with a notice, and old snapshots remain frozen. This is separate from combat/character collection; existing permissions/scopes suffice. [Behavior and limits](releases/v2.7.0.md).

Released in EQM 2.6.1. Apply migrations **0117_integration_keys → 0118_eqmbot** after 0116 with matching backend/frontend when a release is authorized. Android source targets 2.8.0/build67. Fleet intelligence reuses the existing Intel tables. No new ESI scope is required.

## Connection and OpenAPI specification

**Released in 2.6.4:** `include_activity=true` on both gate/jump route endpoints adds per-system activity and latest known kills. See the [coverage guide](releases/v2.6.4.md).

- **Base URL:** `https://eqm.easyduneadmin.app/api/integrations/v1`
- **OpenAPI specification:** [integrations-openapi.json](https://eqm.easyduneadmin.app/integrations-openapi.json)
- **Authentication:** `Authorization: Bearer YOUR_EQM_API_KEY`

The public machine-readable OpenAPI 3.1 document contains the scoped integration routes only. Its `servers` entry already includes `/api/integrations/v1`; paths such as `/intel/report` are relative to that server URL. Do not append the prefix twice. The document is public; calls still require a key and current permissions. An OpenAPI import does not grant any scope.

Regenerate after changing integration routes with the backend's installed dependencies: `python scripts/export-integration-openapi.py`. Self-hosters should pass `--base-url https://YOUR_HOST/api/integrations/v1` and rebuild the static/frontend image. The export imports route definitions only and performs no database query or network call. PDF responses and conditional/dynamic scopes are documented; loosely typed JSON result bodies follow the detailed contracts below.

## Generate and manage a key

Open **Profile → Integration API keys → Manage API keys**. Name the integration, select only the necessary scopes, choose an expiry (1–365 days) and request limit (1–60/minute), plus a shared heavy-operation allowance (1–120/hour, default 6), then **Generate API key**. The default selection is public intel resolve/read, when available. Market/navigation/scan scopes require explicit selection.

Copy the key into the bot's secret configuration before dismissing it. The server stores only a SHA-256 digest of a randomly generated 256-bit secret. The full key appears only in the creation response; lists/audit events contain its label, public prefix, scopes and timestamps. Plaintext is held only in component memory until dismissal, manager closure or navigation away; it is not saved to browser storage. **Revoke → Confirm revoke** invalidates access; create a replacement to rotate a key. Owners can manage only their own keys, including revoking keys after permission loss. At most 20 unrevoked/unexpired keys may exist per owner; the latest 100 are listed.

Keys are accepted only under **`/api/integrations/v1`**, using **`Authorization: Bearer YOUR_API_KEY`** over HTTPS. They cannot sign into the website, generate additional keys, invoke arbitrary EQM endpoints, run arbitrary ESI URLs, or use query strings/cookies for authentication. Management requires a normal EQM session. A key's usable permissions are its selected scopes intersected with its owner's **current** permissions. Deleted accounts, expired/revoked keys, password reset requirements and changed password/session versions invalidate access. Permission changes are rechecked after external requests before results are returned. A public cache operation already running may complete, but its result is not returned after access is withdrawn; Intel refreshes specifically recheck before canonical persistence.

## Scopes and operations

All paths below are relative to `/api/integrations/v1`. Every response is JSON, private/no-store. Public scopes never expose personal character data. Explicit personal scopes below read only the key owner’s cached PI/skills and personal survey overrides. No endpoint exposes private notes, standings/highlights, internal sightings, account-owned inventory/orders/wallets or imported private Keepstar locations.

| Scope | Current EQM authorization | Operations |
| --- | --- | --- |
| `intel:resolve` | Intel Reports section + existing Intel Analyst/Officer/Recruiter requirement | `POST /intel/resolve` — exact public EVE identity resolution; `kind` any/character/corporation/alliance/system |
| `intel:read` | Same Intel Reports authorization | `GET /intel/report?kind=…&eve_id=…&days=30` — retained public combat projection, 1–90 days for systems and characters, 1–180 for corporations and alliances |
| `intel:refresh` | Same + normal write eligibility | `POST /intel/refresh` — bounded public zKill/ESI pull, normal shared target cooldowns |
| `market:read` | Market section | `GET /market/items?q=…`; `POST /market/prices` — up to 20 pasted item lines and 3 of jita/amarr/hek/dodixie/rens |
| `navigation:route` | Navigation section | `GET /navigation/systems?q=…`; `POST /navigation/route` — gate routing with safer/highsec settings, avoidance and map context |
| `navigation:jump` | Navigation section | `GET /navigation/jump/ships`; `POST /navigation/jump/route` — available hull profiles, JDC/JFC, fuel, waypoints, avoidance, range and public station guidance |
| `navigation:intel` | Navigation section | `GET /navigation/system-intel?system=…&mode=pvp&hours=24&days=30` (mode pvp/industrial); `POST /navigation/gatecheck` |
| `scans:dscan` | D-Scan section | `POST /scans/dscan` — pasted scan + optional manual recon counts, at most 1,000 parsed objects |
| `scans:local` | Local Scan section | `POST /scans/local` — public affiliations for at most 250 pasted unique pilot names |

| `sde:read` | Any Market/Navigation/Industry section access | `GET /sde/lookup?q=…&kind=item` (item/skill/blueprint/system); public type/system ESI metadata |
| `pi:read` | PI section + same-owner ESI consent | `GET /personal/characters?dataset=pi`; `GET /personal/pi?character_id=…` (optional internal EQM character ID) |
| `pi:resources` | PI section | `GET /personal/pi/resources?q=…&center=…&jumps=3&resource=felsic_magma&metric=density&limit=10`; personal/shared/community precedence |
| `pi:resources:public` | PI section | `GET /pi/resources`; public SDE/community data only, with no manual surveys or character information |
| `skills:read` | Skills section + same-owner ESI consent | `GET /personal/characters?dataset=skills`; `GET /personal/skills/{internal_character_id}` — queue, SP and category totals |

`GET /esi/public/{kind}/{eve_id}` permits character/corporation/alliance metadata with `intel:read`, or public type/system metadata with `sde:read`. It uses a shared ten-minute cache and bounded public ESI calls; arbitrary routes and private EVE tokens are excluded.

Personal responses have `private: true`. Eligible characters must be owned by the key owner, have an active same-owner ESI token containing the normal dataset scopes, and have collection enabled. Host privileges cannot bypass another owner’s boundary. No live character refresh is initiated. Personal resource responses preserve provenance, survey dates, measured-index sample sizes and explicit filter settings. Cached queue/SP observations are not injection history.

Any usable key can call **`GET /capabilities`** to inspect its effective scopes, expiry, request limit and heavy-operation budget. Section access is reevaluated for each request; a market-only key cannot read intel even when its owner is a Host. Existing role/section controls continue to govern which scopes are grantable. Read-only Quartermaster users can manage their own credentials for the public operations their current sections permit, without gaining unrelated write access.

### Limits, freshness and privacy

- Fixed minute request quotas are stored in the database and shared across API processes. The selected per-key limit defaults to 20/minute. Denied scopes do not grant access to another tool.
- `intel:refresh`, `navigation:intel` (including gatechecks) and `scans:local` share the key’s selected **heavy requests per fixed hour** allowance (default 6; maximum 120). Four database-backed operation slots are shared across those asynchronous integration workloads; abandoned slots recover after 120 seconds. Honor **HTTP 429 `Retry-After`**. Multiple bot actions should reuse returned results rather than poll expensive endpoints.
- Normal gate routes read SDE data. Jump routes reuse the existing planner and public activity caches. Supercapital integration routes always use explicit **POS/open-space geometry**, excluding private Keepstar data from route choice, alternative stations and responses. This checks range, not actual docking/cyno access, POS existence, placement or safety. No in-game waypoint-setting or ship action is performed.
- Prices use EQM's existing public-market client/caches and the selected NPC hubs. This is appraisal, not a character-order feed or automatic repricing. Local observation/coverage warnings remain in the underlying results.
- Public name resolution caches successful results for ten minutes, shared across keys, and reports ambiguity rather than choosing a type silently. Failed upstream lookups are not cached as definitive empty matches. Resolve an exact name before requesting its report.
- In the original 2.6.1 contract Intel reads did not fetch new killmails; 2.6.2 adds the scoped auto-refresh described below. Refresh uses existing bounded ten-page collection and target cooldowns; it may return `cached: true`. Public killmail coverage is incomplete and does not establish online time, fleet membership or intent. Navigation system intel honors its existing caches and does not expose a force-refresh switch.
- Scans analyze only the text submitted by the caller plus SDE/public ESI metadata. They do **not** save scan reports, publish bearer links, add internal sightings, apply private standings/highlights or enumerate previous scans. Submit optional local text separately to `/scans/local` with its own scope and combine responses in the bot. D-scan's manual additions support Huginn, Lachesis, Rook and Curse, each 0–1,000. Parsing errors retain line/reason, not arbitrary rejected input.
- Network-heavy adapters have overall timeouts around 55 seconds. Use a client timeout of at least 70 seconds and defer Discord's interaction response while awaiting them. Long inputs are rejected before source calls. No full-history backfill is implied.

## Request/response contract

Example exact-name lookup:

```http
POST /api/integrations/v1/intel/resolve
Authorization: Bearer YOUR_API_KEY
Content-Type: application/json

{"name":"ESCALATE","kind":"any"}
```

Response fields: `schema_version: eqm.integration-resolve.v1`, `rows: [{kind,eve_id,name}]`, `ambiguous`, `notice`, `cached`. When `ambiguous` is true, ask the user to choose. An empty result accompanied by an upstream-unavailable notice does not prove the entity does not exist.

```http
GET /api/integrations/v1/intel/report?kind=alliance&eve_id=RESOLVED_ID&days=30
Authorization: Bearer YOUR_API_KEY
```

Response: `schema_version: eqm.integration-intel.v1`, `report` (the existing `eqm.intel-report.v1` public projection), `refresh` (status/cooldown/coverage). It never contains the staff report's internal-sightings envelope. Public snapshot publication remains a separate, explicit web workflow.

Tool adapters return **`{schema_version:"eqm.integration-tools.v1", result:…}`** with the underlying EQM public result:

```json
{"text":"Tritanium 1000\nPyerite 500","hubs":["jita","hek"]}
```

Send that to `POST /market/prices`. For ordinary routes:

```json
{"origin":"Hek","destination":"Jita","prefer_safer":true,"highsec_only":false,"avoid_systems":[],"context_gate_hops":1}
```

Send to `POST /navigation/route`; add `hours` (1–24) and `industrial_only` for `/navigation/gatecheck`. Jump routing takes `origin`, `destination`, `ship` (default Rhea), `jump_drive_calibration`/`jump_fuel_conservation` (0–5), `station_safety`, `kill_filter`, `jump_activity_hours`, `avoid_systems` (max50) and `waypoints` (max10). Look up supported ship keys with `/navigation/jump/ships`; supercapital output explicitly reports open-space mode.

Local Scan body: `{"text":"Pilot One\nPilot Two"}`. D-Scan body: `{"text":"Name\tType\tDistance\nExample\tRifter\t100 km","manual_recons":{"Curse":1}}`. Use actual clipboard rows; the server resolves type IDs/names against SDE.

HTTP errors use FastAPI's **`{"detail":…}`** shape: **401** missing/invalid/expired/revoked key or invalid owner credentials; **403** selected scope or current owner permission denied; **404** unresolved/unknown target or non-owned management key; **409** active-key cap or expired refresh lease; **422** invalid/bounded input; **429** quota/capacity/cooldown, with `Retry-After` when applicable; **504** bounded adapter timeout. A public Intel refresh may instead return a structured `error`/`partial` status retaining previous evidence; inspect its status and notice, not just HTTP200.

Keep secrets out of Discord messages, URLs, exception text and request/response logs. Treat names, ship names and source descriptions as untrusted display text: escape Discord mentions/formatting as appropriate and disable automatic `@everyone`/role mentions. Guild/role/channel command policy belongs to the bot and complements EQM's API scopes; it cannot broaden those scopes. A link to an EQM webpage does not authenticate its reader with the bot key.

## Validation and extension

Tests cover hashing/one-time disclosure, ownership, rejected scopes, JWT/cookie/query isolation, expiry/revocation/password/role/section changes, persisted quotas, shared leases, source-wait revocation, public-only projections, workload caps, migration rollback and private Keepstar exclusion. Browser checks use synthetic accounts and an isolated real API; public captures never reveal a plaintext key. SQLite tests cannot reproduce PostgreSQL row-lock interleavings; production uses PostgreSQL `FOR UPDATE` for creation caps and quota updates.

Future endpoints require an explicit scope, current permission/ownership checks and response projection before registration. Only the three explicitly personal scopes grant own PI, surveys or skill data. [EQMBot setup and command guide](eqmbot.md) describes owner pairing, Discord role/channel policies and public watches. Generic API key management stores hashes; the EQMBot subsystem additionally encrypts its own credentials so its worker can authenticate. No plaintext credential is returned by bot configuration endpoints.

## Report exports and automatic Intel collection — EQM 2.6.2

Released in 2.6.2. The report behavior below supersedes the original cached-only Intel read behavior.

- `GET /api/integrations/v1/intel/report?kind=corporation&eve_id=ID&days=30&format=discord` returns a Discord-ready `message` summary instead of the raw report envelope, plus an authenticated `pdf.url`. Use `format=pdf` to download the full readable report; default `format=json` preserves the machine-readable report.
- `POST /api/integrations/v1/scans/dscan?format=pdf` and `POST /api/integrations/v1/scans/local?format=pdf` use their existing JSON bodies/scopes and download the existing scan PDF layouts. Omit `format` for existing JSON behavior. Scans remain ephemeral; exporting creates no saved report or bearer link and reads no private standings.
- Use `Authorization: Bearer YOUR_API_KEY` for downloads as for JSON. Files are `application/pdf`, `Content-Disposition: attachment`, `private, no-store`, at most 2 MiB. Do not put credentials in URLs. No endpoint accepts a client-supplied report payload for rendering.

Intel's `refresh_mode` is `auto` by default. If its shared target lease/cooldown is due, a key with effective `intel:refresh` triggers the existing bounded public refresh, charged once against the same heavy/hour quota as other expensive operations. Fresh targets are reused across keys. `never` performs cached combat analysis only; `always` requires the refresh scope but still respects the shared source cooldown. Read-only keys do not initiate combat collection; their response explains when a refresh is needed. Quota/capacity/lease errors can return the retained report with `refresh_policy.blocked_status`, `notice` and `retry_after`; inspect them even on HTTP200. Revoked credentials fail before output. No ten-page, source-time or canonical-verification limit is raised.

`evidence_status` distinguishes `uncollected`, `refresh_error`, `partial`, `no_observations` (a completed pull with no PvP records in the selected window), and `observed`. `refresh_policy.needed_before_request` and `attempted` explain collection; `required` indicates a missing/incomplete collection. Zero retained observations do not establish zero activity.

`profile` is a small allowlisted public ESI identity, shared/cached for ten minutes; failed lookups back off for a minute and retain previous data labelled stale. `profile.data.member_count`, when available for corporations, is membership, **not online pilots or observed combat participants**. Missing membership stays unknown. Profile requests have a six-second bound and do not enroll tracked characters or use private EVE credentials.

Public reports also include `activity_hours` (UTC peaks/sample size), `associates` (shared attacker kills, distinct days, estimated engagements and sample killmail IDs; up to 50 per kind), and `combat_analysis` (solo kills, recorded gang size, confirmed smartbomb evidence and daily timeline). They reuse the web dossier's public evidence math without its staff-only joins. Killmail hours are not online hours, and co-attacker observations do not prove friendship, fleet membership or intent. Public PDF examples and capture provenance are in [the gallery](screenshots.md#api-report-attachments--eqm-262).

## Jump routing update — EQM 2.6.3

Released in 2.6.3: `POST /navigation/jump/route` accepts an optional `routing` field: `green`, `non-red`, `any_station`, `keepstar`, `pos_safe`. Existing `station_safety` inputs remain supported; do not submit conflicting old/new settings. Omitting `routing` retains old behavior.

`navigation:jump` remains required for every route. **`routing:keepstar` additionally requires `navigation:keepstar`**, available only while the key owner can view Navigation. It permits the same imported Navigation Keepstar data available through the web planner; this is not character ESI access and does not verify docking rights. Its result contains **`private:true`** and must be kept private by external integrations. Existing keys are not granted the new scope. No shared EQMBot key may contain it. Both scopes are rechecked after calculation and before bot attachment delivery.

Explicit Keepstar routes require known Keepstars at all automatic stops and manual waypoints, for any supported jump-capable hull. POS-safe routing supports all jump-capable hulls, checks low/null cyno geometry and leaves tower/access unverified. NPC station choices reject supercarriers/titans. Legacy supercapital public routing still forces open space and never queries private Keepstars. Do not treat green/non-red station geometry guidance as a guarantee of system safety. Required waypoints retain legacy NPC-mode override semantics.

The published OpenAPI contract includes the new input and optional private scope.


## Detailed PI resource lookups - 2.7.3

Public community projection, requiring explicit `pi:resources:public` and current PI section permission:

```http
GET /api/integrations/v1/pi/resources?center=Dudreda&resource=base_metals&jumps=10&limit=6
Authorization: Bearer YOUR_EQM_API_KEY
```

Private survey projection retains the existing `pi:resources` scope:

```http
GET /api/integrations/v1/personal/pi/resources?center=Dudreda&resource=Base%20Metals&jumps=10&limit=6
Authorization: Bearer YOUR_EQM_API_KEY
```

Both support `q=Dudreda%20I&exact=true&limit=1` for a full applicable resource list for that exact planet. Exact identity and eligible planet types are filtered before limiting. `resource` accepts a P0 display name or canonical key. `center` is an exact case-insensitive SDE system name. `jumps=0..20` (default 3) is shortest stargate distance including the origin, unrelated to travel safety or cyno distance. `security=high|low|null|no_null` optionally limits results to high-sec, low-sec, null-sec, or high/low-sec only. `limit=1..50` defaults to 5 on the public endpoint and retains 10 on the private endpoint. Discord's `count=1..20` defaults to 5 and maps to API `limit`; `/eqm planets` exposes the same filter as `sec:high`, `sec:low`, `sec:null` or `sec:no null`.

`metric=density` (default) ranks known 0-100 percentages descending. `metric=measured` ranks community pooled yield indices, including sample counts; an index is not a percentage. Ties prefer closer systems, then natural planet order. Unknown is null and sorts last after known zero. `total`, `count`, `known_count`, `unknown_count`, `limit` and per-row `rank` describe coverage; unknown rows have no rank. `origin`, canonical `filters`, `resource` metadata, per-planet system/type/security/jumps, full `cells`, provider fetch/staleness, observation dates and separate SDE radius/diameter versus reported size are included. The typed response schema is `eqm.integration-pi-resources.v1`.

The public endpoint has `private=false`, `data_scope=public_community`: only SDE identities and the community cache are queried; all manual surveys, notes, reported sizes, character data and provider error details are excluded. The private endpoint has `private=true`, `data_scope=owner_surveys`, preserving the key owner's personal > shared > community precedence. Other owners' personal records are never visible. Both use ordinary key quotas, private/no-store response headers and current permission checks before and after reading. No source refresh, ESI request or in-game action is initiated.

Existing credentials are not automatically granted `pi:resources:public`; explicitly select it on a newly generated/replacement key. It is allowed in the bot's public-only credential, while `pi:resources` remains prohibited there. [EQMBot rollout and previews](releases/v2.7.3.md).
