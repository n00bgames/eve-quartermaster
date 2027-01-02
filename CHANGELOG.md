# Changelog

All notable changes to EVE Quartermaster are tracked here.

Version sections are written as user-facing release notes first, with implementation detail included where it helps operators understand deployment or testing impact.

## [2.8.14] - 2027-01-02

- Keep quoted quantities and stock by default when editing prices or fees. Completed components no longer remove purchased inputs from the customer estimate.
- Compare the largest price changes before sharing. Choose to rebuild from the current plan when quantities need to change.
- Enter purchases outside the quote by name or attach a screenshot without charging twice. See projected costs for outstanding purchases.
- Update the Android wrapper to build 81. Existing estimates, receipts and tracking links remain in place.

## [2.8.13] - 2027-01-01

- Run two independent recorders, Moon mining and Resources in one Commander beta.5 window.
- Pair a PC with the EQM dashboard for live monitoring and saved session playback. Compare CPU and memory samples across window states.
- Track active and session m³/s by pilot and ore, including drone estimates and critical bonuses. Review totals in reports and fleet history.
- Update the Android wrapper to build 80. Self-hosters should back up PostgreSQL before migrating to 0137_merge_purchase_dashboard.

## [2.8.12] - 2027-01-01

- Choose stats in **Analytics → Yearly Wrap → Share image** and preview up to 12 per page. Download a PNG or copy the image in supported browsers. Pilot names are hidden by default. Images are generated locally.

## [2.8.11] - 2027-01-01

- Open **Analytics → Yearly Wrap** to explore a UTC year across your own pilots or select one character. The default is the last completed year.
- Compare ship counts, full killmail values and destroyed ISK by month. Shared kills count once per account. Capsules and other non-ships appear separately.
- Review wallet flow, skill and asset changes, mining, production, travel and more from retained EQM history. Access and opt-outs apply. No database migration or new ESI scope is required.

## [2.8.10] - 2026-12-31

- Use **Update customer estimate** after recording purchases. The existing customer link compares actual costs with the revised quote. **Save draft** keeps edits private, and hidden estimates stay hidden.
- Keep receipts, timestamps and screenshots attached to the correct materials when invoice lines change order. Purchased units that appear in hangar stock count once.
- EQM identifies any purchased material missing from the revised quote or listed below the quantity already bought. The previous estimate remains intact until the conflict is resolved.
- Android build 77 accompanies this release. No database migration is required.

## [2.8.9] - 2026-12-31

- Compare Acquisition Cost, Market Price and Charge to Customer on builder and customer invoices. See each item's discount or overcharge against the selected market.
- Pull an ESI appraisal to fill customer charges automatically. Manual overrides stay fixed until you choose **Use market**.
- Record separate costs for stock and planned purchases. Confirmed purchases show the average price paid while the shared estimate stays fixed.
- Android build 76 accompanies this release. The database stays at 0136_ship_purchases.

## [2.8.8] - 2026-12-31

- Keep the original ship estimate and record purchases manually or review quantities and prices read from a cropped wallet screenshot.
- Customers can compare the estimate with running costs, open attached receipts and see the final difference. On-hand supplies and extra charges count once.
- Apply database migration 0136_ship_purchases after 0134_ship_invoices. Android build 75 accompanies this release.

## [2.8.7] - 2026-12-31

- Separate stock used from purchases on ship invoices. Each section shows quantities and an ISK subtotal. Both use the same unit price per item.
- Check the stock allocation again before sharing. Previously shared invoices keep their original figures until updated.
- Android build 74. No new database migration.

## [2.8.6] - 2026-12-31

- Split a ship order into individual builds with separate BPCs, efficiencies, sourcing, customer progress and timestamped checklists.
- Price purchased components and build inputs through market appraisals or manual rates. Add flat charges and share a fixed invoice on the existing customer link.
- Apply database migration 0134_ship_invoices after 0132_ship_components. Android build 73.

## [2.8.5] - 2026-12-31

- Check off the required quantities on a saved hull job. The first check shares all hull inputs, pending lines, progress and UTC completion times on the existing customer link. You can hide the list independently of selected Industry jobs.
- Undo a check to clear its timestamp. Re-saving keeps completed lines when type and quantity match. [Release notes and screenshots](docs/releases/v2.8.5.md)
- Apply migration `0132_ship_components` after `0130_ship_job_projects`. Android build 72.

## [2.8.4] - 2026-12-31

- Show selected synced EVE jobs on an existing customer link. New jobs stay hidden until the builder shares them. Customers see runs, progress and finish times without installer, facility or cost details.
- Filter jobs by product, installer, job ID or status. Remove selections without changing the customer URL. [Release notes and screenshots](docs/releases/v2.8.4.md)
- Apply migration `0130_ship_job_projects` after `0128_ship_jobs`. Android build 71.

## [2.8.3] - 2026-12-31

- Saving a ship plan creates or updates one private job in Industry and Manufacturing. Build status stays in sync with the queue.
- Share one customer’s order through a read-only, revocable progress link. [Screenshots and guide](docs/releases/v2.8.3.md)
- Apply migration `0128_ship_jobs` after `0126_ship_orders`. Updated Android to build 70 and restored the original frontend tslib dependency pin.

## [2.8.2] - 2026-12-31

- Accept ship requests with a public link and manage a private, reorderable Industry queue. Pause or replace the link and track requests through delivery.
- Plan builds with per-copy runs, ME and TE. Add missing recipes from local SDE names or pasted input lists, then save the chain with the order. Plans do not reserve stock or blueprint runs across orders.
- Android build 69. Migration 0126_ship_orders follows 0124_shared_inventory. No new ESI scopes. [Guide](docs/ship-orders.md) · [Release notes and screenshots](docs/releases/v2.8.2.md)

## [2.8.1] - 2026-12-30

- Share up to ten personal hangar cans and an optional Ships tab with another EQM account. Exclude hull classes, preview the recipient's view, edit or revoke access.
- Browse searchable, sortable stock after each asset sync with combined quantities, sizes, volumes and estimated ISK where available. [Guide](docs/shared-inventory.md) · [Screenshots and release notes](docs/releases/v2.8.1.md)
- Android build 68. Apply 0124_shared_inventory directly after 0122_commander_hauling. No new ESI scopes.

## [2.8.0] - 2026-12-30

- Fleet Intelligence is in development. Treat reconstructed fights as intelligence signals only. Verify with killmails and current scouting.
- EQMBot adds fleet coverage and recent activity to corporation and alliance Intel replies with PDF and JSON attachments.

- Compare 180, 90, 60 and 30 days of corporation or alliance combat, with six separate periods for detecting changes in fleet composition.
- Group public killmails into estimated engagements. Review recurring hull combinations, observed group sizes, structure kills, capital timing, opponents, co-attackers and a system-by-hour heatmap.
- See cached results while the Intel worker collects missing months. Coverage and sample limits remain visible.
- Save frozen fleet assessments and export JSON, PDF or dossier Markdown. Scoped reports prefer current organization profiles with a ticker when cached names disagree.
- Android source build 67. Fleet intelligence needs no additional database migration or ESI scope. [Screenshots and release notes](docs/releases/v2.8.0.md).

## [2.7.13] - 2026-12-28

- Browse your linked pilots’ ships by facility, view empty hulls first and price Corporate Exchange drafts as a percentage of Jita Sell, Split or Buy.
- Review reports in EQMCom. Verify character IDs before importing private observations, save combat and hauling records, and keep mining summaries in this browser.
- Compare EVE client resources by focus state and plan for larger fleets. Resource samples stay on your device.
- Commander 0.1.0-beta.4 adds resource monitoring and six-pilot Moon mining with per-pilot drone selection, estimated laser time, individual voice alerts and session recovery.
- Android build 66. Database schema 0122 is unchanged.

## [2.7.12] - 2026-12-27

- Start a 24-hour direct enlistment timer from Commander or Characters. Confirm the pilot and save the timer in this browser.
- Review market screenshots, calculate weighted unit costs, transfer purchases to Build Inputs and export manufacturing PDFs.
- Commander 0.1.0-beta.3 adds optional combat history, hauling reports and remembered pilot pairings.
- Android build 65. Apply migrations 0121 and 0122. [Release notes and screenshots](docs/releases/v2.7.12.md).

## [2.7.11] - 2026-12-27

- Plan manufacturing from the local SDE, with per-blueprint material efficiency, component build order and build, buy or exclude controls.
- Select up to five visible stations, hangars or containers. Overlapping sources count once. Copy pickup manifests and an EVE multibuy for the balance.
- Android build 64. Schema 0120 and ESI scopes are unchanged. [Screenshots and release notes](docs/releases/v2.7.11-planner.md).

## [2.7.10] - 2026-12-27

- Set local callsigns and preview pronunciations in EQM Commander 0.1.0-beta.2. Replay alerts use the spoken name. The recorder and review show aliases beside the original EVE name, which still identifies your pilot for pairing.
- Look for the EQM COM badge on the Windows app and tray icon. My Journey now links to the new beta. Android build 63 loads the same hosted service.

## [2.7.9] - 2026-12-26

- Add optional live combat totals for a linked pilot in My Journey. One-time pairing, automatic expiry and owner-only controls keep sharing private.
- Bundle EQM Commander 0.1.0-beta.1 for Windows separately. Record one English Gamelog locally, review time ranges, route Commander speech and edit mining reports.
- Android build 62. No database migration, ESI scope changes or Discord registration.

## [2.7.8] - 2026-12-16

- Add editable per-planet POCO Tax % observations to Planet Resources, with personal/shared provenance, history, clear-to-inherit behavior, sortable table display, and reviewed CSV import/template support.
- Add migration `0120_pi_poco_tax`; preserve existing surveys, community observations, credentials, queues, watches and deployment volumes. Android wrapper version 2.7.8 is build 61.

## [2.7.7] - 2026-12-15

- Make the remapper's recommended green-point allocation explicit and visible before the timing metrics.
- State exactly where to spend each of the 14 neural remapping points and distinguish those points from unallocated skill points.
- Preserve schema 0119, existing character data, queues, implants, credentials, and deployment volumes.

## [2.7.6] - 2026-12-15

- Add a comprehensive skill-point rate calculator to the remap workflow.
- Show current and selected-remap SP/hour, active queue-item rates, weighted queue averages, per-skill durations, and booster savings.
- Model active implants, Alpha/Omega speed, cerebral accelerators, and boosters that expire in the middle of a skill.
- Preserve schema 0119, existing character data, queues, implants, credentials, and deployment volumes.

## [2.7.5] - 2026-12-15

- Fix Planet Resources action controls on long tables by keeping the action column interactive and visible.
- Automatically bring the per-planet survey editor and history panel into view when opened, with keyboard focus support for correction workflows.
- Preserve schema 0119, existing surveys, credentials, watches, and deployment volumes; this is a frontend/backend version hotfix with no migration or new dependency.

## [2.7.4] - 2026-12-11

- Add high/low/null/no-null security filters to PI searches and `/eqm planets`.
- Show complete planet labels (for example, `Hakisalki I`) and provide an inline per-planet survey editor with independent resource corrections.
- Add Discord-safe Intel formatting with an authenticated full-report PDF URL while preserving the JSON response mode.
- Align integration documentation, OpenAPI metadata, and release versioning at 2.7.4; schema 0119 and existing credentials, surveys, watches, and volumes are preserved.

## [2.7.3] - 2026-12-10

- Add independent character killboard watches alongside corporation killboard watches; character watches monitor only the selected pilot and never broaden to the pilot's corporation.
- Lower the minimum watch interval from 15 minutes to 5 minutes while retaining bounded public-source polling, baselines and delivery deduplication.
- Update EQMBot watch management, API validation, operator documentation and focused coverage.

## [2.7.2] - 2026-12-10

- Extend EQMBot planet searches with `count` (default five, up to twenty), explicit gate-jump range, ranked resource readings, security, provenance and readable complete TXT/JSON attachments.
- Add shareable community-only PI resource API access through an explicit `pi:resources:public` scope and `public:true` planet commands. Preserve private owner/shared survey precedence for default paired replies; public output excludes all manual surveys.
- Return typed PI resource contracts, filter eligible planet types before ranking, prefer nearby systems on ties, distinguish zero from unknown, and support exact planet lookup before pagination. No migration or live ESI/provider refresh. After updating, re-register `/eqm` for the new options and explicitly rotate/select the new public scope.

## [2.7.1] - 2026-12-10

- Open a nearby-planets card from P0 product-chain resources, defaulting to your main character with an owner-only character selector, gate-range/richness filters, explicit unknown densities and manual origin fallback.
- Send a planet's system to the selected character with Set destination. Append waypoints by default; replacing them is explicit and uses existing Navigation permission and EVE consent.
- Make Planet Resources CSV import visible in the toolbar and download an actual CSV template. Keep editable preview, validation, personal/shared visibility and explicit Apply.

## [2.7.0] - 2026-12-10

- Add a PI account/pilot overview with extraction, configured recipes, replenishment deficits, surplus output, storage fill and cached gross-value estimates. Preserve filters and existing building details.
- Give Planet Resources icons, density shading, type chips, sortable SDE radius/diameter and separately scoped reported sizes. Import and correct sizes through reviewed surveys/history; requires migration 0119_pi_survey_size.
- Add SDE P0–P4 product catalogs and horizontal single-chain diagrams with dashed connectors, shared ingredient nodes and per-item ESI averages or bounded on-request station sell minima. Missing/stale quotes remain explicit.

- Resolve missing corporation/alliance names inside Intel dossiers, affiliation/history rows, associated entities and scoped API/EQMBot reports using bounded shared public ESI metadata lookups. Reuse verified names and prevent generated ID labels from overriding them.
- Lead organization identity cards and PDF identity rows with names, retaining IDs as references. Explain unresolved names without inventing identity data; previously saved snapshots remain immutable.

## [2.6.4] - 2026-12-09

- Add per-system three-reported-hour gate-jump, ship-kill and pod-kill summaries to EQMBot gate and jump routes, including the origin. Label partial/missing/stale history explicitly; retain compact global hourly snapshots using cached public ESI feeds.
- Include each system's three latest known public killmails with timestamps, hulls, values when known and zKill links. Both commands attach complete text itineraries plus JSON; long Discord replies point to the full attachment.
- Add optional `include_activity` to both scoped routing endpoints. Fresh kill lookups require effective `navigation:intel`, share heavy quotas/leases/source cooldowns and have route-wide time/system limits. Existing private Keepstar boundaries remain enforced. No migration, new EVE consent or dependency.

## [2.6.3] - 2026-12-09

- Show the actual jump system chain and per-leg distance/fuel/required waypoints in EQMBot replies; attach a full text itinerary alongside JSON and clearly mark overflow instead of silently truncating long routes.
- Add green, non-red, any_station, keepstar and pos_safe routing choices. Explicit Keepstar routes require imported Keepstars at every stop/waypoint and a private paired navigation:keepstar scope; POS-safe checks open-space geometry without claiming a verified tower or access.
- Extend the scoped API/OpenAPI contract and pairing scope selection, preserving public/private boundaries and final scope checks. No migration or automatic permission grant.

## [2.6.2] - 2026-12-09

- Add readable PDF exports for scoped Intel, D-Scan and Local Scan calls; EQMBot attaches a PDF plus detailed JSON while retaining role/channel/key checks before delivery.
- Auto-refresh new or stale Intel targets when the key has `intel:refresh`, with shared source cooldowns, durable heavy quotas, cached-only opt-out and explicit missing/partial/error/empty statuses.
- Include public ESI corporation membership separately from observed combat pilots, UTC activity charts, public co-attacker evidence, hulls, systems and combat tendencies. No staff notes, sightings or private ESI are exposed.

- Split EQMBot saved-watch management from creation, with edit, pause/enable and confirmed-delete controls and an explicit empty state.
- Reset all watch fields, market searches/results and edit selection after successful saves; retain drafts on failures and show local validation/server errors beside the form.
- Explain the existing 15-minute minimum, block invalid submissions locally, and verify multiple independent corporation watches through creation/edit/deletion/reload. No schema or polling-limit change.

## [2.6.1] - 2026-12-09

