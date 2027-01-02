# EQM deployment handoff

## Ship order estimates and receipts · 2.8.14

Back up PostgreSQL and keep schema 0137_merge_purchase_dashboard. Update the API, frontend and workers together. Verify that editing prices preserves purchased quantities and that screenshot-only receipts leave totals unchanged. Existing links and quotes require no manual migration. After a named purchase outside a quote is recorded, older builds can fail to read its JSON because it lacks a line index. Preserve purchase data and use a compatible build for recovery.

## Fleet dashboard · 2.8.13

Back up PostgreSQL. Keep Redis available and deploy the API, both workers and frontend together. Starting at 0136_ship_purchases, Alembic applies the 0123 dashboard branch and merge revisions through 0137_merge_purchase_dashboard. Confirm one head, both commander_sessions and commander_frames, anonymous denial and worker readiness. No new ESI scopes are required. Plan for around 720 account-owned snapshots per connected hour. Retain the schema and history during recovery. Older workers check for a matching schema head, so use a compatible migration-aware build for recovery. Downgrading the dashboard tables would erase session history.

## Yearly Wrap images · 2.8.12

Keep schema 0136_ship_purchases. PNG export runs in the browser and uses the existing private report. Verify that pilot names default to hidden and that only selected stats appear in downloads. Clipboard support depends on the browser and a secure context.

## Yearly Wrap · 2.8.11

Keep schema 0136_ship_purchases. Deploy the API and frontend together. Verify anonymous denial on /api/analytics/yearly-wrap, owner-only results, the UTC year boundary and the monthly totals. The report reads existing records and requires no new ESI scopes.

## Quote revisions · 2.8.10

Keep the schema at 0136_ship_purchases. Update the frontend and backend together. When a quote changes, the backend matches purchase records to the revised lines in the same transaction. Preserve estimates and receipts together during recovery. Verify a revised estimate with a synthetic receipt and overlapping hangar stock.

## Ship invoice pricing · 2.8.9

Keep the schema at 0136_ship_purchases. Deploy frontend and backend together. New invoice drafts and shared snapshots store separate rates in existing JSON fields. Preserve saved estimates and receipts. Avoid editing new drafts with older clients. Verify market refresh, overrides and customer comparisons using synthetic orders.

## Ship purchase records · 2.8.8

Back up PostgreSQL before applying 0136_ship_purchases after 0134_ship_invoices. Deploy frontend and backend together. Verify estimate visibility, screenshot access and revocation with synthetic orders. Preserve purchase rows and images alongside estimates and tracking links during recovery. Downgrading the schema drops recorded purchases.

## Stock on ship invoices · 2.8.7

Keep the database at 0134_ship_invoices. Deploy the frontend and backend together. New invoice copies include on_hand counts. Previously shared copies keep combined lines until explicitly updated. Verify stock allocation and stale inventory rejection with synthetic plans. Preserve existing customer copies during recovery.

## Individual builds and invoices · 2.8.6

Back up PostgreSQL before updating all application services together. Migration 0134_ship_invoices follows 0132_ship_components. It adds nullable invoice_draft, customer_invoice and hull_progress fields on manufacturing_jobs and hull_number on manufacturing_job_items. Existing plans stay in batch mode. Verify all four fields, anonymous access denial and the served bundle. Preserve split plans, timestamps and both invoice copies during recovery. Earlier planner versions cannot safely resave split orders.

## Component checklists · 2.8.5

Back up PostgreSQL and update all application services together. Migration `0132_ship_components` follows `0130_ship_job_projects` and adds nullable checklist visibility and completion timestamps. Existing links stay unchanged until the builder shows or checks the list. Verify anonymous denial on the components endpoint, the signed-out tracking page and the frontend bundle. Preserve job records, timestamps and link settings during recovery.

## Selected Industry jobs · 2.8.4

Back up PostgreSQL, then update all app services together. Migration `0130_ship_job_projects` follows `0128_ship_jobs` and adds a nullable list of selected ESI job IDs to manufacturing_jobs. Existing customer links keep their original visibility until a builder explicitly selects jobs. Check anonymous denial on the picker, invalid token rejection, the signed-out view and the frontend bundle. Preserve all private ledger rows and token values during recovery.

## Private ship jobs · 2.8.3

Back up PostgreSQL before updating all app services. Migration `0128_ship_jobs` follows `0126_ship_orders`. Verify the nullable order key and unique tracking token in manufacturing_jobs, anonymous rejection for the jobs list, invalid tracking link rejection, and the frontend bundle. Existing plans link on their next save. No new ESI scopes are needed. Preserve private jobs during recovery. Older code cannot enforce their visibility, so never run it against a database containing linked jobs.

## Order a Ship · 2.8.2

Back up PostgreSQL before updating the API, frontend and workers. Startup applies `0126_ship_orders` directly after `0124_shared_inventory`. Check the two new tables, private queue authentication, rejection of invalid public links and matching frontend assets. No public link exists until an Industry account creates one. Manufacturing access enables planning. No additional ESI scopes are required. [Operator and user guide](ship-orders.md)

## Shared Inventory · 2.8.1

Back up PostgreSQL and deploy the API, frontend and workers together. Startup applies `0124_shared_inventory` directly after `0122_commander_hauling`. The new table stores per-account grants and filters. No new ESI scope is needed. Verify the schema head, authenticated Assets permission, an anonymous 401 on `/api/shared-inventory`, and the matching web bundle. [Sharing guide](shared-inventory.md)

**Current target:** consult the operator’s current private operating context before deployment. The SSH/remote examples below are historical and do not identify every installation’s current live host. Preserve the active Compose project, file overlays and data volumes when hosting moves.

Updated: 2026-09-11. Connection and checkout verified with read-only SSH commands.

## Remote access

On the configured Windows workstation, use `ssh eqm-server`. The existing SSH alias selects the dedicated deployment identity. Keep private keys, passwords, environment files, and private connection details out of Git. Full workstation connection details are in the local `D:\Codex\EVE\CHAT_HANDOFF.md`.

The verified remote Git checkout and active Compose working directory are **`/home/ubuntu/eqm/eve-quartermaster`**. Its parent `/home/ubuntu/eqm` is not a Git repository. The checkout uses `main`. Both production and development are now remote according to the user; a separate development checkout/service stack has not been identified, so do not assume an environment target from the alias alone.

The verified EQM services are `backend`, `frontend`, `postgres`, `redis`, and `worker`. Other applications share the host; scope operations to this checkout and Compose project.

## Restart existing services

From the installed checkout on the Docker host, run `sh ./restart-eqm.sh` (Linux) or `.\restart-eqm.bat` (Windows). The default restarts only **backend and frontend**, with a 30-second stop grace period. `--worker` includes the queue worker and can interrupt its current job. In-flight API requests and API-managed background tasks may also be interrupted by a backend restart. PostgreSQL, Redis and other Compose projects remain running.

Both helpers work from their own directory, require an existing container for every selected service before restarting anything, and support the Docker Compose plugin or legacy `docker-compose`. They do not pull Git, rebuild images, recreate containers, alter `.env`, or remove data. Use the updater/rebuilder when new source or configuration must be applied. Existing container startup behavior still applies.

After restarting, the helper pipes `scripts/check-eqm-ready.py` from the host checkout into Python inside the backend container; no host Python installation or rebuilt image is needed. The read-only probe waits up to 90 seconds for backend liveness, database-backed login/bootstrap and branding, the frontend HTML page, and login/bootstrap through the frontend API proxy. It checks the response shape as well as HTTP status. A healthy `/api/health` alone is insufficient. Internal checks do not verify the outer HTTPS proxy, public DNS, authenticated data modules or the root cause of an earlier freeze.

Restart errors or readiness failures return exit code 1; invalid arguments return 2. On failure inspect `docker compose ps --all` and `docker compose logs --tail=100 backend frontend` (add `worker` if selected). The scripts are manual recovery helpers, not automatic restart loops or a fix for transaction contention. Creating them does not restart or update a live installation.

## Update workflow

After the user requests deployment to the intended environment, connect and inspect the checkout:

```sh
ssh eqm-server
cd /home/ubuntu/eqm/eve-quartermaster
git status --short
git log -1 --oneline
```

Preserve any remote changes. For a clean checkout, use:

```sh
sh ./update-eqm.sh
docker compose ps
docker compose logs --tail=100 backend
curl --fail http://localhost:8000/api/health
```

The update script runs `git pull --ff-only` and `docker compose up --build -d`. The backend Dockerfile compiles `eqm-core` in its Rust build stage and installs it in the runtime image; no separate host Rust installation or binary copy is needed. Backend startup waits for PostgreSQL and runs `alembic upgrade head`. Updating frontend only would leave the new native PI commands unavailable.

Verify the application version, select a visible corporate station/Upwell hangar after corporation asset sync, compare inventory, and exercise the Production Calculator and green surplus rows. See [PI verification](pi-supply-and-production.md).

## Current release preparation

- Pushed implementation commit: `cb79eca70f2fa9fa5663f77407d596b7bdebba7f` (PI supply monitoring, Rust calculator, 1.0 preparation).
- Planned regular release: **v1.0 — The Bigger Slice of PI Release!** No beta/prerelease designation.
- Fitting Simulator is for informational purposes only, still in development, and not PYFA-complete.
- Remote checkout was clean at `003f4c5` when inspected on September 11. The new PI changes have not been deployed during this handoff update; recheck current state next time.
- GitHub publication/tagging remains separate from testing the pushed code on the remote server.

## HyperNet item bid history (1.0.6 development)