- Add Profile integration API key management: one-time secrets, hashed storage, expiry, per-key scopes/quotas, current-permission checks, history and revocation.
- Add versioned public-data integration adapters for intel resolve/read/refresh, market prices/SDE items, gate/jump routes, system intel/gatechecks and ephemeral D-Scan/Local Scan.
- Add migration 0117_integration_keys; API keys cannot authenticate ordinary web or private ESI endpoints. Public jump routes exclude private imported Keepstars.
- Add EQMBot’s sixteen signed Discord slash subcommands, Settings configuration, role/channel allowlists, private account pairing and optional dedicated worker; migration 0118_eqmbot.
- Add explicitly owner-bound cached PI/skill/queue/SP reads, personal survey comparisons, public SDE/ESI metadata, and configurable heavy-operation quotas.
- Add opt-in public corporation killboard and market watches with baseline, lease, deduplication, backoff and uncertain-delivery status. No live Discord application or messages were activated.

## [2.6.0] - 2026-12-09

- Add Planet Resources in PI: searchable, sortable SDE planet comparisons with region, nearby jumps, resource density and coverage filters.
- Add one bounded, cached community feed and distinct normalized extraction indices; show unknown observations, stale snapshots and source dates honestly.
- Add private-by-default survey entry and CSV/TSV previews, permission-scoped shared observations, conflict checks, override history and inherited-value restoration.
- Apply additive schema 0116_pi_resources. No new ESI scopes. Rebuild Android 2.6.0 / build 48 with the existing signing lineage.

## [2.5.3] - 2026-12-09

- Fix confusing remapper inputs: separate the fixed 17 Base Points from green Remappable points, and display exact increases/decreases plus final allocations.
- Explicitly recover current allocations using a user-confirmed active accelerator; preserve legal-point validation and separate implant bonuses.
- Fresh Android APK 2.5.3 / build 47; no schema change or new scopes.

## [Unreleased]

## [2.5.2] - 2026-12-08

- Added private Market Orders: character/location/search filters, sell quantities and values, undercuts, own-alt exclusion, nearest-five price comparisons, ties and lowest competing sells.
- Durable shared market caching, authorization-scoped structure books, conditional requests, complete-page validation and freshness/error handling. Current core authorization includes market-read scopes only when the section is allowed.
- Migration 0115; rebuilt Android APK 2.5.2 / build 46.

## [2.5.1] - 2026-12-02

- Manufacturing: duplicate a saved draft or completed job from its ledger card or the selected draft toolbar. The editable copy keeps inputs, quantities, prices, notes and activity settings; saving creates a separate ledger entry.
- Copies reset start times and output outcomes, with a new name and independent line items. Optional facility names can be recorded or corrected on any ledger job and are copied into new drafts. Migration 0114 adds a nullable facility field; no new dependency or ESI scope.

## [2.5.0] - 2026-12-01

- Skills → SP History: personal pilot/all-pilot history over 30 days, 90 days, one year or all recorded observations; cumulative trained/unallocated/combined gains, monthly changes, largest intervals and CSV export.
- Configurable training-rate scenario estimates extra SP without presenting it as an injector count. Ignore copied/category snapshots, avoid roster-baseline gains and double-counted allocations, and show actual coverage rather than reconstructing missing history.
- Preserve changed trained/unallocated SP within the normal hourly snapshot window and register the unallocated-SP metric. No new tables, dependencies or ESI scopes.
- Fresh Android 2.5.0 / build 44; first-launch default uses the public HTTPS URL, while saved custom server settings remain unchanged. Fitting remains in development, with future work to come.

- Treat superseded character/corporation asset snapshots as skipped instead of failed, preserving newer inventory and removing false red errors from bulk sync results. Real sync failures remain errors; no schema or scope changes.

## [2.4.11] - 2026-12-01

- Coordinate EVE SSO credential rotations across normal syncs, Journey tracking, and the undocked reporter; wait for the latest saved rotation instead of producing false authorization-change errors. Retain revocation, ownership and scope checks. PostgreSQL deployments use the existing Redis service for cross-process coordination; no schema, dependency or ESI scope changes.

## [2.4.10] - 2026-11-30

- Reconcile current character/corporation ESI asset holdings after complete valid syncs; preserve manual stock, saved reports and analytics.
- Host-only account/pilot/corporation ship ownership overview, search and private exports.
- Explicit Grant Host access action, role audit and safeguards for SSO/additive/last Host accounts. No automatic promotion.
- Matching web/API/worker versions and Android source build 42. No new migration, dependency or scope; existing published APK remains 2.4.9.

## [2.4.9] - 2026-11-30

- HyperNet item history: open a new offer prefilled with the opened bid’s item, recorded spend and location. Values remain editable, no other losses are added, and saving remains explicit. Seller-detail history preserves acquisition cost and quantity.
- Matching application/API/export versions and fresh Android 2.4.9 / build 41. No new migration, dependency or scope. Fitting remains in development.

- Header calendar widget: hover to rotate through up to five permitted future scheduled events every four seconds; mouse leave restores the nearest event. Previous/next controls support touch and keyboard, focus pauses rotation, and reduced-motion settings disable automatic rotation. The existing event briefing stays linked to the displayed card. No schema change.

## [2.4.8] - 2026-11-30

- **Selective EVE calendar import:** preview your linked pilot’s events, select which to import, then add EQM metadata before finalizing. Copies are private by default; sharing uses the chosen EQM audience. Optional read-only ESI consent; no changes or RSVPs are sent to EVE.

- Added opt-in, owner-private undocked rules with ship hull/class matching, duration thresholds, scoped read-only ESI consent and per-rule browser/SMTP delivery.
- Added a durable, permission-checked notification outbox and source preferences for existing structure timer notices, calendar reminders and unread PM subjects. Browser permission/HTTPS and SMTP setup are explicit; closed-browser Web Push remains a documented follow-up plan.
- Added manual moon extraction/fragment firing plans before a refinery is online, with a linked, role-scoped EQM calendar event and safe reschedule/cancel/complete controls.
- Moved the next visible calendar event to the leading header position and retained it on mobile and all interface templates.
- Migration 0113_notification_delivery; fresh Android 2.4.8 / build 40 and matching runtime/API/export versions. Deploy API, worker and frontend together. No EVE-calendar event creation or in-game drill action. Fitting remains in development, with more work to come.


## [2.4.7] - 2026-11-29

- Skills: Optimal Attribute Remapper evaluates all 2,885 legal allocations for the remaining ESI queue, with estimated time saved, availability and copyable base values. [Guide](docs/attribute-remapper.md).
- Independently optimize current implants and full +0…+5 sets. Add SDE cerebral accelerators, Biology and editable time remaining; boost expiry is simulated during training.
- Account for partial active levels, completed entries and repeated skill levels. Invalid/missing metadata and ambiguous effective/base attribute splits suppress recommendations. Analysis is read-only in EVE; stated continuous-training and single-remap assumptions apply.
- Fresh Android **2.4.7 APK / versionCode 39**, with matching application, API, export and user-agent versions. Deploy matching API/frontend. No new migration, dependency or mandatory ESI scope; automatic implants use the existing optional implant scope. The fitting module remains in development, with future work to come.

## [2.4.6] - 2026-11-29

- Jump plotter: integrated manual Jump Fatigue calculator with hull reductions, starting timers, UTC schedules, extra waits, per-leg timeline and timer preservation across replots. [Guide](docs/jump-fatigue.md).
- Use current five-hour blue and thirty-minute red caps, plotted hull reductions, earliest or clear-blue strategies and mobile timeline scrolling. Invalid timer inputs suppress estimates. No live timer import or complete travel ETA.
- Fresh Android **2.4.6 APK / versionCode 38**, with matching application, API, export and user-agent versions. No new migration, scope or dependency. The fitting module remains in development, with future work to come.


## [2.4.5] - 2026-11-29

- Fix missing corporations after an authenticated pilot links or changes corporation. Enroll the linked pilot's actual corporation for management before its first corporate asset sync; repeated refreshes repair missing entries without duplicate owners or resetting hidden choices. Public metadata-only corporations remain unenrolled. No reauthorization, new migration or ESI scope.
- Publish the latest Mining Ledger day/hour drill-down source update alongside this hotfix.
- Set app/API/export/user-agent/package version **2.4.5** and Android **versionName 2.4.5 / versionCode 37**. Update matching backend, worker and frontend services. The fitting module remains in development, with more work to come.

## [2.4.4] - 2026-11-25