Rebuild backend and frontend together for the new `/api/hypernet/bid-history` endpoint and **Item bid history** window. No database migration or additional ESI scope is required. From a bid card/table or seller offer detail, open the window and select one character or All My Characters. Summary totals cover all owner-visible records for the exact item type; history pages contain up to 50 records. Pending and refunded/cancelled bids stay separate from settled spending, net result, win rate, and ROI. Winning results use recorded item valuations and do not imply cash realized from a later market sale.

Verify a known item with won/lost/pending/refunded bids, switch character scope, and page through history. Board search/status/outcome filters must not narrow item-history totals.

## HyperNet running outcome tallies (1.0.6 development)

Rebuild backend and frontend together; no migration or new scopes. The summary now includes `seller_outcomes`: quantities retained/lost and offer counts from completed draws classified by seller/external winner, plus the count of completed offers missing a known winner. Buying uses existing won/lost bid-record counts. Selling, Bidding, and Combined show separate tallies scoped to the selected character or All My Characters. These use full history independently of board search/status filters. Seller expired/cancelled/unresolved offers are excluded, including expired items later sold on the market; item loss is not a financial-loss classification. Verify a seller-won and outside-won offer (including stacked item quantities), a corrected winner, buyer won/lost/pending/refunded records, and both character and aggregate scopes.

## Future context windows

Read this document and the local `CHAT_HANDOFF.md` before deployment work. Check current Git and container state instead of treating dated snapshots as live status. The authoritative Windows publish repository remains `D:\Codex\EVE\_publish\eve-quartermaster-20260628-092452`; `D:\Codex\EVE` is a legacy tree, not an active Git repository or the running EQM server.

## HyperNet market dispositions (1.0.5 development)

Migration `0084_hypernet_market_sale` follows `0083_plex_tracker` and adds a nullable market-sale record to existing offers. Rebuild backend and frontend together. After an offer is recorded as expired, use **Record market sale**, verify gross/fees/net/lifecycle values, and confirm the expired card and seller lifetime totals reflect the lifecycle result once. Sale corrections and removal must persist after reload. No new ESI scope or SDE import is required. See [accounting and usage](hypernet-market-disposition.md). Remote deployment has not been performed by this change.

## PLEX Tracker (1.0.5 development)

Rebuild backend and frontend together and apply migration `0083_plex_tracker` through normal backend startup. Open **Finance & Trade → PLEX Tracker**, verify the global ESI bid/ask and history timestamps, then record a purchase and confirm it persists after reload. An unknown-basis opening holding must not produce a fictional profit. Public market requests require no new ESI scopes; user ledgers remain private under section permission `plex`. See [usage and accounting](plex-tracker.md). No remote deployment is implied by this note.


## Navigation distance widget

The System Distances & Warp Time addition requires migration `0080_system_distances` and backend/frontend rebuilds. Existing installations can select a system and use **Refresh ESI objects** to fill celestial positions; a full SDE reimport also populates planets, moons and belts. Verify the bottom Navigation widget, the acceleration/deceleration exclusion warning, and private structure access with the intended user. See [coverage and setup](system-distances.md).

## HyperNet node position tracking (1.0.5 development)

Rebuild backend and frontend together. Migration `0082_hypernet_node_positions` adds a nullable JSON map to `hypernet_offers`; normal backend startup applies it with `alembic upgrade head`. Existing offers start untracked and retain their financial results. No SDE fetch/import is needed for this feature.

After deployment, open an offer, mark seeded positions and a winner, save, and reload to verify persistence. Completed offers also allow map corrections. Reconcile an offer separately, then check **Node position history** on the seller board with the appropriate character selected. See [usage and sample definitions](hypernet-node-positions.md). This note does not assert that a remote deployment has occurred.

## HyperNet temporary grid references (October 3, 2026)

Rebuild backend and frontend together. Migration `0085_hypernet_grid_reference` follows `0084_hypernet_market_sale` and adds nullable metadata and PNG byte columns to offers. Backend requirements add Pillow 12.3.0. Existing offers need no image or backfill. The frontend Nginx API location now allows 10 MB request bodies; any outer reverse proxy must also allow 10 MB image uploads. Images are privately stored in the database, fetched on demand, and deleted transactionally once the offer is completed and its winning position is saved. No external OCR, image service, or upload directory is required. See [node tracking](hypernet-node-positions.md).

## Fleet Assignments (1.0.7 development)

Apply **0088_fleet_assignments** after 0087 and rebuild backend/frontend together.
No additional runtime dependencies or ESI scopes. The new **Fleet Assignments**
section defaults to ordinary member/view-only access; only Officer-and-above
roles can plan. Test create → add fitting → paste roster → multi-select/drag →
publish, then open the personal URL as two different member accounts. Each must
receive only assignments for its own currently linked characters. Confirm drafts,
archives, unresolved names, revoked links, and unrelated operation IDs do not
expose a roster. Save/load a preset and verify the new fleet has no pilots.
See [Fleet Assignments](fleet-assignments.md) for the access contract and future
Alliance Auth adapter boundary. Engagement outcomes/analytics are not part of
this first increment. This change has been implemented and tested locally;
remote installation and FRONT's AA integration remain separate steps.

## Intel Reports (1.0.7 development)

Apply migration `0089_intel_reports` after `0088_fleet_assignments` and rebuild backend/frontend together. The backend lifespan starts a database-leased public collector with resumable cursors and bounded retries. No new required secrets/scopes. Open Fleet & Community → Intel Reports as an authorized officer/director/admin/host; member recruiters also need section permission. Check an outsider character/corp/alliance without enrolling it, a page-limited collection, date-filtered systems/associates/evidence, profile history, and authorized versus denied private ESI. Private enrichment must not appear in the shared report response. Public ESI/zKill outages and partial coverage must stay visible. See [usage, retention, limits, and Alliance Auth boundary](intel-reports.md). This change has not been deployed.

## Quartermaster role

Rebuild backend and frontend together; no migration or new ESI scopes. Assign Quartermaster in User Administration and open Inventory & Industry → Quartermaster. Verify blueprint counts and nested locations, personal/corporate active jobs, and PI details across linked owners. Verify scoped Sync All progress and denied edit/general-sync requests and revoked/opted-out/unauthorized record exclusion. Corporate access probes use existing tokens and fail closed per feed. See [role access and validation](quartermaster-role.md). This change has not been deployed.

## Asset query and database connection recovery (2.0 development)

Prepared only; live deployment unchanged. See [pool settings, housekeeping scope, full-inventory snapshots and verification](database-connections.md). Backend/frontend/Compose must deploy together to enable the new response totals and Load all records UI. API pool defaults to 10 retained +20 overflow; worker 3+7; calculate combined process capacity before increasing replicas. Watchdog starts with API lifespan, scans tagged API connections every 60 seconds, and has a dry-run CLI. No database migration is introduced by this fix. The accumulated 2.0 migrations still apply when deploying that working tree.

## D-Scan (2.0 development)

Prepared in the working tree; not deployed by implementation. Rebuild backend/frontend together and apply **0092_dscan_reports** after 0091. Existing Local Scan rows default to report_kind=local; new d-scans use the same lifecycle table with kind=dscan. Lists, public reads and deletion are kind constrained. Verify SDE ship/group/category/mass coverage, the D-Scan Intel link for Intel Analyst, an anonymous public report/PDF, Local Scan isolation, scoped bulk deletion and selected-character destinations. D-scan analysis adds no private ESI scope. [Formats, limits and rollout](dscan.md).

## Unreleased report privacy / Industry Report rollout

Apply migration **0093_report_privacy** after 0092 and deploy the matching backend/frontend together. It adds user main identity and report privacy/dynamic/Battle expiry fields, and redacts legacy account labels. Named old reports resolve to current mains (Anonymous until selected); existing public visibility stays unchanged. Downgrade deletes private and Industry records before removing access-control fields, preventing older code from publishing them. See [full behavior and checks](report-privacy.md). No live deployment was performed for this implementation.

## Industry / Inventory split (unreleased)

Deploy matching backend/frontend after migration 0093; this split needs no additional migration. New private report kind `inventory` and section permission `inventory_reports` still require Assets access. Public Industry JSON/CSV/PDF always anonymize ownership and exclude unapproved general stock; pre-policy snapshots omit legacy stock and require regeneration. Dynamic selections are fixed owner/station/can or hangar choices and disable when unavailable. No ESI scope/collection changes. No deployment performed.

## Battle Report management (2.0 development)

Apply migration **0094_battle_report_corporation** after 0093 with the matching backend/frontend. Historic snapshots retain null corporation attribution; never infer it from battle participants. Verify own/private isolation, a director's attributed public reports, date-range review and a detailed PDF. [Scope, migration and tests](battle-report-management.md). This source update was prepared locally; it does not indicate a deployment.


## Intel organization membership monitoring (2.0.1 development)