- Make Mining Ledger daily bars clickable: drill into 24 UTC hours and filter totals, ore/pilot/system analytics, ledger pages and reports to that day. Return to the previous applied range with one button. Hourly bars group imported record timestamps; ESI daily totals and unusable timestamps remain explicitly untimed. No migration or new ESI scope; deploy matching frontend/backend. [Guide](docs/mining-report.md#day-drill-down-v244-follow-up).

- Make a small improvement to the fitting module with SDE-derived launch tubes, squadron/class limits, loaded/deployed controls and stock-preserving hangar transfers. Add fighter DPS with matching skills, hull bonuses, stacked damage amplifiers/support units, optional salvo burst and target-class reductions; keep reserves out of damage totals and preserve fighter quantities in EFT/ESI exports. Requires matching backend/frontend/Rust rebuilds; no migration or new scope. The fitting module remains in development, with future work to come. [Guide](docs/fitting-fighters.md).

- Add a private PLEX wallet screenshot importer for purchases and sales: browser-local OCR, crop and text fallback, editable UTC/quantity/unit-price/fee review, explicit directions and confirmation, possible duplicate checks, and atomic chronological FIFO batch saving. Requires matching frontend/backend; no new migration, dependency or ESI scope. [Guide](docs/plex-tracker.md#wallet-screenshot-import-v243-update).

- Publish the My Fleet replay/export and Journey hull/fleet insights additions introduced in the deployed 2.4.3 application, including private-by-default aggregate sharing with hull/class exclusions.
- Set application/package/API/export/user-agent version **2.4.4** and Android **versionName 2.4.4 / versionCode 36**. Rebuild matching backend, worker and frontend; upgrades from 2.4.2 apply existing migration **0112_journey_analytics_views**. No additional migration or ESI scope.

## [2.4.3] - 2026-11-23

- Add **Hull and fleet insights** to Journey, Analytics and My Fleet: explicit owned-pilot cohorts, hull/system/pilot drill-downs, complete imported-combat hull rankings, clipped confirmed spans and full-group CSV/JSON exports. All stored rows contribute independently of replay and ranking caps.
- Add private-by-default saved Journey aggregate views with a filtered public preview, deliberate publication, expiration, link rotation and revocation. Enforce exact hull/class/capital exclusions before server-side aggregation; exclude unknown public hulls. Pilot/system names are opt-in. Recheck owner/cohort/combat permissions for public access and downloads; raw journeys, positions, exact visit times and killmail links stay private.
- These insights require matching backend/frontend and new migration **0112_journey_analytics_views**; no new ESI scope or collection. [Guide and privacy boundaries](docs/journey-insights.md).

- Add **Navigation → My Journey → My Fleet**: show all enabled Journey pilots on one private map, with colored markers, recorded hulls, last-confirmed times and separate pilot paths. Merge replay observations by UTC timestamp and follow whichever pilot moves next. Keep missing coordinates, sampling gaps, capped history and unavailable pilots explicit.
- Extend existing loaded, selected-date and entire-history GIF/MP4 exports to the tracked fleet. Merge bounded authenticated pilot streams in timestamp order, retain other pilots' known positions, and continue long journeys/engagements across 500-visit, ten-minute and 128-MiB clips without duplicate visit events. Per-pilot snapshots remain independent rather than an atomic fleet snapshot.
- Add a desktop-browser **Combine Journey MP4 clips** tool: natural part ordering, review/reorder/remove, compatible H.264/AAC validation and direct-to-disk packet remuxing. Preserve dimensions and compressed video; abort an unfinished output file on cancellation. No full combined Blob or frame re-encoding. Optional original synthesized **space ambience** with volume control is available for MP4; GIF stays silent.
- The My Fleet map/movie additions above are frontend-only; no migration, new dependency, ESI scope or automatic tracking enrollment. [My Fleet and movies guide](docs/my-fleet.md). The accompanying insights backend requires migration 0112 as noted above.

- Set app/API/package/export/user-agent version **2.4.3** and Android **versionName 2.4.3 / versionCode 35**. This metadata bump adds no further migration; publishing a GitHub release/tag or rebuilding the APK is a separate step.

## [2.4.2] - 2026-11-21

- Add **CCP SDE API (JSONL)** as an explicit full-import source in **Settings → SDE Maintenance**. Pin one release, validate named record keys and importer-required shapes before writes, follow only approved CCP release/content-blob redirects, and fetch only the tables EQM consumes with bounded streaming and concurrency. Existing YAML ZIP/directory and agents-only imports stay available; YAML remains the default. [Operator guide](docs/sde-maintenance.md#ccp-http-sde-source-v242).
- Reuse the existing worker queue, admin/host permission boundary, operation lock, upserts and totals. Show source, pinned release/build, validated-table progress, failure stage and the last successful HTTP release independently of build number. Failed or partial imports never advance that receipt; retry with a full import. Preserve cached star positions and missing optional-table behavior.
- Keep the Settings SDE controls within narrow screens and scroll the totals table inside its panel.
- Set app/API/package/export/user-agent version **2.4.2** and Android **versionName 2.4.2 / versionCode 34**. Fresh matching APK and checksum accompany the GitHub release. Matching API/worker/frontend required; no new migration or ESI scope. Live ESI behavior and compatibility date unchanged.

- Add **Mining Ledger → Ore Split Calculator** for pasted ore quantities, a linked percentage field and slider, and 5/10/15/20/25/50% presets. Show exact whole-unit cuts and conserving remainders; combine repeated names before rounding while keeping compressed/uncompressed names separate. Flag malformed rows and copy cut/remainder lists with a selectable clipboard fallback. Browser-only; no new API, migration or ESI scope. [Guide](docs/ore-split-calculator.md).

## [2.4.1] - 2026-11-20

- Add **Mining Report CSV/JSON exports** for the applied inclusive date period and character/system/operation filters. Include full-period totals and every day, ore, pilot and system breakdown across ledger pages, with units, selection metadata, measured-efficiency limits and stored-value provenance. Prevent stale exports while filters change, requests load/fail or older responses finish late. Frontend-only; no migration or new ESI scope. [Guide](docs/mining-report.md).

- Read static universe metadata locally for PI Scout and colony naming, fittings, manual imports, Intel fallback, Gatecheck station labels, and distance refresh. Preserve live ESI resolvers/activity/structures and the `2026-07-22` compatibility date.
- Add migration `0111_local_universe` and import planet type/radius plus stars through the existing SDE ZIP workflow. **Run a full SDE reimport after upgrading**; a download alone is insufficient. Missing metadata stays explicit. New stars have unknown coordinates because CCP supplies no position; existing cached star coordinates survive reimport. [Operator guide](docs/local-universe.md).
- Hold the queue worker until the API has applied this build's Alembic migration head; on failure it exits without processing jobs.
- Prepare application/package/API/export/user-agent version **2.4.1**, Android **versionName 2.4.1 / versionCode 33**. No APK or release is published by this source-only version bump.

## [2.4.0] - Unreleased

- Add **pilot dossier association filters** for named-attacker fight size, minimum shared UTC days and day-based ranking, plus a combat-only Markdown dossier download. Keep full-window combat totals and activity separate from filtered relationships. Display public-evidence limitations in dossiers, report/share windows and downloads. Matching backend/frontend required; no migration or new ESI scope. [Guide](docs/intel-reports.md#association-filters-and-combat-dossier-downloads).

- Move **Route Checker** and **Jump Capable Ship Plotter** above **My Journey** and **New Eden Atlas** in the default layout. All four panels can be collapsed. Sending a route from the Atlas reopens Route Checker.

- Add **Dark Mode**, a seventh interface using Command Desk’s layout with near-black surfaces, soft gray text and muted blue links. Correct blueprint/skill/character/implant/event popover and in-game-link dialog palette mismatches, shared inbox surfaces and inline table-label backgrounds. Keep blueprint interaction help in the themed card instead of a duplicate native title tooltip. Validate sampled overlay colors/contrast across all eleven built-in palettes. Matching frontend/API required; no new migration or ESI scope. [Guide](docs/dark-mode-and-palette.md).

- Add four opt-in **space interfaces**: Orbital Ring (top dock/capsules), Imperial Archive (ivory arched index), Void Cartography (right atlas/diamonds), and Frontier Terminal (industrial hamburger drawer with vertical dropdowns and Profile/Administration sections). Include distinct page pictograms, default palettes and responsive panel styling; retain account-specific colors, banners, shortcuts, panel ordering and permissions. Apply layout/palette together or change only the layout. Matching frontend/API required; no new migration or ESI scope. [Guide](docs/space-interfaces.md).

- Add **T2/T3 tech filters** and **Ships / Modules / subsystems** product filters to the owned blueprint browser. Combine with existing owner/kind/family/subtype/search filters and CSV/JSON exports; classify the manufactured product from SDE Dogma, including active-research blueprints. Unknown metadata remains visible under All. Matching backend/frontend builds required; no migration or new ESI scope. [Guide](docs/blueprint-tech-filters.md).

- Add a dedicated **PI facilities report** with CSV/JSON downloads, installed-building counts and character/group/system/planet-type filtering. Include empty buildings and unconfigured processors, configured recipes/capacity, extractor programs, complete reported routes, and separate observed/projected stock with source freshness. CSV has one row per facility; existing general and supply exports remain available. Frontend-only; no migration or new ESI scope. [Guide](docs/pi-facilities-export.md).

- Expand **Intel Reports zKill pulls** from one page/25 killmails to **up to 10 pages**, with up to 2,000 distinct references. Deduplicate page overlaps, stop at feed exhaustion, retain earlier evidence on later-page failure and disclose persistent page/reference/import/failure coverage. Partial pulls use a shorter retry cooldown and reuse saved canonical evidence; full pulls retain the one-hour cache. Applies to system, character, corporation and alliance reports; existing source pacing, concurrency, permissions and time budgets remain bounded. No migration or new scope. [Guide](docs/intel-report-builder.md#pull-recent-zkill-evidence).

- Add opt-in **Structure calendar timers and reminders** for ESI fuel/reinforcement deadlines and manual POS fuel/stront estimates. Calendar managers (Officer+) select recipient roles and up to eight custom lead times; a background worker delivers EQM inbox notices and a dismissible flashing banner with reduced-motion support. Reschedule on readings/state changes, cancel on disable/removal, pause unavailable sources, and deduplicate deliveries across retries/restarts. Shared timer details exclude private POS notes/quantities; role and source checks remain dynamic. Requires migration `0110_structure_timers` and matching backend/frontend builds. [Guide](docs/structures.md#calendar-timers-and-role-reminders).

- Correct **Journey analytics combat hull rankings** on Analytics and Journey: positions, values and bars use imported **kills/losses** independently of the travel visit/span selector. Sort recorded hulls by kills in SQL before top-N selection; use deterministic name/ID ties. Rename the kills card **Recorded hulls with most kills** and keep visits/span as context. Preserve existing recorded-hull eligibility, loss counts, scope/privacy and travel rankings. No migration or new collection. [Guide](docs/journey-map.md#journey-analytics).

- Add **Intel Reports** for systems, characters, corporations and alliances with UTC windows, common combat hulls, active systems/hours, frequent combat appearances, recent killmails and bounded explicit zKill pulls. System reports separate privacy-filtered internal sightings from combat and chart retained ESI jumps/ship/pod/NPC totals without filling unknown history as zeros. Save immutable private or expiring/revocable public snapshots; exclude notes, priority flags, all scan/manual observations and private ESI. Keep existing dossiers/notes/deep links. Requires migration `0109_intel_activity` and matching backend/frontend rollout; no new ESI scope. [Guide](docs/intel-report-builder.md).

- Bump application/package/API/export and upstream user-agent versions to **2.4.0**; set Android source to **versionName 2.4.0 / versionCode 32**. A version bump does not build an APK, execute migrations, deploy or publish a release. [Release draft](docs/releases/v2.4.md).

- Organize **Intel Report subjects** as collapsed Alliance → Corporation → Pilots branches, with full-set name search, paged pilots and clickable organization summaries. New Local Scans seed missing public-identity pilot dossiers without enrollment or collection. Add clearable **Priority Target** checkboxes for every entity type; priority siblings sort alphabetically before regular siblings. Confirmed report deletion clears dossier data/monitoring and priority while preserving author-scoped notes, other dossiers, shared killmails and independent scan records. Requires migration `0108_intel_subject_browser` and matching backend/frontend rollout. [Guide](docs/intel-reports.md#saved-subjects-local-scan-stubs-and-priority-targets).

- Add **Journey analytics** to the main Analytics page with independent linked-pilot/UTC date controls and existing account/Navigation privacy. Put analytics groups throughout Analytics, Journey, Bounties, Killboard, SRP, Events and HyperNet into shared expandable panes, collapsed by default. Preserve filters after hiding, keep privacy/export controls available, open linked category anchors and stop Journey polling when collapsed. Frontend-only; no migration or new ESI scope. [Guide](docs/analytics-panes.md).

- Add **Journey analytics** for systems most visited, ship types most flown, most-flown hulls with imported kills, systems with most kills, ship types most lost, and pilots with most observed jumps. Compare one/all account-owned pilots across selected dates or all stored history; rank hull use by visits or confirmed span and drill into pilot journeys. Full-scope SQL aggregates are independent of replay limits, and top-N display limits stay explicit. Keep sampled travel, attacker hulls and victim hulls distinct; gate imported combat on existing report permissions. No migration, new ESI scope or collection. [Guide](docs/journey-map.md#journey-analytics).

- Add private, saved **manual POS tracking** to Structures, usable without a linked EVE character or Director role. Standard/custom tower rates, timestamped fuel/strontium readings, search, attention filtering and editable notes support planning. **Reinforced mode** switches the active countdown to strontium; an exact UTC reinforcement end can override the estimate. Account ownership, retry-safe creation and concurrent edit/delete checks protect records. Requires migration `0107_manual_pos` and matching backend/frontend rollout. Estimates do not monitor attacks; optional deadline reminders are described above. No new ESI scope. [Guide](docs/structures.md#manual-pos-tracking).

- Add scan-wide **Public Note / Private Note** annotations to resolved Local Scan characters, persistent on their Intel dossiers and visible on later authenticated scans. Search literal note text for all matching characters with paged dossier/zKill links and reusable search links. Public notes stay inside signed-in EQM intel; private notes are author-only, including against other staff, and neither appears on public scan links/PDFs. Retry-safe transactional bulk writes support 9,999 pilots; privacy-aware edit/delete checks protect concurrent updates. Requires migration `0106_scan_character_notes` and matching backend/frontend rollout; no new ESI scope. [Guide](docs/local-scan-character-notes.md).

- Add **Inventory & Industry → Structures** for owned Upwell structures and POS towers: ESI state/services, fuel expiry, state/reinforcement/unanchoring timers, and expandable POS fuel/access/defense settings. Include search, type/attention filters, separate missing-scope/role/error states and visible-source freshness. Use only the viewer's own character token; dedicated SSO consent preserves allowed scopes and validates the selected character. POS unanchoring start is not treated as completion, and elapsed timers await ESI confirmation. No migration or version bump; matching backend/frontend rollout and corporation-role/scoped consent required. [Guide and limits](docs/structures.md).

## [2.3.0] - Unreleased

- Check checkout ownership/access before app updates can partially modify source. Report actionable permission failures, refuse POSIX root execution, and provide an explicit ownership repair limited to Git-tracked source and Git metadata. Windows/POSIX manual scripts and helper setup share the check. Keep long permission notices and the update heading readable on mobile. [Repair and rollout](docs/application-updates.md#checkout-permissions).

- Add **Zoom-and-Follow** and **Center** to My Journey. Follow the current replay/latest recorded position through replay, scrubbing, background refreshes and resize; recenter once without changing zoom using Center. Manual navigation releases following; unavailable current-system coordinates pause it safely. [Controls and synthetic captures](docs/journey-map.md#map-controls). Frontend-only; no migration or new ESI scope.

- Add **Settings → Application Update** above SDE Maintenance. An optional helper on the Docker host checks `origin/main`, runs the Windows or POSIX updater and reports progress through the restart. EQM refreshes the requesting tab after the new revision is ready. Windows and POSIX setup launchers install Python when needed, configure the helper to start in the background and enable the Compose integration. [Host setup](docs/application-updates.md).

- Expand **Intel → Matchups** with a full SDE ship browser ordered by subclass and hull name, weapon bonus families and base resistances. Research up to three distinct zKillboard loss fits per hull with recorded equipment, estimated fitting stats and conditional counter hulls and modules. [Guide](docs/matchups.md#ship-catalog-and-example-fits).

- Raise My Journey clips to **500 visits** and add **Segment selected dates** / **Entire recorded journey** exports. Continue automatically at the next visit or engagement page when a clip reaches ten minutes; split oversized files without dropping timeline events. Save numbered 1080p GIF/MP4 parts to a chosen folder, or download one at a time, with a JSON index and preserved partial results. Owner-only signed paging includes history beyond the map’s 2,000-visit cap and pages through hull/combat records. Existing ten-minute/128 MiB per-file limits, privacy, and desktop download requirements remain. [Guide](docs/journey-map.md#segmented-and-entire-journey-exports).

- Fix the ESI token-rotation lock pattern that could freeze the API during Sync All or background activity: save refreshed credentials in a separate short transaction off the request event loop, preserve in-progress sync work and reject stale/revoked authorizations. Replace nginx HTML error dumps with readable notices and retry temporary failures when checking an existing sync job, with bounded backoff and no automatic sync-start retries. [Reliability guide](docs/sync-reliability.md). No migration or new ESI scope.

- Add **My Journey** 1080p GIF and H.264 MP4 exports: full-journey opening/closing views, close-up camera travel, one second per recorded visit, observed hulls and UTC timestamps, EQM branding/export date, and extra three-second engagement pages listing imported kills/losses. Private client-side encoding includes progress, cancel, preview and download; a bounded owner-only combat endpoint reports truncation explicitly. Desktop browser saving; Android WebView downloads remain unsupported. No migration or new ESI scope. [Export guide](docs/journey-map.md#gif-and-mp4-exports).

- Improve **My Journey** map controls to match the Atlas: cursor-centered wheel zoom, mouse/touch drag panning, two-finger pinch zoom, a zoom readout, Fit journey, Focus selected and keyboard controls. Clear released/cancelled drags, preserve selection and replay, and keep markers/labels at a readable screen size. Frontend-only; no migration or new ESI scope. [Guide and synthetic captures](docs/journey-map.md#map-controls).

- Remove C-N4OD from the built-in market hub list.

- Bump the application to **2.3.0** and the Android wrapper to **versionName 2.3.0 / versionCode 31**. Upgrade the backend and frontend together for the new Journey and Matchups features. [Release draft](docs/releases/v2.3.md).

## [2.1.0] - Unreleased

Release title: **EQM - v2.1 - "Different Skin, Same Great Taste!" Release**

### Release preparation

Prepared from the published **V2.0** baseline through the current source. The user will create **v2.1** separately; this source version bump does not publish a tag, release, APK, or deployment. [Copy-ready release blurb](docs/releases/v2.1.md).

- Add the optional **Command Desk** interface and Overview with persistent **EQM-Classic** fallback.
- Expand **Local Scan** and D-Scan linked local lists to **9,999 unique pilots**, save organization colors and optional contact-based standings sources, and retain system-tagged scan sightings in Intel history.
- Add account-private, opt-in **My Journey** location history and map replay, with optional hull observations and timeline icons.
- Add the **Matchups** PvP Knowledgebase foundation with base-hull resistance references, sourced scenarios, counter tools and D-Scan handoff.
- Add public corporation/alliance **Organization strength** monitoring, membership trends, observed corporation movements and expandable alliance corporation profiles.
- Add **Receipts** for actual market purchases, exclusions, credits, hauling/fuel and routes, with private saves, expiring shares and branded PDF/CSV; reconcile consistent rounded clipboard unit prices without changing paid totals.
- Add **Find all battle kills** across selected UTC/system boundaries, including kills beyond the selected pilot's participation, with progress, resume/cancel, ESI verification and explicit partial coverage.
- Exclude Pochven from jump-planner endpoints, routes, required cynos and alternates; add Windows/Linux restart helpers with readiness checks.
- Bump current frontend, package/lockfile, API, report/export defaults, service user agents and version documentation to **2.1.0**; advance Android versionCode to **29** and versionName to **2.1.0**. Rust core crate version and historical migrations/fixtures/captures retain their independent versions.
- Upgrading from v2.0 includes migrations **0101–0105** and requires matching backend, worker and frontend. The version bump itself adds no new migration or consent scope.

## [2.0.1] - Unreleased development snapshot (included in 2.1.0)

- Expand Battle Reports with **Find all battle kills**: collect public zKillboard kills across editable UTC/system boundaries, verify through ESI, show background progress and resume/cancel, and preserve all-window scope through team edits, saving and sharing. Include kills the selected pilot never appeared on; explicitly label partial/source-limited coverage. No new migration or OAuth scope. [Guide](docs/battle-discovery.md).

- Raise Local Scan and D-Scan linked-local capacity to **9,999 unique pilots**. Expand local-list paste fields to 1,200,000 characters while retaining 250-pilot ESI batches and the existing lookup deadline.

- Fix Receipts rejecting rounded clipboard unit prices: preserve exact paid totals, recover consistent cent-exact prices for exclusions, and show both pasted/effective prices in reports and PDF/CSV. Unexplained mismatches still fail.

- Add **Finance & Trade → Receipts**: paste actual market purchases, group items, exclude full/partial quantities, add credits, hauling/fuel costs and routes, save private or explicitly share expiring links, and export branded PDF/CSV. Exact decimal reconciliation, main-character/anonymous attribution, owner-only source drafts and revocable shares. Uses existing Market/Navigation permissions and saved-report storage; no new migration or ESI scope.

- Extend alliance Intel collection with a public corporation census and expandable **Alliance member corporations**: logos, CEOs, counts, synopsis, full public profile, latest cached zKill statistics and full-dossier navigation. Add server-side search/sort/paging; reuse manual/daily monitoring counts, retain incomplete-data boundaries and release DB transactions during public HTTP waits. No extra migration beyond 0105 or new ESI scopes.

- Add corporation/alliance **Organization strength** to Intel Reports: opt-in daily public member-count monitoring, manual refresh, timestamped 7/30/90-day net changes, history charts and observed alliance corporation movements. Incomplete counts preserve the last complete total; real historical corporation observations supply available baselines. No private roster collection or new ESI scopes. Requires migration 0105 and matching API/frontend.

- Add Windows/Linux **restart-eqm** helpers for existing backend/frontend containers, with optional worker restart, preflight checks and database-backed API/frontend readiness verification. PostgreSQL and Redis stay running; no pull or image rebuild. A failed readiness check returns a nonzero exit code instead of reporting success.

- Add opt-in **Command Desk** shell and Overview with a persistent **EQM-Classic** fallback. Existing accounts remain Classic; colors, branding, custom navigation and panel arrangements are retained. Keep existing inventory/actions, add mobile navigation and collapsible Overview filters. No new migration. [Controls and rollout](docs/command-desk.md).

- Add optional per-character **Record ship types** to My Journey: minimal read-only ship consent, private timestamped hull changes and icons in the timeline/current replay badge. Same-system hull swaps do not inflate visit totals; old history stays Unknown hull. Migration 0104 keeps existing trackers location-only and adds no backfill. [Controls and privacy](docs/journey-map.md#optional-ship-types-and-hull-icons).

- Add **Intel → Matchups**, the first PvP Knowledgebase module: imported base-hull resistance maps, seven hulls/nine sourced scenario references, pilot/FC context, conditional counter tools, read-only D-Scan handoff/paste analysis and a weapon-family reference framework. No new private ESI scopes or migration. Mounted-weapon screenshot atlas and quantitative fitted examples remain future work. [Guide](docs/matchups.md).

- Add **Navigation → My Journey**: opt-in, account-private selected-character location sampling, observed visit/system totals, interactive map, current-own-character asset/imported combat context and animated timeline replay. Includes pause/erase, gap handling, minimal read-only SSO and lease-based background sampling. Requires migration 0103 after 0102. [Guide and captures](docs/journey-map.md).

- Feed system-tagged Local Scans into character Intel timelines as Unknown Ship Type sightings at the original UTC scan time. Keep history after scan expiry/deletion, preserve private/anonymous boundaries and unchanged combat totals. Migration 0102 backfills surviving saved scans. [Details and screenshots](docs/intel-reports.md#local-scans-feed-the-sighting-timeline).

- Add an optional saved own-character contact source for automatic scan standings colors, explicit minimal read-only SSO consent, refresh status and safe cache failure/revocation handling. Manual rules take priority; utility roles retain identity-only default enrollment and no private asset/skill collection. Included in migration 0101.

- Add account-persistent EVE-style organization colors chosen directly from Local Scan results, with corporation-over-alliance precedence, shared linked-local D-Scan rules and color-aware snapshot/PDF exports. Legacy highlights remain red. Requires migration 0101 after 0100; see [controls and rollout](docs/scan-colors.md).

- Exclude all Pochven systems from jump-planner searches, endpoints, required cynos, automatic/alternate stops and map context. Reject manually entered systems server-side, including same-system requests; ordinary system searches remain available. No migration required.
- Bump application/API, package/export metadata, outbound service agents and Android wrapper to 2.0.1 (Android versionCode 28).

## [2.0.0] - Unreleased

- Add optional Overview creator support and own-character in-game Show Info drafts throughout typed item displays. Owned blueprint links use authorized instance IDs with synced ME/TE/copy runs; explicit minimal UI consent preserves utility privacy and existing grants. No automatic mail sending or ISK transfer. [Details](docs/in-game-links.md).

- Search saved Battle Reports by selected-pilot/opposing side, pilot/corporation/alliance, class and dependent hull/object, combatant range and system, with AND/OR detail matching. Filter before pagination, preserve privacy, show battle dates/locations/side totals/hulls, and use the same filters for deletion reviews.

- Allow system-only Intel sightings as Unknown Ship Type, with a generated bordered question-mark icon and unchanged 0/0 combat counts. Add corporation/alliance header logos, names, tags and zKill links via cached public metadata. Requires migration 0100 after 0099.

- Add identity-only EVE SSO login and one-time invitation acceptance with combined invited roles, browser-bound PKCE and verified character ownership. Existing linked characters can sign in after ownership proof; requires migration 0098 and matching API/frontend.
- Add Intel Report ship/system sightings beside name entry, with default server report time or optional historical UTC time, separate posting time/analyst, a Timeline tab and 0/0 sighting-only ship/system rows. Combat metrics remain unchanged; requires migration 0099.
- Add author editing/deletion of Intel Report notes, Admin/Host moderation, stale-change protection and audit metadata; honor Intel Analyst custom/combined roles at the dossier access gate.
- Expand Market appraisal items into lazy regional completed-trade summaries (latest five trading dates, volume, average/low/high), selectable hub, current hub orders and cache/error states. Expanded results scroll with the page.
- Add assignable Fleet Commander below Director, ship-only report access, and server-enforced capital visibility in Analytics for Fleet Commander and higher, including history/type lists/exports. Combined and custom-base roles are supported.
- Exclude capsules retroactively from Ship Reports, add saved per-class exclusion checkboxes and a Subcaps preset, and record synchronized ship totals/distinct types/per-type history with owner privacy and retention checks.
- Add creator-only Ship Reports with total hull count, counts per hull type/class, character/corporation/location detail, sortable columns, CSV/PDF, retention and scoped history/deletion. Count packaged quantities; exclude drones, modules and blueprints.
- Move expensive report builds, storage indexing and export rendering off the API event loop, limit heavy operations per process, and return retryable overload responses. Center the login recovery link with padding.

- Add administrator SDE download/validation and optional import controls in Settings. Persist worker progress across reloads, prevent overlapping operations, preserve versioned archives and show download receipts. Existing imports now use Redis/RQ; requires migration 0097 and a writable worker SDE mount. Host update-helper design documented separately.

- Add single-use password recovery links, optional SMTP delivery, administrator forced-reset controls and session revocation after password changes. Requires migration 0096 and matching frontend/API; SMTP is optional for admin-generated links.
- Add complete filtered CSV and Janice downloads to Assets, independent of pagination and Load all records. Preserve owner visibility, support computed location/flag filters, aggregate Janice quantities and neutralize CSV formula text.

- Add per-section navigation shortcut dropdowns for Quicklaunch menus. Keep links in their original sections, arrange shortcut copies independently, and remove individual copies. Preferences persist per account and respect existing permissions; deploy matching frontend/API with the existing appearance migration.

- Add account-saved themes/custom colors, personal banners, drag-and-drop panel order and editable navigation groups/module placement, with keyboard move controls and independent resets. Admins can upload a site banner and login background. Apply migration 0095 with the matching frontend/API; presentation settings do not expand data access.
- Add sortable Industry/Inventory Report headers with numeric/date/natural ordering across all rows before pagination. Existing reports gain the controls automatically; exports retain their standard ordering.

- Industry Reports and CSV/PDF now lead with active jobs, then blueprints/reactions, stock totals, ownership detail and PI. Resolved Upwell/facility names are shown publicly while creator/owner fields remain anonymous; job labels prefer synchronized location names and blueprints use their verified storage root.

- Fix Industry Reports excluding blueprints and material stock in corporation offices. Recognize validated station/Upwell office hangars and station deliveries while preserving ship-cargo and cross-owner exclusions. Existing dynamic links update after backend deployment; snapshots require regeneration.

- Separate creator-only Inventory Reports for personal ships, modules, fittings and container stock, with totals/itemization and CSV/PDF. Industry Reports now default to industrial materials plus BPOs/BPCs/reaction formulas, jobs and PI; public identities are always anonymous, and finished goods require explicit NPC-station/Upwell storage selection. Legacy unapproved Industry stock is hidden pending regeneration.

### Added
- Battle Report management with corporation attribution, scoped pagination and individual/date/all deletion review; private snapshots remain creator-only. Detailed PDFs add team metrics, ship composition and complete pilot/timeline tables. Apply migration 0094 with the matching backend/frontend.
- Main-character identity in Profile, post-SSO and ESI character checkboxes; named report attribution follows the current linked main, including existing reports, with Anonymous as the safe fallback.
- Anonymous/private Local Scan, D-Scan and Battle reports with authenticated-only private reads/exports, expiry and Battle PDF exports.
- Industry Report with mineral/PI and overall stock totals, owner/location detail, blueprints, active industry jobs and PI; CSV/PDF, private default, optional expiring public snapshots or permission-rechecked dynamic links, and scoped deletion.
- Expanded Local Scan corporation rows show small pilot portraits linking to their zKillboard pages in a new tab, including linked local lists in D-Scan.
- D-Scan in Intel: SDE-resolved ship/class/deployable summaries and icons, observed/manual recon totals, base hull mass, linked local pilots and saved organization highlights, optional system/destinations, public retention, scoped deletion and branded PDFs. Updates save new immutable public snapshots.
- Asset Ledger **Load all records** offers a full accessible snapshot with row, unit and item-type totals, local filtering and paged rendering.
- Configurable growing/shrinking database pools and scoped periodic recovery for stale API queries/abandoned transactions. See [configuration and rollout](docs/database-connections.md).
- Local Scan in Intel: public ESI alliance/corporation breakdowns with logos, pilot drilldowns, filters, persistent red-highlight lists, optional solar system and selected-character destinations, public links, configurable retention, scoped bulk deletion, and branded PDF export.
- Intel Analyst and multiple roles per account, including role-union permissions and multi-role account creation/invitations. Navigation and Market are available by default to all roles.

### Changed
- D-Scan ship/type classes sort by hull threat priority, including existing reports/PDFs. Large ship tables begin on page one and repeat their headings when split.
- Migration 0093_report_privacy redacts legacy account attribution, stores main/privacy/expiry settings, and preserves existing public visibility. Apply with the matching backend/frontend update; see [report privacy and rollout](docs/report-privacy.md).
- Local Scan and D-Scan lead with the selected system and total pilots/ships; PDF exports repeat the same summary on every page. Pilot totals include unresolved pasted names, and ship totals distinguish observed/manual counts.
- Scan reports expand with their content and use page scrolling, including D-Scan type lists and opened object tables, on desktop and mobile.
- Asset search filters/pages in SQL with permission-scoped totals before loading record details.
- ESI consent, refresh scope, and collection follow the token owner's combined permissions. Utility-only accounts are excluded from private collection and Quartermaster oversight despite legacy broad tokens.
- SDE Settings shows every stored/import counter and nested celestial, Dogma, blueprint, and PI totals; disabled section settings serialize correctly in their existing text column.
- Apply database migrations 0090_local_scan_reports and 0091_multiple_account_roles with the backend/frontend update. Apply 0092_dscan_reports for D-Scan; existing local reports are preserved. Apply 0094_battle_report_corporation for scoped Battle management; historic reports remain unattributed.

- Major release preparation includes the unreleased development work listed below. Proposed features remain in the [to-do list](docs/proposed_changes.md) until implemented.
- Prepared the user-designated **EQM 2.0** release with application/API, frontend package and lockfile, Android wrapper, export metadata, README badge, and outbound service user agents set to `2.0.0`. Android versionCode is now 27.
- Added user-selectable color palettes and per-user custom logos to the planned themes and personal branding work.

### Fixed
- Fixed saved organization highlights updating only the preference chips: signed-in Local Scan and linked D-Scan pilot lists now recolor names and totals immediately. A notice distinguishes current markings from an older public/PDF snapshot.

## [1.0.8] - Unreleased development snapshot

Release preparation includes the unreleased 1.0.7 development work listed below.

### Changed

- Added **Intel** as the second named sidebar group, after Character Functions and before Finance & Trade. Moved Intel Reports and the Local Threat Analyzer shortcut into it; the analyzer shortcut has a reloadable `#local-threat` link. Planned local and d-scan parsers will join this group when implemented.
- Bumped application/API, frontend package and lockfile, Android wrapper, export metadata, README badge, and outbound service user agents to `1.0.8`. Android versionCode is now 26. This prepares version metadata without publishing a tag, release, or APK.

## [1.0.7] - Unreleased development snapshot

### Added

- Added the view-only **Quartermaster** role and workspace for organization-wide authenticated blueprint locations/counts, active industry jobs, and planetary infrastructure. Corporate feeds require verified ESI read access; general private data and edits remain unavailable, with a scoped **Sync All** for relevant ESI data. See [Quartermaster role](docs/quartermaster-role.md).

- **Intel Reports** adds staff-only dossiers for pasted outside characters, corporations, and alliances. zKill discovery and shared canonical killmails support date-filtered combat, ship, geography, UTC activity, recurring co-attacker, badge, and smartbomb evidence. Durable collections retain cursors, retries, explicit coverage limits, and change-only public observations. Private skills, queue, fitting metadata, and applicant verification are checked per viewer and kept outside shared reports. Apply `0089_intel_reports` and rebuild backend/frontend together. Portable domain/source contracts and an injected React API client prepare for a future Alliance Auth adapter. See [Intel Reports](docs/intel-reports.md).

- **Fleet Assignments** adds composition presets, character/doctrine fitting snapshots, pasted fleet roster resolution, multi-select mouse/touch drag-and-drop, keyboard/button assignment controls, and authenticated personal assignment links. Published member views are filtered by current verified character ownership, with no staff override. Revision checks protect concurrent edits and audit history retains assignment changes. Apply migration `0088_fleet_assignments` and rebuild backend/frontend together. Includes a framework-independent boundary for a future Alliance Auth adapter; engagement outcomes and analytics follow in a later increment. See [Fleet Assignments](docs/fleet-assignments.md).

- Completed HyperNet offers where the seller won the item back now provide **Mark won-back item as sold**. Enter the actual sale and fees to calculate one combined lifecycle result from HyperNet payout and sale proceeds, deducting seeded nodes, acquisition, and HyperCores once. Cards, summaries, completed-offer averages, and private analytics use the result in place of the old retained valuation or manual result. Sales can be corrected or removed; externally won items cannot be sold through this action. Existing expired-offer sales remain supported. Rebuild backend/frontend together; no new migration. See [market dispositions](docs/hypernet-market-disposition.md).

- HyperNet Tracker now has reversible account and character pause switches. Pausing blocks new bids and offers, including drafts, while keeping history, corrections, outcome updates, and opted-in analytics available. An account pause covers newly linked characters and preserves individual switches when resumed. Preferences are private to the signed-in user and enforced by the server. Apply migration `0087_hypernet_pause` and rebuild backend/frontend together. See [HyperNet pause controls](docs/hypernet-pause.md).

- HyperNet grid references can now combine multiple screenshots uploaded together or pasted consecutively. Crop and reorder captures, detect overlapping rows, adjust uncertain joins manually, and review a combined preview with seam guides before saving a lossless PNG. Original code pixels stay at their native resolution; source captures remain in the browser. Saved grids support up to 64 megapixels for tall 512-node layouts while retaining the 10 MB upload limit and existing private access and cleanup. Rebuild backend and frontend together; no new migration. See [grid screenshot instructions](docs/hypernet-node-positions.md#temporary-grid-screenshot).

### Fixed

- Correcting HyperNet progress below the total node count now returns an unresolved **Awaiting reconciliation** offer to **Active**. This fixes mistaken full-grid entries such as 8/8 seeded nodes corrected to 4/8. Historical observations remain recorded; reconciled offers cannot be reopened by progress updates. No migration or frontend change required; rebuild the backend.

### Changed

- Moved private HyperNet analytics and its privacy controls to the bottom of HyperNet Tracker, keeping offer and bid management above them.
- Bumped application/API, frontend package and lockfile, Android wrapper, export metadata, README badge, and service user agents to `1.0.7`. Android versionCode is now 25.

## [1.0.6] - 2026-10-05

### Added

- Private HyperNet analytics are disabled by default, with independent character switches and account controls for enabling/disabling all current characters. Only the signed-in user can see their enabled characters' buying wins/losses, selling items retained/lost, ISK amounts, recorded returns, monthly trends, and ship/item breakdowns. Analytics are absent when disabled or when the selection has no records. Available in HyperNet Tracker and Analytics Platform; corporation/admin scopes never broaden access. Requires migration `0086_hypernet_private_analytics` and backend/frontend rebuilds. See [private HyperNet analytics](docs/hypernet-private-analytics.md).

- Analytics Platform and private HyperNet analytics now offer **All-Time**, reading all retained database history without the rolling-window limit. Platform summaries, financial and planetary widgets, and metric exports support the same range; existing privacy scopes remain enforced.

- HyperNet running tallies separately show buying wins/losses and selling items retained/lost, for each selected character or All My Characters. Combined view shows both. Seller counts use completed draws and item quantities, with unknown winners excluded; pending and refunded bids do not count as buying losses. Totals follow full history regardless of board filters and update after recording or correcting outcomes. Rebuild backend and frontend together; no migration required.

- HyperNet **Item bid history** shows every recorded bid for an exact item across one character or all your characters, with wins/losses, settled spending, losing stakes, winning results, total prize value, net result, pending exposure, refunds, win rate, and ROI. Open it from bid cards/tables or an offer's detail view. Totals cover the full history while records are paginated; board search/outcome filters do not restrict it. Rebuild backend and frontend together; no migration required.

- HyperNet now has Selling, Bidding, and Combined views beside the character selector. Each view shows its relevant metrics and records; Combined displays both activity groups and the combined lifetime result, with independent offer-status and bid-outcome filters. Search applies to both groups, while summary totals retain their character-wide scope. Rebuild the frontend; no migration required.

### Changed

- Prepared application/API, frontend package and lockfile, Android wrapper, export metadata, README badge, and service user agents for the `1.0.6` development cycle. Android versionCode is now 24.

### Fixed

- HyperNet offer cards, offer details, and purchased-node cards now use a bundled EVE SKIN icon for item names ending in SKIN, avoiding missing thumbnails. Rebuild the frontend; no migration required.

## [1.0.5] - 2026-10-03

Release title: **EQM - v1.0.5 - "Moar HyperNets and PLEX Galore!" Update**

[Illustrated release notes](docs/releases/v1.0.5.md) · [New screenshots](docs/screenshots.md#v105-hypernet-and-plex)

### Added

- HyperNet node tracking now retains a cropped screenshot of the in-game grid. Upload or paste, crop before saving, and view the lossless image at original size to match a winning code. Images are automatically removed after both completion and winning-position save, in either order. Requires migration `0085_hypernet_grid_reference` and backend/frontend rebuilds.

- Expired HyperNet offers can now record an editable **Sold on market** disposition with gross proceeds, sales tax, broker and other fees. A lifecycle result includes acquisition and HyperCore costs, updates history and lifetime totals once, and preserves the expired outcome. Requires migration `0084_hypernet_market_sale` and backend/frontend rebuilds; see [market dispositions](docs/hypernet-market-disposition.md).

- Finance & Trade now includes a private **PLEX Tracker** with global ESI bids/asks and daily history, editable purchases/sales/opening holdings/consumption, FIFO costs, realized profit, CSV export, and fee-adjusted future-sale scenarios. Unknown acquisition costs remain unknown. Requires backend/frontend rebuilds and migration `0083_plex_tracker`; see [PLEX Tracker](docs/plex-tracker.md).

- HyperNet offers now include a numbered node grid for marking seeded positions and the winning position, including corrections on completed offers. Shift-click selects ranges; layout columns are configurable. A character-filtered history heatmap compares winning and seeded positions across matching layouts, with observed versus expected seeded wins and separate handling for incomplete records. Rebuild backend and frontend together; migration `0082_hypernet_node_positions` is required. See [node position tracking](docs/hypernet-node-positions.md).

- HyperNet participant entry now accepts pasted or selected screenshots with a crop selector and browser-based OCR. Review names and cumulative node counts before merging them into the participant field; matching names replace counts without dropping off-screen participants. OCR files are served by EQM and images remain in the browser. English recognition can misread character names, so imports never save snapshots or alter totals automatically. Rebuild the frontend; no database migration or external AI account is required.

- HyperNet's **Edit offer** form now supports location search, manual location corrections, and clearing an incorrect location. Saved corrections update the offer card and detail view and are included in the edit audit trail.

- Active and draft HyperNet offers now have an **Edit offer** action for correcting total nodes, total offer price, quantity, HyperCore costs, acquisition cost, desired profit, expiry, and notes. Correcting an eight-node offer to sixteen preserves sold/seeded counts, recalculates prices and odds, and returns an incorrectly full offer to active status. Corrections are audited and cannot reduce capacity below recorded progress. Rebuild backend and frontend together; no database migration is required.

### Changed

- HyperNet **Edit offer** now lets you correct the seller character on active or draft offers using your linked pilots. Corrections update the displayed identity and character filters, are audited, and preserve costs, node maps, counts, and participant observations. Rebuild backend and frontend together; no new migration is required.

- Screenshot import now receives keyboard focus when opened, so Ctrl+V works immediately. Pasting an image into the HyperNet Participants field also opens the importer; ordinary text paste remains unchanged.

- Prepared application/API, frontend package and lockfile, Android wrapper, export metadata, README badge, and service user agents for the `1.0.5` development cycle. Android versionCode is now 23.

### Fixed

- HyperNet snapshots now catch participant/count mismatches before saving and show an actionable message beside Save. **Update totals from participant list** raises sold/participant counts when needed and fills seeded counts without reducing higher totals for a partial list. This resolves imported lists failing with a raw API validation error when the old sold count was lower. Rebuild the frontend.

- HyperNet screenshot recognition now handles participant-panel crops containing portraits and a heading. Contrast preprocessing and positional name/count pairing reduce portrait noise and recover highlighted seller rows, with an original-color fallback for tight crops. Extracted names still require review. Rebuild the frontend.

## [1.0.4] - 2026-10-02

Release title: **EQM - v1.0.4 - "Gamble the Night Away!" Update**

### Added

- Ended HyperNet offers now have an **Edit ended offer** action for correcting acquisition cost, payout, actual HyperCore cost, winner, node counts, and final profit. Existing results are prefilled; clearing the profit override recalculates it, while an explicit zero is preserved. Corrections retain the ended status, update history/summary results, and create an audit entry. Rebuild backend and frontend together; no database migration is required.

- HyperNet bids can now be marked **Expired · refunded** from a pending bid or the edit form and filtered in history. Original purchase details and the expiry timestamp remain available with a zero net result; refunded bids are excluded from exposure, spend, win/loss, expected-win, luck, and ROI statistics. Python and Rust calculations both support the new outcome; no database migration is required.

### Fixed

- Financial Analytics now offers All My Characters under My characters, combining owner-visible wallet balances, history, growth, income/spending, and a character-labelled event timeline.

- Killboard account sync now discovers only the user's linked, sync-enabled characters, including for officers and administrators. Neutral alts no longer pull in entire NPC or player corporation feeds. Personal sync status no longer picks up another user's job.
- Added Cancel sync to stop an oversized or failed discovery run before starting a fresh character-only sync. Cancellation is respected before requests and imports, including when resuming after a restart; previously cached killmails are preserved and account results remain filtered by character participation.

- Standard EVE SSO relinks now request the loyalty-read scope needed by Missions & LP. Previously the scope was only included in full authorization, so a normal relink could still leave pilots unavailable in the LP selector. Update the backend, ensure the developer app enables `esi-characters.read_loyalty.v1`, then relink affected pilots once more.
- The Missions & LP Refresh button now reloads linked pilots and their scope status, including clearing an earlier directory-loading error after a successful retry.

### Changed

- Prepared application/API, frontend package and lockfile, Android wrapper, export metadata, README badge, and service user agents for the `1.0.4` development cycle. Android versionCode is now 22.

## [1.0.3]

Release title: **EQM - v1.0.3 - "Missions and Maps" Update**

### Added

- Added New Eden Atlas in Navigation: a searchable, zoomable SDE star map with security, hourly ESI activity, station and agent layers, system details, and route-planner handoff.
- Added Missions & LP with agent filters and jump distances, mission-reference links, private linked-pilot LP balances, searchable public rewards with all redemption costs, and corporation-station routes. Deterministic distance traversal uses Rust with a Python fallback.
- Added migration `0081_mission_atlas` and an **Import agents only** action for existing SDE installations. See [atlas setup and data coverage](docs/navigation-atlas.md).
- Added desktop and mobile Atlas/Missions previews to the [screenshot gallery](docs/screenshots.md#v103-navigation-atlas), with public-SDE/synthetic-LP provenance.

### Changed

- Bumped application/API, frontend package and lockfile, Android wrapper, export metadata, README badge, and service user agents to `1.0.3`. Android versionCode is now 21.

### Setup: download, then import the SDE

Static data must be imported into the database for the star map, stations, agent finder and item names. Fetch scripts download files only; an app update or ESI sync does not import them.

1. Update/rebuild backend and frontend, and allow backend startup to apply migration `0081_mission_atlas`.
2. From the EQM checkout on the installation host, run `.\sde-fetch.bat` on Windows, or `sh ./sde-fetch.sh` on Linux/macOS. Both save the latest YAML archive to `./sde/sde.zip` by default. A current archive you already downloaded can be reused. For remote installations, the archive must be on the server in its mounted SDE folder.
3. Sign in as admin and open **Settings → SDE Import**. Set the path to `/sde/sde.zip` and click **Import SDE**. If you used the fetch script's optional `extract` argument, use `/sde` instead. These are standard Compose paths; custom mounts must match the backend-visible source.
4. Wait for successful completion, then open **Navigation → New Eden Atlas → Refresh data**. A full import includes agents; **Import agents only** is available if the rest of your SDE is already current.

[Complete fetch/import instructions](README.md#sde-import) · [Copy-ready release blurb](docs/releases/v1.0.3.md)

## [1.0.2]

### Changed

- Reuse ESI HTTP connections across character syncs, fetch independent PI planets and skills/queue data concurrently, and reuse responses only while ESI's cache headers permit it. Private responses stay credential-isolated; public universe metadata can be reused across pilots.
- Add response-driven ESI rate-limit handling with a configurable 5% token cushion, a five-error legacy reserve, and bounded retries for rate-limited or temporarily unavailable reads. Database writes remain sequential. See `docs/esi-sync-efficiency.md` for scope and deployment limits.
- Prepared application, API, package, Android, export metadata, and service versions for the next development cycle. Android versionCode is now 20.

## [1.0.1] - 2026-09-15

Release title: **EQM - v1.0.1 - Are We There Yet? Update**

### Added

- Added System Distances & Warp Time as the bottom Navigation widget, with system autocomplete, origin selection, ordered object lists, AU distances, and an editable warp-speed/align-time reference calculation. The result prominently warns that acceleration and deceleration are excluded.
- Added persistent SDE celestial positions, public ESI refresh, and token-scoped accessible Upwell positions with optional structure-ID resolution. Unknown positions stay unavailable. Migration `0080_system_distances` is required; existing installations can use Refresh ESI objects without a full SDE reimport.

### Changed

- Bumped the application, frontend package/lockfile, API, Android wrapper, export metadata, README badge, and service user agents to 1.0.1. Android versionCode is now 19.

## [1.0.0]

Planned release title: **v1.0 — The Bigger Slice of PI Release!**

Tag: `v1.0` (not yet published); application/package version: `1.0.0`. [Complete release overview](docs/releases/v1.0.md). The overview uses the actual Git boundary after `v0.1.23.1-beta` (`6d95a7b`), including the later Skills exports commit historically documented under that version below.

### Changed

- Added the v1.0 release overview and an audited screenshot gallery with eight fresh component captures, all 63 historical images, current module mapping, and explicit provenance/coverage notes. Updated README installation estimates, install anchor and fitting status.

- Replaced the PI chain calculator's sequential headline time with an overlapping-cycle estimate and separate per-tier/per-product production times; sequential timing remains a labeled comparison.

- Extended the Production Calculator to turn lower-tier feedstock (including P2) into complete P3/P4 chains, with shared-input accounting, intermediate leftovers, and per-recipe factory counts.

- Prepared EQM 1.0.0 as a regular release, without the beta/prerelease label.
- Added a visible Fitting Simulator notice: for informational purposes only, still in development, and not PYFA-complete.

### Added

- Added My Characters Only (default), verified My Corp Pilots for directors, and All Characters for admins/hosts to PI; selected pilots now drive colony totals, supply reports and exports. Corporate membership through an unprivileged alt does not grant corporation-wide PI visibility.

- Added individual ingredient import buttons to the PI Production Calculator alongside the existing bulk hangar import, plus a corporation asset sync action beside the inventory source selector.

- Added bright-green PI surplus reporting, selectable corporate station/Upwell hangar stock with saved browser preference, and separate inventory/runway accounting.
- Added a Rust-backed PI Production Calculator for recipe ingredients, parallel factories, runtime, limiting inputs and leftovers, with optional hangar-stock autofill.
- Added EVE (UTC) and local clocks to the top bar.

- Added a PI operation planner with ESI order-depth pricing, profit/output/quota comparisons, buy-versus-make choices, per-pilot colony proposals, costs, hauling and maintenance constraints.
- Added private scenarios, recoverable calculation runs, recipe/inventory graphs, system scouting, build/shopping CSVs, frozen-price replay, and original native template previews with explicit in-game validation limits.
- Added a persistent Rust allocation worker in `eqm-core`, enabled by default for planning, with Python reference/shadow/fallback modes and cross-language parity tests.
- Added Alembic migration `0079_pi_planning` for scenario/job records; deploy backend and frontend together. See `docs/pi-operation-planner.md` for operation, validation and model limits.

## [0.1.24-beta] - 2026-08-30

### Changed

- Extended Character Skills CSV exports with typed skill and queue rows, complete queue timing/SP fields, per-character queue sync metadata, and queue totals in JSON for easier downstream analysis.
- Made the authenticated EQM logo return directly to the Overview page.
- Bumped the visible application, package, backend API, Android wrapper, export metadata, README badge, and outbound service user-agent versions to 0.1.24-beta.

## [0.1.23.1-beta] - 2026-08-30

### Added

- Added **Export All CSV** and **Export All JSON** actions to Character Skills for downloading every skill profile visible to the current account, including full queue data in JSON.

### Security

- Replaced the publicly reachable Vite development server in the Docker deployment with a compiled production frontend served by Nginx, rejected Vite-internal probe paths, and added conservative response-security headers.
- Restricted the published PostgreSQL, Redis, backend, and frontend ports to the host loopback interface so only the host reverse proxy and local administration can reach them directly.
- Updated the frontend lockfile to patched Nano ID and PostCSS dependency versions after automated probes exposed the development server configuration.

### Fixed

- Marked `sde-fetch.sh` executable in Git so Linux deployments can run the SDE refresh helper without a manual `chmod +x` repair.

### Changed

- Bumped the visible application, package, backend API, Android wrapper, export metadata, README badge, and outbound service user-agent versions to 0.1.23.1-beta for the security hotfix release.

## [0.1.23-beta] - 2026-08-29

### Added

- Cut personal and corporation Financial Analytics calculations over to Rust, including daily closes, carry-forward series, wallet growth and extremes, income/spending velocity, notable activity ordering, change-only privacy views, and wealth distribution; retained Python permissions, SQL baselines, journal enrichment, shadow comparison, and automatic fallback through `EQM_FINANCIAL_ANALYTICS_ENGINE`.
- Cut Planetary production-history aggregation over to Rust, including cutoff prorating, character/product and tier totals, current production rates, rankings, and anonymous-contributor handling; retained Python snapshot persistence, SDE/SQL enrichment, shadow comparison, and automatic fallback through `EQM_PLANETARY_ANALYTICS_ENGINE`.
- Cut Event Analytics and aggregate fleet composition over to Rust, including range/time-bucket attendance reporting, RSVP and registration totals, role and hull counts, requirement gaps, and unregistered-RSVP counts; retained Python permission and identity handling plus shadow comparison and automatic fallback through `EQM_EVENT_ANALYTICS_ENGINE`.
- Cut Industrial Threat and PvP Intel aggregation over to one shared Rust reducer with exact-cent destroyed-value totals, deterministic risk scores, and hull/time/organization/location/group-size rankings; retained Python shadow comparison and automatic fallback through `EQM_THREAT_ANALYTICS_ENGINE`.
- Cut HyperNet deterministic economics over to Rust with exact-cent offer, seeded-node risk, bid outcome, progress, and reconciliation calculations; retained Python shadow comparison and automatic fallback under the independent `EQM_HYPERNET_ENGINE` switch.
- Added last-hour ESI traffic intelligence to the Jump Capable Ship Plotter, Route Checker/Gatecheck, and PvP Intel Report. Route systems and jump alternates now display ship jumps, ship kills, and pod kills from a shared five-minute cache backed by hourly observations rather than scraping Dotlan.
- Added supercapital-aware docking targets to the Jump Capable Ship Plotter. Supercarriers and titans now route only through known Keepstar-class structures, exclude NPC stations from their destination details, and warn operators that structure eligibility does not guarantee docking or tether access. Character and corporation structure syncs retain ESI structure types so accessible allied and public Keepstars can participate after refresh.
- Added dynamic Battle Reports built from the existing Killboard cache. Select a permission-visible pilot to reconstruct their latest engagement using a configurable inactivity gap, deterministic affiliation connectivity, and explicit third-party/ambiguous handling; Involved, Summary, Timeline, Damage, and Composition views expose team efficiency, organizations, pilots, hulls, losses, damage, and direct zKill evidence links without duplicating canonical ESI killmail storage.
- Added revocable public Battle Report snapshot links. Shared reports use unguessable tokens, open without an EQM account, retain the exact generated report rather than silently changing with later syncs, and expose creator-side copy and view-count controls.
- Added canonical SDE ship classes to Battle Report Composition, including groups such as Battleship, Marauder, and Combat Battlecruiser, with an explicit unresolved fallback when SDE data is unavailable.
- Linked Battle Report pilot names directly to their zKillboard character pages in authenticated and public views.
- Added pilot portraits, corporation and alliance names/logos, and ship imagery throughout Battle Report participant, team, timeline, and composition views.
- Added retained Battle Report history browsing with stable engagement seed IDs, a dated system-aware selector, and Older/Newer controls. Public sharing now captures whichever historical engagement is selected instead of always reverting to the latest report.
- Added an **Edit teams** mode to Battle Reports. Drag alliance and corporation chips between the selected pilot's side, the opposing side, and third parties/ambiguous, or reclassify individual non-anchor pilots with a selector. Corporation choices can refine a broader alliance move, individual pilot choices take final precedence, EQM rebuilds all dependent analytics from canonical killmails, and public snapshots preserve every manual classification.

- Added a separate Battle Reports section permission and transparent coverage placards that distinguish canonical ESI facts from zKillboard discovery/value estimates and disclose the active grouping rule rather than presenting best-effort public history as complete.
- Added role-aware Analytics scopes for My Pilots, All Pilots, corporations, and alliances, with Director affiliation limits and convenient category jump links.
- Added privacy-preserving Analytics aggregation: ordinary opt-outs may contribute only as a global cohort of at least three without identifying drilldowns, while HARD STOP data remains excluded for every role. The README now documents these guarantees and the subtraction-attack protection explicitly.

### Fixed

- Fixed Battle Reports classifying the selected pilot and their alliance as third-party/ambiguous when a friendly pilot appeared among the attackers on an allied loss. Friendly-fire records and missing alliance IDs now use linked character/corporation/alliance identity without creating a false opposing-team edge, while the selected pilot's affiliation remains the report anchor.
- **Sync all eligible** on Characters now queues every scope-authorized character dataset registered in the Sync & Freshness Center, including the previously omitted Jump Clones and active implants collector. When a character has multiple active authorizations, EQM selects the newest eligible token per dataset instead of allowing one partial-scope token to hide another usable authorization. Bulk progress reports the current dataset by its user-facing name, while character and wallet privacy opt-outs remain hard exclusions.

### Changed

- Bumped the visible application, package, backend API, Android wrapper, export metadata, README badge, and outbound service user-agent versions to 0.1.23-beta for release.

## [0.1.19-beta] - 2026-08-20

### Added

- Added a permission-aware Character Skills finder with comma-separated multi-skill search, All/Any matching, minimum trained-level filtering, pilot result counts, and concise matched-skill badges.
- Added consistent record finders for research and manufacturing projects, contracts, HyperNet offers, and jump-clone implants/custom sets; existing Standings and Corporate Exchange search remain available.

- Added four baseline-aware Analytics widgets for the selected reporting range: top 10 NPC corporation standing gains, NPC corporation standing losses, faction standing gains, and faction standing losses. Rankings use four-decimal unmodified ESI base standings, sum net movement across pilots visible to the viewer, exclude first-observation coverage, and begin accruing through automatic standings snapshots.
- Added a permission-aware Analytics pilot-scope selector for **All visible pilots**, **My data**, or an accessible corporation. The selection filters pilot history, standings, skills, mining, research, planetary, blueprint, and eligible corporation widgets without weakening Financial Analytics privacy boundaries.

- Added a private, account-scoped Bounty Analytics module backed by retained character wallet journals, with authoritative NPC bounty classification, deterministic payout ticks, 1/7/30/90-day and all-history views, tick/hour/day charts, pilot and historical-corporation filters, summary metrics, traceable leaderboards, paged ledger evidence, and CSV export.
- Added corporate-tax analytics to bounty history. Each tick preserves ESI's original net wallet amount and first-import corporation identity; gross bounty, corporate tax, and effective rate are calculated only from authoritative tax fields, missing evidence remains Unknown, and tax cards, charts, leaderboards, filters, drilldowns, and exports expose reconciliation coverage without applying current corporation tax rates retroactively.

- Added an explicit **Exact Match** option to Character Contacts Sync. Its preview identifies destination-only contacts by name and character, then the confirmed apply operation creates missing contacts, updates changed standings/watch states, and deletes extras in ESI-safe batches so selected characters match the source one-for-one.
- Moved Character Contacts Sync apply operations into durable background jobs so long multi-character copies and Exact Match runs return immediately instead of timing out, report per-target progress in the Sync & Freshness Center, resume their status after navigation, preserve completed targets when another fails, and recover queued/running work after a backend restart.

- Added the EQM Killboard: polite incremental zKillboard discovery, authoritative ESI killmail retrieval, normalized victim/attacker/item storage, raw source payload retention, deduplication by killmail ID, durable resumable cursors, direct zKill links, and account/character/corporation combat analytics across configurable 7/30/90-day views.

- Added combat analytics for kills, losses, zKill-estimated ISK destroyed/lost and efficiency, solo/fleet participation, final blows, damage contribution, hull usage/destruction/loss, system/region/security activity, recurring opponents, streaks, inactivity, and characters frequently appearing together. Registered Killboard gauges also feed EQM's existing snapshot infrastructure.

- Added administrator-configurable Killboard enablement, refresh period, historical lookback, zKill request delay, and page ceiling, plus per-role section permissions and explicit discovery-coverage/source placards.

### Changed

- Killboard synchronization automatically refreshes when due and the module is visited, while preserving its server-side cursor and page progress across navigation. Failed source requests retain every previously imported canonical record and can be resumed safely.

### Fixed

- Fixed Jump Clone sync failures for clones located in Upwell structures by storing EVE location IDs as 64-bit integers; failed refreshes now explicitly confirm that previously synced clone data was preserved.

- Character summary hover cards now render through a viewport-level overlay, automatically flip above their trigger near the bottom edge, remain constrained to the visible window, and track scrolling or resizing instead of being clipped by card lists, tables, and other overflow panes.

- Character wallet journal synchronization now writes large histories in bounded, transaction-safe batches instead of exceeding PostgreSQL's 65,535-parameter statement limit. Aggregate Character Sync failures also suppress generated SQL and parameter dumps so the review placard remains concise and useful.

- Killboard opponents and other public combatants now resolve through ESI into a dedicated, refreshable entity-name cache instead of remaining as raw `Character 123456789` or corporation/alliance ID labels. Deleted or inaccessible entities continue to show an explicit ID fallback without breaking analytics.

- Replaced the Killboard's leftover personalized ledger heading with the generic **EQM Violence Ledger** label used by every installation.

## [0.1.18-beta] - 2026-08-06

### Added

- Added ESI manufacturing jobs to Research Projects, including character and corporation jobs, active/history views, activity filtering, a dedicated summary count, and Analytics attribution alongside ME/TE, copying, and invention.

- Added **Send to EVE** for saved and draft fittings. Users can choose one of their own linked characters, authorize `esi-fittings.write_fittings.v1` through EVE SSO when needed, and save the EQM fit directly into that character's EVE fitting library; write-token ownership remains account-private even for EQM staff.

- Added EVE-compatible Skill Plan export with one-click clipboard copy and UTF-8 text download. Target levels expand into ordered individual levels for EVE’s Import Skills from Clipboard action, with a warning for plans beyond the client’s 150-level personal-plan limit.

- Added multiple, optionally fitting-specific skill-plan links per doctrine; plan links now deep-link directly to the selected Skills > Skill Plans record, and two or more plans can be combined into a reviewed master plan with duplicate skills retained at the highest requested level.

- Added permission-filtered Assets and Blueprint Library exports in CSV and JSON. Users can export the current filter or every accessible record; exports include a versioned schema, UTC generation time, application version, stable EVE IDs, BPO/BPC research/job context, item taxonomy, volume fields, exact-ID-safe JSON strings, timestamped filenames, and explicit unknown pricing fields. Optional privacy controls can suppress owner/location names and IDs, substitute user-defined location aliases, or replace sensitive IDs with keyed hashes.

- Expanded Doctrine Management from one canonical fit per doctrine to an ordered multi-fit doctrine library. Officers can now create a named doctrine before attaching fits, add or remove several shared fits, select a primary compatibility fit, inspect each fit, and run live multi-hub market appraisal with per-fit and combined buy, split, and replacement totals. Existing doctrines migrate their canonical fit automatically.

- Added an integrated Doctrine Management module with searchable list/detail views, officer-managed create/edit/archive workflows, configurable validated priority fields and generated or manual priority codes, canonical Fittings links with historical snapshots, inline EFT fit creation, audit metadata, and optional Skill Plan links. Existing Calendar & Events doctrine records remain compatible and can be upgraded in place.

- Added editable Skill Plans inside the Character Skills module. Plans may be built manually or generated from a doctrine/fitting using imported EVE SDE dogma for hulls, modules, rigs, drones, fighters, charges, scripts, and recursively available prerequisites; repeated requirements are deduplicated at the highest minimum level, generation sources remain visible during review, and linked-character progress distinguishes complete, partial, and missing skills.

- Added Ship Replacement Requests with owner-scoped EQM character selection, doctrine or general fitting selection, labeled EVE-time/UTC loss date and time, stable historical name snapshots, search and filters, draft editing, and the extensible Submitted → Under Review → Approved/Rejected → Paid workflow. Officer review permissions and all data validation are enforced on the server.

- Expanded SRP into staff-created operation instances with generated submission links, open/closed intake, inherited operation/doctrine context, configurable loss reasons, location and organization snapshots, encrypted optional killmail hashes, immutable fitting composition, fixed-precision loss and reimbursement values, duplicate/invalid/test/cancelled controls, and append-only workflow/review events.

- Added a permission-filtered SRP Analytics workspace with UTC/custom-range reporting, loss and ISK trends, doctrine/fit/ship/class/pilot/operation/organization/location/status breakdowns, reimbursement gaps, data-quality indicators, aggregate drilldowns, and exact detailed or aggregate CSV exports. Missing valuations remain unknown rather than becoming zero.

- Added systemic resumable progress tracking for bulk character workflows. Character Data, Character Skills, Mining, Research, and both bulk and per-character Planetary Industry syncs now remember their server job, stop page-local polling when the module is left, and resume the same progress indicator when the user returns. Stale references are safely cleared after expiry or a backend restart.

- Added live bulk-workflow rows to the ESI Sync & Freshness Center. Character Data Sync, Character Skills, and Planetary Industry coordinators are now counted and refreshed while active, including overall progress and the current character/data type.

- Added a permission-filtered ESI Sync & Freshness Center that consolidates durable per-character dataset status, age, active and failed jobs, never-synced data, missing scopes, and owner-disabled collection. Full character sync opt-out and wallet-history opt-out are identified as intentional privacy states instead of false failures.

- Added a third-party research and provenance ledger plus a README acknowledgment for feature-direction research informed by the MIT-licensed EVE Buddy project. The record clearly separates independent implementation and validation evidence from incorporated source code or assets.

- Added a versioned fitting-reference fixture harness with required provenance, explicit tolerances, reusable metric-path assertions, and an initial formula-based Fenrir fixture. Independently verified Pyfa or EVE-client fixtures can now become measurable release gates without treating EQM's own output as its source of truth.

- Added a host-selectable Analytics storage policy: **Full History** preserves every eligible observation, while **Changes + Daily Checkpoints** stores metric values only when they change and limits high-volume skill, corporation, and blueprint detail to daily checkpoints. The lower-storage mode is the default for new installations; upgrades with existing history remain on Full History until a host changes it. Blueprint removals are retained as explicit zero-value changes, and switching modes never rewrites existing history.

- Added selected-range coverage metadata and an Analytics placard that reports the history actually available instead of implying a complete 7D/30D/90D/1Y window. Metric series are explicitly treated according to their own timestamps rather than as globally synchronized snapshot runs.

- Added a compact Change Composition widget for skill points, corporation wallets, members, and blueprints. Net change is separated into organic movement for already-observed owners and coverage change from first-time observations, preventing newly linked characters or corporations from masquerading as enormous growth.

- Added an enforced analytics metric registry. Every snapshot metric now declares entity and time aggregation, supported rollups and transforms, value kind, dimensions, privacy scope, version, and chart compatibility; unregistered or incorrectly scoped metrics are rejected before collection.

- Added registry-declared virtual metrics. Wallet balance observations now produce daily and weekly deltas, percentage growth, and 30-day rolling averages at query time without collectors storing redundant derived rows; financial KPIs consume the same shared derivation engine.

### Changed

- Rebuilt the fitting simulator's common cold-fit calculation path around imported SDE dogma and character skills. Turret/launcher/drone damage, hull bonuses, resistance compensation, extender and repair rigs, capacitor use, targeting, propulsion, signature radius, sensor compensation, resource reductions, and drone activation now follow the applicable skill and module state instead of broad name-based approximations. Loaded charge and script effects, T2 hull-skill routing, command bursts and their charges, plate mass, passive-coating compensation, and shared agility effects now use the same reusable Dogma path across ship classes.

- Added externally verified Pyfa 2.68.0 All-V and Steihl Lianul reference evidence for Rail Moa, Rapid Light Caracal, Active Armor Vexor, and command-burst Absolution fits, including explicit heat, implant, booster, fleet-effect, module-state, drone-state, rounding, and SDE-version provenance. The Absolution fixture is also cross-checked against the EVE fitting simulator for offense, tank, movement, targeting, and drone output.

- Added an isolated Python 3.12 backend test image and opt-in Compose test profile. The complete pytest suite and the focused fitting regression fleet now run through repeatable Docker commands without installing pytest in the production backend or worker images.

- Historical character, corporation, and financial trends now include the most recent observation before the selected range as their opening baseline, keeping deltas and unchanged series correct under change-only retention.

- Analytics gain rankings now remain explicitly organic: owners need a comparison baseline before their movement can appear as training, wallet, member, or blueprint growth.

- Duplicate-blueprint analytics now reads the current scoped blueprint inventory rather than depending on the latest retained full-detail checkpoint.

- Bumped the visible app, package, backend API, Android wrapper, README badge, and navigation-intel user-agent versions to 0.1.18-beta for the next development cycle.

- Improved historical chart rendering with dynamic non-zero Y-axis domains, 5–10% peak headroom, human-friendly tick intervals, date labels that adapt from daily through quarterly views, and pointer crosshairs with readable multi-series value cards.

- Character dossiers now display both base NPC standings and effective standings calculated from active Diplomacy, Connections, or Criminal Connections levels, including the applied skill and level; the interface clarifies that Social affects future gains rather than the current standing.

### Fixed

- Fixed the Skill Plan editor remounting its form after every keystroke, which caused name, description, search, per-skill notes, and plan-notes fields to lose focus after a single character.

- Fixed Blueprint Library exports leaving canonical locations blank for blueprints nested beneath containers and corporation offices. Export schema v2 now follows the permission-checked asset hierarchy to the containing station or Upwell structure, exposes immediate and root locations plus container ancestry and corporation flags, classifies resolved/parent-resolved/anonymized/inaccessible/unresolved records, reports location-resolution quality totals, and uses the same canonical root location in the Blueprint Library UI.

- Fixed Doctrine Management text fields losing focus after every typed character. The editor now stays mounted through form-state updates, so names, purposes, searches, notes, priority configuration, and inline EFT input accept uninterrupted typing.

- Fixed the Blueprint Library dropping originals while ESI temporarily removes an installed blueprint from the normal blueprint inventory response. Active ME, TE, and copying jobs now contribute a permission-filtered in-research library row, preserve the last observed ME/TE and location context, remain searchable, and do not appear as a false Missing BPO.

- Fixed Character Data Sync appearing as zero active jobs while its coordinator was still processing characters between durable ESI subjobs. Bulk job access is now scoped to the account that launched it so persisted browser references cannot expose another user's progress.

- Fixed EFT imports that misclassified Drone Damage Amplifiers, Drone Link Augmentors, and Omnidirectional Tracking Links as drones, which removed them from their actual fitting slots and corrupted resources, damage, range, and capacitor estimates.

- Fixed online-but-inactive fitted modules and inactive drone-bay entries contributing active effects, and corrected afterburner capacitor use to include both Afterburner and Fuel Conservation skill modifiers plus the trained activation cycle.

- Fixed shield booster repair amounts being mistaken for permanent shield capacity, made applicable hull rate-of-fire modifiers carry through to turret capacitor draw as well as weapon DPS, and stopped applying a stacking penalty to SDE-declared stackable capacitor rechargers.

- Fixed T2 ammunition such as Scorch and Conflagration being omitted from laser charge selectors. Fitting controls and simulation now use the SDE's allowed charge groups and charge sizes, so modules offer compatible standard, faction, and T2 charges without mixing weapon sizes.

- Fixed draft normalization moving Armor and Shield Command Bursts into low or mid slots because their bonus-family names resembled tank modules. Every command-burst family now remains in a high slot when cloning, importing, editing, or repairing a draft.

- Fixed SDE imports preferring stale nested `fsd` copies over newer root YAML files, and fixed duplicate pending placeholder groups during large current-SDE imports. Re-importing now refreshes current ship cargo, module attributes, Dogma, scripts, and ammunition metadata reliably.

- Character wallet journal sync now deduplicates repeated ESI reference IDs and uses an atomic database upsert, preventing an already-stored journal entry from failing the entire balance/history sync. Failure records also omit enormous bulk-parameter dumps.

## [0.1.17-beta] - 2026-08-03

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added historical character wallet collection on eligible syncs, including daily balance snapshots, growth and change KPIs, income/spending velocity, and locally cached wallet-journal events enriched with item-level market purchase and sale details.
- Added a dedicated Financial Analytics dashboard with personal wallet history, notable financial-event timelines, corporation-wide trends, wealth distribution, and privacy-preserving aggregate views without richest-pilot leaderboards.
- Added explicit, owner-only consent for corporation Financial Analytics. Wallet history defaults to the pilot's private dashboard and contributes to no corporation metric until that pilot opts in; staff cannot opt in on a pilot's behalf.
- Added owner-only hard wallet opt-out controls. Opting out purges stored wallet snapshots and journal events, clears the current balance, blocks future collection without staff override, and excludes the pilot from every financial aggregate.
- Added director-controlled corporation wallet-total visibility. Corporation wealth combines every synced corporation wallet division with explicitly opted-in pilot wallets and shows the sources separately; reporting defaults to rebased trends, and raw totals appear only when explicitly enabled for authorized officers.
- Added an opt-in Remember me sign-in using a 30-day HttpOnly, SameSite cookie, with cookie-aware API requests and explicit server-side cookie removal on sign-out.
- Added live Planetary Industry checkpoint simulation that advances extractor cycles, routed commodities, factory production, storage capacity, starvation, and blocked outputs from the last ESI observation to the current time.
- Added accessible Character Skills dogma popovers with lazy-loaded descriptions, rank, training attributes, prerequisites, per-level and current effective bonuses, affected categories, and EVE type/effect IDs.
- Added week-long local dogma caching plus authoritative SDE type-bonus lookup so repeated hover, focus, and touch access is immediate while hull-specific bonuses remain accurate.
- Added a compact Character Skills report-action menu on narrow cards so Expand and Sync Skills remain visible while Copy Report and Download Report stay available without crowding the layout.

### Changed

- Included character wallet balance and journal collection in Sync All when the ESI scope is present, while independently honoring the wallet hard opt-out so other character data can continue syncing.
- Extended all queued character-sync polling to a hard 30-minute maximum across Characters, Skills, Mining, Planetary Industry, and Research, with a shared timeout message instead of indefinite polling.
- Enforced character sync opt-out as a non-overridable financial privacy boundary on character sheets: other accounts, including staff, no longer receive contract ISK fields or kill-history ISK totals for an opted-out pilot.
- Distinguished projected PI inventories and factory health from their ESI-observed checkpoint values, with automatic 30-second local refreshes and stale-checkpoint warnings.
- Bumped the visible app, package, backend API, Android wrapper, README badge, and navigation-intel user-agent versions to 0.1.17-beta for the next development cycle.
- Reworked shared mobile and foldable layout behavior with container-aware skill cards, wrapping toolbars and action groups, compact navigation, responsive statistics, reduced small-screen spacing, and removal of nested Skills-page scrolling.

## [0.1.16-beta] - 2026-07-30

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added the manual-first HyperNet Tracker with offer planning, exact fee/core/profit calculations, seller-seeded node risk, progress snapshots, participant observations, reconciliation, and history. HyperNet offer data is never assumed to be available through ESI.
- Added the Calendar & Events workspace with scheduling, multi-character registration, fleet composition, independent attendance, and participation analytics.
- Added quick Going or Maybe RSVP controls for every linked character, allowing several pilots from one EQM account to join the same event.
- Added ordered required-cyno waypoint input to the Jump Capable Ship Plotter. EQM automatically fills valid jumps between origin, each system where the pilot already has a cyno, and the destination while retaining fuel, kill, and activity intelligence.
- Added selectable alternate jump systems to every plotted leg and rendered them on the operational map, with explicit `NO STATION` and `ONLY RED STATIONS` warnings.
- Added one-click replanning through a selected alternate jump point. EQM retains the original ship, skills, destination, station safety, avoids, intel filters, and feasible required cynos; any required cyno that cannot be retained is named in a visible route-warning placard.
- Added a persistent Analytics loading placard that warns long-running reports may take time and should not be interrupted by refreshing the page.
- Added host-visible legacy Analytics storage inspection and confirmation-gated compaction that preserves every manual snapshot plus the latest complete automatic snapshot for each UTC day.

### Changed

- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.16-beta for the next development cycle.
- Reworked corporation wallet and blueprint trends into daily closing series with a distinct color, line, and latest-value legend for each corporation.
- Made automatic Analytics snapshots scope-aware and coalesced identical character/corporation sync observations for one hour, eliminating full-library blueprint and skill duplication on unrelated ESI refreshes.
- Reduced Analytics summary query duplication, added history-query indexes, and loaded each selected character/corporation history set once per report.

### Fixed

- Stopped Analytics trend charts from interleaving every raw refresh into a repeating high/low bar pattern instead of displaying the selected historical range.
- Removed unlinked characters from the active Characters list as soon as their last ESI token is revoked, while retaining their stored historical data.

## [0.1.15-beta] - 2026-07-29

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Replaced the public Corporate Exchange seller-name clipboard action with one-time EVE SSO authorization that opens a polished, addressed purchase-request draft in the buyer's running EVE client for review and sending.

### Changed

- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.15-beta for the next development cycle.

## [0.1.14-beta] - 2026-07-28

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added live five-hub appraisal previews to the Corporate Exchange listing editor, with one-click buy or sell price selection for fixed-price listings and auction opening bids.
- Added auction listings to the Corporate Exchange with opening bids, optional hidden reserves, scheduled endings, complete-lot or partial-quantity bidding, and configurable public, highest-only, or seller-private bid displays.
- Added account-free public Exchange links so alliance members can inspect shared fixed-price listings or auctions and submit contact-backed bids without receiving an EQM account.
- Added seller bid review with accept or reject actions, automatic listing-stock reservation, transaction records, notifications, and audit history when a winning bid is accepted.

- Added the first Corporate Exchange marketplace slice with ESI-linked seller identities, fixed-price personal listings, permanent shareable URLs, package manifests, five-hub appraisal snapshots, atomic partial or complete-lot reservations, transaction records, buyer/seller notification records, and audited listing activity.
- Added an extensible marketplace schema for future bids, auctions, corporation-owned stock, counteroffers, storefronts, and moderated transaction workflows without presenting those unfinished paths as active features.
- Added appraisal-ready implant shopping-list exports for individual jump clones, all clones on a selected character, and custom implant sets, with duplicate implant quantities combined automatically.
- Added a Planetary Industry workspace with queued ESI sync, colony and layout storage, SDE Dogma-backed extractor program projections, routed factory warnings, storage totals, and character/system/planet filters.
- Added historical Planetary Industry production observations and Analytics widgets for P0 extraction through P4 manufacturing, including tier totals, current projected throughput, per-commodity leaders, and filterable pilot rankings.
- Added SDE-backed Planetary Industry schematic names, products, cycle outputs, and input recipes so factory rows describe what they manufacture instead of showing only schematic IDs.

### Fixed

- Protected committed Exchange claims and active auction bids from destructive stock, package-content, and auction-price edits while preserving each transaction's recorded price.
- Corrected Exchange totals and appraisal comparisons to follow the stock still available after partial sales.
- Unified draft and saved-listing appraisals through EQM's shared market calls and corrected multi-package listings to price the full offered quantity.
- Fixed Planetary Industry reauthorization so the core and PI-specific SSO flows request `esi-planets.manage_planets.v1`, persist the granted scope, and return directly to the PI workspace.
- Moved single-character Planetary Industry sync into a queued status job so colony imports no longer time out in the browser.
- Kept active, paused, and ready-for-delivery ME, TE, and copying jobs in blueprint analytics as a deduplicated shadow inventory keyed by ESI blueprint item ID.
- Resolved corporation asset flags to configured corporation hangar division names and expanded authorized Upwell structure-name refreshes, while retaining raw ESI identifiers when a private location cannot be disclosed.
- Fixed corporation offices in third-party Upwell structures by preserving external structure IDs that ESI reports as item locations, resolving them through authenticated structure lookup, and propagating the structure name through nested asset containers.

### Changed

- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.14-beta for the next development cycle.

## [0.1.13-beta] - 2026-07-27

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added per-character NPC standings sync and display for agents, NPC corporations, and factions, with resolved ESI names, source filters, search, sorting, relationship meters, sync freshness, and Sync All integration.

### Changed

- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.13-beta.

## [0.1.12-beta] - 2026-07-22

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added a configurable public recruiting subheading and safe structured description sections using plain Markdown-style headings without rendering raw HTML.
- Added per-character categorized skill report exports with clipboard and plain-text download options for sharing trained levels, skill points, sync recency, and the current training queue.

### Fixed

- Protected committed Exchange claims and active auction bids from destructive stock, package-content, and auction-price edits while preserving each transaction's recorded price.
- Corrected Exchange totals and appraisal comparisons to follow the stock still available after partial sales.
- Filtered Research Projects corporation queues through EQM's approved corporation scope while preserving corporation-owned jobs whose ESI installer is an active SSO-linked character, including restricted linked-installer syncs for otherwise excluded corporations.
- Fixed Analytics corporation scope so only corporations with current successful corporation-level ESI access contribute to snapshots, growth widgets, metric exports, and corporation-owned blueprint reporting.
- Fixed applicant character linking so incomplete applications can be saved as drafts before EVE SSO opens in a forced separate tab, preventing in-progress answers from being lost.
- Removed duplicated decorative markers from configured recruiting lists while retaining the original stored content.

### Changed

- Polished the public Recruiting page with clearer hierarchy, natural-height responsive cards, expandable long lists that retain core expectations, a concise privacy summary with an accessible full notice, improved form readability, and a DST-aware Typical member activity window.
- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.12-beta.

## [0.1.11-beta] - 2026-07-20

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added a configurable Recruiting module with public corporation/alliance branding, applicant accounts and drafts, limited-scope EVE character verification, main-character selection, recruiter review queues, interview coordination, applicant messaging, audited decisions, privacy/retention controls, and capability-based Recruiter and Recruitment Administrator access.
- Added Recruiting Initial Setup with ESI-resolved corporation, alliance, logos, and current CEO; manual CEO overrides are reserved for explicit audited edge cases.
- Added selectable ISK-share or mineral-share Mining Op settlements, with deterministic whole-unit mineral allocation, proportional reserve and expense retention, and immutable per-pilot mineral payout snapshots.
- Added one-click Discord-ready Mining Op reports for previews, drafts, and finalized settlements, including scope, refined output, deductions, payout mode, and itemized pilot shares.
- Added a Host account role above Admin for installation ownership and host-only database maintenance, including status inspection, portable `.eqmbackup` exports, transactional restores, and confirmation-protected database clearing that retains the signed-in host and schema.
- Added EVE Online Multibuy-ready clipboard exports for either asset-aware remaining needs or complete shopping lists using plain item-name and quantity rows.

### Fixed

- Protected committed Exchange claims and active auction bids from destructive stock, package-content, and auction-price edits while preserving each transaction's recorded price.
- Corrected Exchange totals and appraisal comparisons to follow the stock still available after partial sales.
- Fixed the signed-out Apply / Recruiting link so hash-route changes immediately open the public recruiting page without requiring a manual reload.
- Accepted CCP's current no-trailing-slash EVE SSO token issuer and returned recruitment-link failures to the applicant workspace instead of exposing a raw API error page.
- Saved the current recruitment application draft before opening EVE SSO in a separate window, then refreshed the original application when character linking completes.

- Hardened EVE SSO identity handling by validating access-token signatures, issuer, audience, expiry, signing key, and configured application client before trusting character claims.
- Added the required ESI compatibility-date header through the shared ESI client and all containerized sync paths.
- Fixed fitting simulations retaining stale or unchanged module values after an undefined multiplier helper crashed fresh calculations.
- Corrected freighter cargo and velocity calculations to derive racial skill type IDs, per-level hull bonuses, and fitted module multipliers from imported SDE Dogma data, including cargo expanders, reinforced bulkheads, and inertial stabilizers.
- Added SDE-backed ship mass and align-time calculations using hull agility, applicable piloting skills, fitted mobility modules, and selected implant or implant-set Dogma effects.
- Corrected capacitor capacity, recharge time, and peak recharge calculations to apply imported Capacitor Management and Capacitor Systems Operation skill bonuses.
- Updated the bundled SDE fetch helpers to use CCP's official always-latest YAML export and made the simulated pilot explicit in Character Readiness.
- Added the first fitting regression-fleet sentries covering Fenrir cargo, structure, signature, velocity, role-based fitting cost, valid slot state, and exact SDE-derived reference output.
- Added PostgreSQL client compatibility handling for restores and excluded internal migration metadata from backup data to prevent restore conflicts.
- Protected the final Host account from deletion or demotion and applied Host access consistently across existing administrative tools.

### Changed

- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.11-beta.
## [0.1.10-beta] - 2026-07-16

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added first-launch Android server setup and persistent in-app Server Settings so sideloaded clients can switch EQM installations without rebuilding the APK.

- Added a Host account role above Admin for installation ownership and host-only database maintenance; existing installations promote the oldest active administrator during migration.
- Added Settings controls to inspect and export portable database backups, transactionally restore matching EQM backups, and irreversibly clear all stored data while retaining the signed-in host account and schema.

- Added a persistent Next Research Queue beneath Research Projects with visibility-aware owned BPO/BPC search, research activity and run planning, source location snapshots, and editable source-hangar tracking.
- Added queue ordering, pending/completed views, completion and restoration controls, deletion, and retained completed entries for operational history.

- Added plain-text shopping-list clipboard exports for either asset-aware remaining needs or every row's full requested quantity, omitting pricing, categories, headers, and totals.
- Added a private Notes & Lists workspace for freeform notes and persistent resupply lists with tags, destination systems, station/structure targets, preferred market hubs, search, sorting, duplication, soft deletion, and undo.
- Added SDE-backed item-line parsing and manual resolution for list imports, including explicit duplicate merging, editable quantities, six fulfillment statuses, bulk updates, reordering, and completed-item cleanup.
- Added visibility-aware asset cross-reference summaries for requested, at-destination, elsewhere, and remaining quantities with owner filters, sync freshness, and expandable location details.
- Added selected-item market pricing across configured trade hubs using requested or remaining quantities without changing item status or initiating purchases.
- Added Notes & Lists persistence, migration, permissions, shared asset-visibility and item-parser services, and focused parser/validation/CRUD tests.

- Added a persistent Mining Op Settlement workflow beneath the Mining Ledger with saved-operation or date-range sourcing, contribution-based automatic miner shares, manual support pilots, and exact ISK payout reconciliation.
- Added authoritative actual-refined-output entry using SDE mineral choices, captured hub or manual unit prices, refiner metadata, operation reserves, repeatable expenses, fixed-percentage payouts, and weighted-share compensation.
- Added editable settlement drafts and immutable finalized snapshots that retain source ledger rows, prices, outputs, deductions, participant calculations, warnings, and payout results for future analytics.
- Added backend settlement calculation tests covering percentage normalization, gross value, reserves, deductions, fixed and weighted payouts, manual pilots, missing and overridden prices, validation failures, and deterministic cent rounding.

- Added a persistent per-character Mining Ledger with paged ESI history sync, detailed residue-aware CSV/TSV imports, SDE ore/system metadata, and captured market estimates.
- Added named mining operations grouped by solar system, selected participants, and configurable time windows, including miner/booster roles and optional ship/crystal notes.
- Added mining analytics for recovered and gross extraction, residue loss, net value, ore composition, yield history, system output, highest-value miners, highest-volume miners, and residue-measured efficiency rankings.
- Added a confirmation-protected, character-scoped Mining Ledger reset for correcting imports attributed to the wrong character.
- Added per-corporation analytics exclusion controls; hidden corporations are excluded automatically, while visible NPC or affiliation corporations can be excluded independently.
- Added Analytics-page corporation scope controls so affiliation-only and historical corporations can be included or excluded without appearing as managed corporations.
- Added submitting-user attribution to Manufacturing ledger cards.
- Added a Start Job action for Manufacturing drafts that begins the job timer from the current local timestamp.
- Added a Research Projects page backed by character industry queues for ME, TE, copying, and invention work, with research-only background sync, retained project history, and researcher/activity analytics.
- Added corporation-owned research projects with Director/Factory Manager role checks, installer attribution, and corporation ownership in project rows.

### Fixed

- Protected committed Exchange claims and active auction bids from destructive stock, package-content, and auction-price edits while preserving each transaction's recorded price.
- Corrected Exchange totals and appraisal comparisons to follow the stock still available after partial sales.
- Fixed a local development/publish environment mismatch that made every stored ESI refresh token appear to require reauthorization; the running backend now uses the database's original token-encryption key and configured EVE SSO client credentials.
- Fixed Character Contacts Sync preview and apply requests failing before ESI access after the token permission guard became database-aware, and display contact-sync failures with error styling instead of a green success notice.
- Fixed user deletion failing when invitation, audit, messaging, manufacturing, mining, or settlement history still referenced the account; deleted accounts are now anonymized, denied login, removed from active account lists, and retained only for historical attribution.
- Fixed Sync All mining jobs failing before persistence because the ESI worker did not import the mining-ledger upsert service.

- Fixed character contract syncs for player-owned structure locations whose trillion-range EVE IDs do not fit the station table's integer key.
- Preserved original contract-sync failures after database errors and displayed every failed Sync All task instead of only the first.
- Stored shared EVE contracts independently per character or corporation so syncing one owner no longer reassigns another owner's contract rows.
- Removed hidden and analytics-excluded corporations from existing analytics summaries, trends, duplicate-blueprint results, exports, and future snapshots.
- Fixed Jump Clone implant dogma cards painting beneath neighboring clone content and enforced an opaque tooltip surface.

### Changed

- Added a hover glow and enlarged opaque job preview to Research Projects rows, and increased the results pane height by approximately 25% for easier queue scanning.
- Replaced Research Project cards with a sortable table and prechecked corporation roles before queuing corporation research syncs.
- Marked the Fittings navigation entry as a bright-red WIP warning while fitting calculations remain under development.
- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.10-beta.

## [0.1.9-beta] - 2026-07-15

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added a Host account role above Admin for installation ownership and host-only database maintenance; existing installations promote the oldest active administrator during migration.
- Added Settings controls to inspect and export portable database backups, transactionally restore matching EQM backups, and irreversibly clear all stored data while retaining the signed-in host account and schema.

- Added Manufacturing analytics widgets for realized output quantity, actual and current input costs, savings, kept/sold disposition, sales revenue, and realized profit.
- Added a README feature-preview warning for the Fittings module while dogma, skill, implant, cargo, and module-derived simulation values remain under active rebuild.
- Added Manufacturing final-product market lookup with highlighted best buy and lowest sell opportunities across major trade hubs.
- Added Manufacturing output tracking for pending, sold, and kept products, including sale price, outcome notes, and sale-margin summary.
- Added Manufacturing line-item price-paid tracking so operators can compare current market value against actual spend and see savings from on-hand materials.
- Added Manufacturing ledger support for ME/TE research, copying, invention, and reaction job tracking with decryptor/datacore/reaction material inputs.

### Changed

- Recolored the "EVE is Excel in a flight suit." tagline with the muted red interface accent on sign-in, invitation, and in-app views.
- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.9-beta.

## [0.1.8-beta] - 2026-07-13

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added a Host account role above Admin for installation ownership and host-only database maintenance; existing installations promote the oldest active administrator during migration.
- Added Settings controls to inspect and export portable database backups, transactionally restore matching EQM backups, and irreversibly clear all stored data while retaining the signed-in host account and schema.

- Added dogma-backed fitting Cargo cards that display current/maximum volume for cargo hold, drone bay, fighter hangar, fuel bay, fleet/ship maintenance bays, infrastructure bay, and specialized holds when the SDE exposes those capacities.
- Added item volume serialization for fitting cargo, drones, fighters, and bay contents so draft fits can estimate carried m3 before simulation.
- Stored EVE type cargo capacity from SDE and ESI metadata so ship cargo holds appear correctly in fitting simulation.
- Made pasted EFT fitting imports refresh public type metadata and return ship cargo capacity immediately to the draft workshop.
- Added a freighter base cargo-capacity fallback so draft fits show known cargo holds even before refreshed SDE/ESI capacity metadata is available.

### Changed

- Consolidated fitting cargo, drones, and fighters into one bay-aware draft workflow with utilization meters and over-limit highlighting.
- Made fitting cargo-hold capacity skill/module-aware in simulation, including racial freighter skill bonuses and fitted cargo-capacity modifiers.
- Corrected Fenrir fallback cargo capacity and kept over-slot fitted modules from contributing simulation effects.
- Corrected cargo-expander math by treating SDE cargoCapacityMultiplier as a direct, unpenalized multiplier and cargoCapacityBonus as a percent bonus.
- Applied imported passive structure HP and max-velocity multipliers so Expanded Cargohold penalties affect fitting tank and movement stats.
- Restored fitting stat estimates for online modules so imported fittings apply module effects without requiring every item to be toggled active.
- Added a red fitting simulator development warning badge because dogma coverage is still incomplete and values may be inaccurate.
- Clamped fitted-slot quantities to one module per slot so draft quantity cannot create false slot overages.
- Improved EFT import slot inference so obvious low-slot modules are not placed in mids just because of sparse section spacing.
- Normalized fitting add/update requests so low-slot modules are not saved into mid slots unless deliberately carried as cargo.
- Hid empty zero-capacity bays from fitting Cargo cards while keeping over-limit checks for bays with contents.
- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.8-beta.

## [0.1.7-beta] - 2026-07-13

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added a Host account role above Admin for installation ownership and host-only database maintenance; existing installations promote the oldest active administrator during migration.
- Added Settings controls to inspect and export portable database backups, transactionally restore matching EQM backups, and irreversibly clear all stored data while retaining the signed-in host account and schema.

- Added Windows and Linux/macOS SDE fetch scripts that download the latest Tranquility SDE into the mounted `sde/` folder with optional extraction.
- Added a persistent red-alert Threat Analyzer header action that jumps from any page to the Local Threat panel.
- Added a Characters-page Sync all eligible action that queues assets, skills, fittings, and contracts for every permitted non-opted-out character with matching ESI scopes and shows queue-badge progress.
- Added corporation hiding and tightened character/corporation lists so metadata-only CEOs and affiliation-only corporations do not appear as managed EQM entries.
- Added pagination and extra spacing to the Assets ledger so large filtered result sets render in manageable pages.
- Reduced browser memory pressure on large asset ledgers by loading a small asset sample at startup and fetching Assets-page rows from a server-backed paged endpoint.
- Expanded the README with detailed EVE developer application, ESI/SSO scope, SDE YAML download/import, and EQM section usage instructions.

### Changed

- Updated installer next-step guidance to use the new SDE fetch scripts.
- Updated installer next-step guidance to point operators at EVE developer credentials, YAML SDE setup, and README setup details.
- Bumped the visible app, package, backend API, Android wrapper, and ESI user-agent versions to 0.1.7-beta.

## [0.1.6-beta] - 2026-07-10

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added a Host account role above Admin for installation ownership and host-only database maintenance; existing installations promote the oldest active administrator during migration.
- Added Settings controls to inspect and export portable database backups, transactionally restore matching EQM backups, and irreversibly clear all stored data while retaining the signed-in host account and schema.

- Added wardec indicators to route, capital jump, and character killmail displays so hostile intel can distinguish war-target losses from ordinary ganks.
- Started frontend segmentation by moving the app version, killmail data shapes, and wardec badge into purpose-built modules.
- Split market appraisal data shapes, pricing helpers, and reusable market widgets out of the large frontend entry module.
- Split navigation route, jump plotter, and threat/intel widgets out of the large frontend entry module.
- Split fitting shared types, simulation helpers, and fit-context widgets out of the large frontend entry module.
- Split fitting sync, import, and saved-fitting list panels out of the large frontend entry module.
- Moved the remaining Fittings page container out of the large frontend entry module.
- Split the Analytics Platform page and analytics data shapes out of the large frontend entry module.
- Split the Alliance Roster page and roster data shapes out of the large frontend entry module.
- Split the Character Skills page and skill sync data shapes out of the large frontend entry module.
- Split the Characters page, persistent character hover card, and character dossier data shapes out of the large frontend entry module.
- Split the Profile page and profile/mail/message data shapes out of the large frontend entry module.
- Split the Settings page, section switch controls, SDE import panel, and permission data shapes out of the large frontend entry module.
- Split the ESI Sync page and ESI contact-sync data shapes out of the large frontend entry module.
- Split the profile user administration pane out of the large frontend entry module.
- Split the Contracts page and contract data shapes out of the large frontend entry module.
- Split the Corporations page and corporation sync data shapes out of the large frontend entry module.
- Extracted the shared frontend API client and inventory classification/types helpers out of the large frontend entry module.
- Added SDE-backed category and subtype filters for Assets and Blueprint Library views, including ship hull classes, ammunition/charge groups, rig groups, and capital-construction blueprint chain filtering.
- Added a Missing BPOs pane at the bottom of the Blueprint Library, grouped by product category from the SDE manufacturing catalog.
- Added fitting ammo/script groups so multiple launchers, turrets, or scripted modules can share charge assignment from one group control.
- Added reusable pilot security-status badges for character cards, local threat pilots, route killmail rows, and jump-planner killmail rows.
- Added a Skills-page sync-all action that queues backend skill refreshes for every eligible character, skips opted-out characters, and shows progress with the queue badge.
- Added prompted prerequisite bootstrapping to the Windows and Linux installer scripts for Git, WSL2, Docker Desktop, Docker Engine, and Docker Compose support.

### Fixed

- Protected committed Exchange claims and active auction bids from destructive stock, package-content, and auction-price edits while preserving each transaction's recorded price.
- Corrected Exchange totals and appraisal comparisons to follow the stock still available after partial sales.
- Made character hover cards persist until closed with the new X button or Escape so zKill links and card actions remain reachable.
- Widened the character picker pane so persistent character hover cards show their close button without horizontal scrolling.
- Raised Skills-page character hover cards above neighboring skill profile rows so persistent character summaries stay readable while open.
- Restored character dossier blueprint-product fallback logic so character pages no longer 500 when loading visible characters.
- Converted undecryptable ESI refresh tokens into a clear reauthorization-needed sync error instead of a 500 during asset sync.
- Backfilled blueprint product classification from SDE industry activities so blueprint category/subtype filters populate correctly, including Drones/Fighters.
- Kept final capital, freighter, and jump freighter hull BPOs out of the Capital construction blueprint filter while retaining supporting chain inputs/components.
- Split RAM and reaction formulas into their own blueprint filter categories and kept them out of capital-construction-only blueprint views.
- Excluded invention-produced Tech II blueprint copies from the Missing BPOs catalog so copy-only blueprints are not listed as missing originals.
- Applied strategic cruiser subsystem slot/resource dogma before fitting simulation readiness checks so T3C CPU, powergrid, slot capacities, probe launcher CPU, covert cloak CPU, and medium weapon required-skill fitting reductions are not evaluated from bare hull/module values only.
- Stored ESI character security status during public character imports and SSO sync so pilot identity surfaces can display current security information when available.

### Changed

- Renamed Capital Jump Plotter to Jump Capable Ship Plotter and added Black Ops battleships to the jump-capable ship list.
- Reorganized the sidebar navigation into overview/navigation, character functions, inventory and industry tools, and account/admin groups.
- Tuned the frontend typography hierarchy to reduce over-bold repeated labels, table values, filter chips, badges, and utility buttons so dense operational pages are easier to scan.
- Replaced the Overview Blueprint Library panel with a lightweight blueprint preview so dashboard loads do not initialize the full blueprint tooling or Missing BPO pane.
- Bumped the visible app and package version to 0.1.6-beta.

## [0.1.5-beta] - 2026-07-08

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added a Host account role above Admin for installation ownership and host-only database maintenance; existing installations promote the oldest active administrator during migration.
- Added Settings controls to inspect and export portable database backups, transactionally restore matching EQM backups, and irreversibly clear all stored data while retaining the signed-in host account and schema.

- Added a Prefer Safer Route option to Route Checker so gate routes can favor highsec travel even when the route becomes longer.
- Added Route Checker avoid-list controls matching the Capital Jump Plotter flow, including per-system avoid buttons and a clearable avoid list.

### Changed

- Route Checker and Gatechecker now pass safer-route and avoid-system preferences through the same backend route planner, keeping navigation behavior consistent across route tools.
## [0.1.4-beta] - 2026-07-06

### Changed

- Bumped the visible app, README, Android wrapper, backend API, and ESI client user-agent versions for the latest beta polish pass.
## [0.1.3-beta] - 2026-07-05

### Added

- Added concise desktop-only blueprint hover cards throughout Blueprint Library, overview—including blueprint rows in Recent Assets—item context, research queues/projects, recipes, missing-BPO references, and blueprint analytics. Owned instances show ME/TE, type, runs, owner, location, and current ESI industry-job details; definition-only references are identified without fabricating instance data.

- Added owner editing for Corporate Exchange listings, including restocking, available-stock adjustments, per-package fixed pricing, pre-bid auction pricing, visibility, expiration, handoff details, and unlocked package contents.
- Added viewer-triggered five-hub appraisals and an EVE Mail recipient-copy action to account-free public Exchange listing pages.
- Added a Host account role above Admin for installation ownership and host-only database maintenance; existing installations promote the oldest active administrator during migration.
- Added Settings controls to inspect and export portable database backups, transactionally restore matching EQM backups, and irreversibly clear all stored data while retaining the signed-in host account and schema.

- Added cross-section context links: fittings now show owned hull/modules/cargo/drones and can price missing or full fits; market appraisal lines show owned quantities with asset/fitting jumps; assets can jump to pricing or fittings; recipes and blueprints show owned outputs/material coverage with market handoffs.
- Added the Market Appraisal module for Janice-style pasted item lists with flexible quantity parsing, multi-hub buy/sell/split comparisons, Dudreda support, and unmatched-item warnings.
- Added market usability signals: best instant-sale highlighting, cheapest acquisition highlighting, best split estimate highlighting, order-depth health badges, and top buy-here/sell-there margin hints.
- Added Contracts support for syncing current character contracts and eligible corporation contracts, with status filtering and sortable contract headers.
- Added fitting clipboard import so EFT-style fits can be pasted into EQM as editable draft fittings.
- Added fitting editor improvements: drag/drop part picker, module removal, charge/script assignment for valid fitted modules, cleaner cargo/drone/fighter rows, cargo hold display, and EVE-style copy/export behavior.
- Added deeper fitting simulation surfaces for readiness, resources, offense, tank, capacitor, movement, module state cycling, hot/overheated module states, charge-aware weapon estimates, and fitting-derived skill plan copy text.
- Added Capital Jump Plotter refinements: capital ship selection, NPC-station-only routing text, green-station filtering, industrial/all-kill selection, station/cyno guidance display, route avoid-list controls, and per-waypoint observed activity intel from cached hourly ESI jump observations.

### Changed

- Renamed the character standing sync area to Character Contacts Sync to match the actual writable ESI mechanic.
- Kept market appraisal freight-cost estimates out of the first implementation because player hauling, Red Frog Freight, PushX, and private logistics pricing need a more explicit model.
- Improved public-facing README documentation and screenshot ordering for tester onboarding.

### Fixed

- Protected committed Exchange claims and active auction bids from destructive stock, package-content, and auction-price edits while preserving each transaction's recorded price.
- Corrected Exchange totals and appraisal comparisons to follow the stock still available after partial sales.
- Market appraisal opportunity cards now only show profitable station-to-station trades; no-profit appraisals show a neutral no-current-profit badge instead of a negative trade suggestion.
- Corporation sync flows now continue past corporations where the linked character lacks the required corporation roles instead of stopping the whole batch.
- Improved station display plumbing for jump planning so NPC station names can be shown separately from station type/cyno-risk guidance when SDE data is available.

## [0.1.2-beta] - 2026-07-05

### Baseline

- First tracked beta baseline for the public-testing README badge and in-app version badge.
- Included account login, EVE SSO linking, asset and corporation syncs, blueprint/SDE import, analytics foundations, navigation tooling, local threat scanning, permissions, audit visibility, messaging, Android wrapper support, and initial fitting tools.