Apply **0105_intel_membership** after 0104 and rebuild backend/frontend together. Adds daily shared opt-in corporation/alliance membership monitoring, manual counts, comparison windows, retained observations and alliance corporation-list changes. Existing monitors start absent/off; no network backfill or new ESI scopes. The API lifespan runs the leased public sampler; RQ does not need another queue. Verify manual refresh with monitoring off, explicit daily enable/pause/reload, partial alliance data retaining the last complete total, permissions and baseline timestamps. [Detailed behavior](intel-reports.md#corporation-and-alliance-membership-trends). This implementation has not deployed, migrated or restarted the live server.

## Alliance member corporation census follow-up (2.0.1 development)

No migration beyond 0105 and no new dependency/scope. Rebuild backend/frontend together. Alliance public-history collection now includes membership census even when the profile is cached; manual/daily count refreshes also populate the current corporation list. Existing saved profiles are not silently refreshed on report view: collect or refresh counts once. Detail expansion fetches public metadata and paced zKill counters on demand. Check complete/partial totals, CEO/icon list, search/sort/paging, cached expansion/failure notices and full-dossier navigation. No automatic child-corporation monitoring or mass killmail scrape; no deployment/restart performed in this pass. [Guide](intel-reports.md#alliance-member-corporations).

## Receipts module follow-up (2.0.1 development)

Rebuild matching backend/frontend. Receipts reuses saved-report JSON storage with kind `receipt`; no new migration/dependency/scope. Prior pending membership work still requires 0105. Existing Market permission gates personal generation/list/exports/deletion, and Navigation additionally gates local route planning/lookups. Verify paste → exclusions → credit/fee/fuel → route → preview/save, private owner isolation, explicit public share, main-character/anonymous attribution, PDF/CSV and expiry/deletion. Existing personal navigation gets Receipts added to Finance & Trade; custom shortcut layouts recognize it. Source paste/counterparties remain owner-only and are absent from all exports/public payloads. No live server restart or deployment performed. [Guide](receipts.md).


## Fighter-tube simulation (unreleased 2.4.3 addition)

Rebuild matching backend, frontend and Rust core. No migration, new dependency or ESI scope. EQM draft items retain FighterTube positions/states; exports map them to FighterBay stock. Verify a carrier's light/support limits, a mixed supercarrier wing, the Caiman's two light tubes and role bonus, reserve transfers, primary versus ammunition-limited salvo burst, target-class reductions, recall/redeploy and reload persistence. The fighter layer enriches both base-stats engines once; older Rust base engines must also be rebuilt to exclude fighters from the ordinary drone path. [Behavior and validation](fitting-fighters.md). Verify the served revision and readiness after the rollout.


## v2.4.4 publication

Application/API/package/export/user-agent version 2.4.4; Android versionName 2.4.4 / versionCode 36. Rebuild matching API/worker/frontend. No new migration beyond existing 0112 from the 2.4.3 feature set, and no new ESI scope. Fighter tubes are only a small improvement to the fitting module; it remains in development with further work planned. [Release notes](releases/v2.4.4.md).

## Mining Ledger day drill-down — v2.4.4 follow-up

Deploy matching backend, worker and frontend from `main`; no new migration, dependency or ESI scope. The original v2.4.4 release tag and Android APK remain unchanged. The existing web wrapper loads the updated interface from its configured server. Verify a daily bar opens 24 UTC record-time buckets, filters summaries/ore/pilot/system analytics and ledger/report scope to that day, then returns to the previous applied range. ESI supplies daily totals only; untimed volume must remain included and labeled. Imported timestamps are record times, not measured hourly mining. [Guide](mining-report.md#day-drill-down-v244-follow-up).

## Corporation discovery hotfix — v2.4.5

Update matching backend, worker and frontend builds. No new database migration, dependency or ESI scope. An authenticated character's affiliation refresh now ensures its actual corporation has a management ownership row before corporate asset sync. Existing missing entries are repaired by **Refresh corporation links**; EVE reauthorization is not required for this fix. Public metadata-only refresh remains non-enrolling, hidden choices are retained, and corporate analytics still require successful authorized corporate sync evidence. Verify a newly linked corporation appears with its existing eligible token, refresh twice without duplicate rows, and retain hidden corporation settings. Source publication and APK availability do not themselves update a running server.

## Jump Fatigue planner — v2.4.6

Deploy matching backend, worker and frontend version surfaces. This calculator is client-side and requires no new migration, dependency or ESI scope. Plot a route; enter starting blue/red timers and UTC time; verify the plotted hull profile and per-jump schedule. Replot via an alternate and retain entered timers. Earliest/clear-blue strategies, extra waits and mobile timeline scrolling are covered. Inputs are manual, not live character timers; timer waits exclude travel and capacitor recovery. [Guide](jump-fatigue.md).

## Optimal Attribute Remapper — v2.4.7

Deploy matching backend/worker/frontend and Android build 39 version surfaces. The new protected POST `/api/esi/character-skills/{token_id}/remap-input` reads live ESI attributes, skills, queue and optional active-clone implants; imported SDE supplies ranks, primary/secondary attributes, implant bonuses and the timed accelerator catalog. No new migration, dependency or mandatory scope. Automatic implants use the existing optional implant scope. Verify endpoint registration, anonymous rejection, a permitted pilot's on-demand snapshot, all seven implant scenarios, base-total validation, timed accelerator expiry, copy values and phone table scrolling. Ambiguous effective/base splits require manual verification. No game-writing ESI calls. [Guide](attribute-remapper.md).


## EQM 2.4.8 notifications and moon planning

Apply migration `0113_notification_delivery`, verify the seven new tables and deploy matching API/worker/frontend. New source settings and tracking rules default off. Check anonymous delivery/undock/moon endpoints remain 401 and health reports the exact release revision. No live email should be sent as a deployment check; SMTP configuration and a user-owned opt-in are required. Browser notifications need HTTPS and an open tab. See [Notification and Windows-host setup](notification-delivery.md), [Moon planning](moon-drill-scheduling.md) and the [future Web Push plan](web-push-plan.md). Preserve DB/Redis volumes, private environment secrets and host addresses during a later Windows move; this release does not migrate hosts.

Calendar imports require the optional `esi-calendar.read_calendar_events.v1` scope on the developer application and fresh consent for the chosen own pilot. See [Calendar import](calendar-import.md). `/api/calendar-import/settings`, previews, details and finalization must remain authenticated and permission-scoped. No calendar-response/write scope is needed.


## Header event carousel — follow-up after 2.4.8

Deploy matching API and frontend (normal updater also rebuilds worker). No migration, dependency, mandatory scope, version bump, tag or APK is introduced by this follow-up. The new authenticated `GET /api/events/upcoming` returns at most five future scheduled events after current audience/section/source visibility checks. Keep `/events/next` compatibility. Verify anonymous 401, exact health revision and the served compiled assets. [Behavior](event-carousel.md). User requested immediate source publication/deployment; formal numbered release notes belong to the next version.


## HyperNet history planning — v2.4.9

Deploy matching API/worker/frontend version surfaces, Android build 41. No new migration, dependency or ESI scope; schema remains 0113. Verify the history footer opens a new draft with the opened record’s type ID, spend and location, and cancellation clears the seed. Include the previously deployed header carousel in this numbered release. [Workflow](hypernet-history-planning.md).


## Current holdings and Host ownership — v2.4.10

Deploy matching backend, worker and frontend. No new migration, dependency or ESI scope. Complete character/corporation asset feeds now reconcile owner ESI stock atomically; incomplete feeds retain inventory. No mass sync runs at deployment. Refresh assets and regenerate Ship Reports for fresh counts; old reports and analytics remain snapshots. Verify Host-only ownership JSON/CSV/PDF, current-role revocation and explicit Grant Host access retaining other roles. SSO-only/additive Hosts count for last-Host protection. No live account is promoted automatically. Android source advances to build 42; published APK/GitHub release remain 2.4.9 for this web deployment. [Usage](ship-ownership.md).

## Skill Point History — v2.5

Deploy matching API/worker/frontend at 2.5.0; schema remains 0113. This owner-only history reader needs the Skills permission and no new ESI scopes. Existing snapshots are retained, and future trained/unallocated balance changes are preserved inside the hourly checkpoint window. Verify selected-pilot isolation, combined-SP accounting and coverage before interpreting an injection estimate. See [usage and limits](skill-point-history.md).

## Manufacturing templates and facilities — v2.5.1

Apply migration `0114_manufacturing_facility` after 0113 and deploy matching API, worker and frontend 2.5.1. The nullable facility column preserves older jobs as unknown; no backfill or new ESI scopes. Verify draft/completed **Duplicate as draft**, independent Save ledger, cleared start/sale/invention outcomes, facility corrections on existing jobs and reload persistence. Facility is a label; material quantities must already include applicable bonuses. The existing Android 2.5 APK loads the hosted interface.

## Market Orders — v2.5.2

Apply **0115_market_orders** after 0114; deploy matching backend, worker and frontend. Current core SSO authorization includes the character-orders and structure-markets read scopes when the new Market Orders section is enabled. Reconnect pilots missing scopes in ESI Sync. No auto-collection runs at deployment: the page queues due snapshots on open and while visible. Check owner isolation, exact-location comparisons, freshness, own-alt exclusion and missing structure access. Android **2.5.2 / build 46** is freshly rebuilt with the existing signing certificate. See [usage and limits](market-orders.md).


## Attribute Remapper hotfix — v2.5.3

Deploy matching backend/worker/frontend version surfaces; schema remains 0115. Android 2.5.3/build47 is rebuilt with the existing signing lineage. Inputs match EVE fixed Base Points plus green Remappable points; recommendations/copy show increase/decrease/no change. Active-accelerator inference requires an explicit user assertion and review. No game writes, new scopes or migration. Verify all seven implant scenarios, unknown-bonus handling, current/optimal allocations and mobile table scrolling.


## Planet Resources — v2.6

Apply migration **0116_pi_resources** after 0115 and deploy matching backend/worker/frontend 2.6.0. Four additive tables preserve public community observations, cache leases, scoped survey history and reviewed previews. No new scopes/dependencies or automatic publishing of player data. Import local SDE planet/stargate data before using matching/nearby search. Host/Admin page-open checks the one fixed community feed at most daily; normal GET reads only saved data, retains last good data on failure and never calls ESI. Verify anonymous401, personal/shared isolation, preview conflicts, provider status and mobile table. Android2.6.0/build48 uses the existing certificate. [Guide](pi-resources.md).


## Scoped integrations and EQMBot — v2.6.1

Apply additive migrations 0117_integration_keys and 0118_eqmbot after 0116; deploy matching API/worker/frontend. Start the optional eqmbot-worker with Compose profile eqmbot using the existing project/overlays and TOKEN_ENCRYPTION_KEY. Six services run on the Windows host; PostgreSQL/Redis volumes and Caddy stay unchanged. The signed interactions endpoint responds only after Discord application configuration; absent credentials means paused. Verify normal readiness, exact revision/version, schema0118, anonymous denial on key/bot management and personal integrations, unsigned interaction rejection, and a healthy dedicated queue worker. Do not create live credentials, messages or watches as a deployment probe. Android2.6.1/build49 is rebuilt with the existing signing certificate. [Setup](eqmbot.md) · [API contract](integrations-v1.md).


## EQMBot reports/watch hotfix — v2.6.2

Deploy matching backend, regular worker, eqmbot-worker and frontend. Schema0118 unchanged; no migration or new dependency. Preserve bot configuration, encrypted credentials, linked keys, watches/cursors, Compose profiles/overlays and data volumes. Rebuild Android2.6.2/build50 using the existing signing identity. Verify current app/revision, API download authentication, cached-only PDF operation and dedicated worker registration. Do not generate live keys/watches or send Discord messages as probes.


## Jump routing — v2.6.3

Deploy matching backend/frontend/both workers. No migration; schema0118 unchanged. Preserve paired/shared keys and bot policies; do not auto-grant navigation:keepstar. Re-register commands explicitly via Settings → EQMBot → Manage EQMBot → Register Discord commands after deployment. The new routing option requires this schema update. Private Keepstar routes require own pairing with navigation:jump+navigation:keepstar; shared public keys remain prohibited. Fresh Android2.6.3/build51 uses the existing certificate. Verify the published OpenAPI routing enum, scope annotation, actual route reply/text formatter and anonymous/private-scope denials. No live registration/message is a deployment probe.


## Route activity — v2.6.4

Deploy matching backend/frontend/both workers. No migration; schema0118 unchanged. The backend lifespan starts the leased public hourly collector; allow up to three hours for full reported-hour coverage after first startup. Preserve existing bot/shared/paired keys and policies; grant no scopes automatically. Both /eqm route and /eqm jump add activity and full TXT+JSON without changing slash options, so no command re-registration is needed. Fresh kill lookup requires effective navigation:intel plus the shared heavy allowance. Verify optional include_activity inputs, complete/partial/unknown statuses, timestamps, bounded public kill refresh and continued private Keepstar denials. Fresh Android2.6.4/build52 retains the established certificate.


## PI network and Intel names — v2.7.0

Deploy matching backend, frontend and both workers. Backend startup applies migration0119_pi_survey_size after0118, adding nullable size fields without replacing SDE geometry. Preserve existing scopes, survey ownership and bot settings. Rebuilt Android2.7.0/build53 uses the existing certificate. Verify PI grouping/size geometry/price unknown states, authenticated survey preview/history and Intel names in JSON/PDF; do not import player surveys or generate keys as a deployment probe. Existing saved snapshots remain immutable. Slash command options unchanged; no command re-registration needed.


## PI nearby finder and CSV import — v2.7.1

Deploy matching API/frontend/both workers; schema0119 unchanged. Preserve survey data, ownership, scopes and bot configuration. Finder location and destination actions use owner-selected existing effective EVE scopes plus Navigation permission; no automatic grant. Verify private-no-store/anonymous401 on nearby routes and a read-only manual-origin lookup, without sending a live waypoint as a probe. CSV import still requires reviewed Apply. Android2.7.1/build54 uses existing certificate. No Discord re-registration.


## Detailed EQMBot PI resources — v2.7.2

Deploy matching backend/frontend/both workers and static integration specification. Schema0119 unchanged; no new migration/dependency/EVE consent. Preserve existing keys, surveys, roles, channels and watches. Re-register Discord commands explicitly after deployment for count/public options. Public planet replies require new pi:resources:public, selected on a replacement custom key or explicitly generated/rotated managed public-tools key by a current PI-authorized administrator; no automatic scope expansion. Private pi:resources pairing remains valid. Verify public endpoint denies anonymous/old-scope keys, owner-scope isolation, community-only projection, real runtime command options, unchanged database volumes, and APK2.7.2/build55 signing lineage. No live key rotation, registration or Discord message as a deployment probe.


## EQMBot character killboard watches — v2.7.3

No migration or new consent scope. Deploy matching backend/frontend and worker images. Verify `character_kills` validation, exact character resolution, corporation-watch isolation, five-minute minimum validation, cold-start baselines, delivery deduplication and unchanged database volumes.


## PI correction tools and Discord Intel formatting — v2.7.4

No migration or new dependency. Deploy matching backend/frontend and both workers with the static integration specification. Preserve existing credentials, roles, channels, surveys, watches, database and Redis volumes. Re-register Discord application commands explicitly after deployment so the updated `/eqm planets` security options are published. Verify high/low/null/no-null filtering, full planet labels, inline per-resource editing, and a Discord-formatted Intel response with its authenticated PDF URL. Android 2.7.4/build57 uses the existing signing certificate.


## Planet Resources correction controls hotfix — v2.7.5

No migration or new dependency. Deploy matching backend/frontend and both workers with the existing schema 0119, credentials, roles, channels, surveys, watches, database and Redis volumes preserved. The action column is sticky and interactive, and opening a per-planet editor or history panel scrolls it into view. Verify inline editing and history from a long Planet Resources result set, plus normal readiness/version and exact frontend assets. Android 2.7.5/build58 uses the existing signing certificate. Slash command schemas are unchanged; no Discord re-registration is required.


## Skill point rate calculator — v2.7.6

No migration or new dependency. Deploy matching backend/frontend and both workers with schema 0119, character queues, implants, credentials, and volumes preserved. Verify the Skills remap calculator's current and selected-remap SP/hour, weighted queue average, per-skill rates, Alpha/Omega multiplier, implant bonuses, and booster expiry mid-skill. Android 2.7.6/build59 uses the existing signing certificate. No Discord re-registration is required.


## Editable PI POCO tax observations — v2.7.8

Apply migration `0120_pi_poco_tax` after `0119_pi_survey_size` and deploy matching backend, worker and frontend images. The nullable fields preserve existing surveys and support personal/shared POCO Tax % observations with history and explicit clear-to-inherit rows. Verify per-planet editing, CSV template/import preview, personal/shared precedence, sortable table display, history and migration readiness. Android 2.7.8/build61 uses the existing signing certificate. No ESI scope or Discord command re-registration is required.


## Explicit remap allocation guidance — v2.7.7

No migration or new dependency. Deploy matching backend/frontend and both workers with schema 0119, character queues, implants, credentials, and volumes preserved. Verify the prominent 14-point allocation card, exact per-attribute green-point targets, and the distinction between remapping points and unallocated SP. Android 2.7.7/build60 uses the existing signing certificate. No Discord re-registration is required.

## Commander pilot names · v2.7.10

Rebuild the web app, backend and workers together. The My Journey download opens the 2.7.10 release. Verify the Windows ZIP, pilot name preferences and original-name pairing. Local aliases and pronunciations stay in pilot-names.json on Windows. Schema 0120, Redis and ESI scopes are unchanged.

## Live combat · v2.7.9

Deploy matching backend, frontend and workers. No schema change from 0120. Use the existing Redis service. The separate Windows beta targets the hosted HTTPS API and is distributed as an optional release asset. Pairing requires Navigation access and a linked pilot. Anonymous reads, pairing and uncredentialed uploads must be rejected. Confirm the five Commander routes in OpenAPI, the matching UI build, worker readiness and the private no-store responses. Existing ESI scopes are unchanged. Rolling back application images stops reporting and the temporary Redis keys expire automatically.

## Blueprint calculator · v2.7.11

Rebuild the frontend, API and workers. Use the existing SDE and asset sync. Schema 0120 is unchanged. Verify the manufacturing search and stock routes reject anonymous requests. Check a personal hangar and a nested corporation container with a permitted account. No additional ESI scopes are needed.

## Commander history, direct enlistment timers and manufacturing reports · v2.7.12

Back up the database before updating. Apply 0121_combat_history and 0122_commander_hauling in order. Rebuild the API, frontend and both workers together. Preserve existing volumes and queues. Verify anonymous rejection on recording and PDF endpoints. Rolling back the application can retain the additive schema. Downgrading 0121 drops saved recordings.

## Ships and EQMCom · v2.7.13

Rebuild the frontend, API and both workers. Keep the existing 0122 schema and volumes. Verify that Ships, draft creation and observation import require a signed-in account. The new features need no additional ESI scopes. Public order lookups and character resolution require ESI connectivity.

## Fleet intelligence · 2.8.0

Fleet reports reuse Intel collections, the source cache and canonical killmail tables. There is no fleet-specific migration. Preserve other pending migrations and queues. Roll out matching API, Intel worker and frontend code together. Drain active fleet jobs before rolling back to a worker without the fleet stage. Confirm public API pacing, worker progress, snapshot expiry and anonymous rejection for collection and private PDFs. Check cache size and response time on a busy alliance. Android source build 67. No new ESI scopes.
