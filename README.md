<p align="center">
  <img src="static/eqm-logo.png" alt="EVE Quartermaster" width="900">
</p>

<p align="center">
  <a href="https://github.com/n00bgames/eve-quartermaster"><img alt="Project" src="https://img.shields.io/badge/project-eve--quartermaster-e8b84d?style=for-the-badge"></a>
  <img alt="Version" src="https://img.shields.io/badge/version-2.8.14-4fb3c7?style=for-the-badge">
  <img alt="License" src="https://img.shields.io/badge/license-AGPL--3.0--or--later-70c894?style=for-the-badge">
</p>

<p align="center">
  <img alt="Backend" src="https://img.shields.io/badge/backend-FastAPI-009688?style=flat-square">
  <img alt="Frontend" src="https://img.shields.io/badge/frontend-React%20%2B%20Vite-646cff?style=flat-square">
  <img alt="Database" src="https://img.shields.io/badge/database-PostgreSQL-4169e1?style=flat-square">
  <img alt="Runtime" src="https://img.shields.io/badge/runtime-Docker%20Compose-2496ed?style=flat-square">
  <img alt="EVE ESI" src="https://img.shields.io/badge/EVE-ESI%20SSO-c23b22?style=flat-square">
  <img alt="Android" src="https://img.shields.io/badge/android-WebView%20APK-3ddc84?style=flat-square">
</p>

# EVE Quartermaster

## Ship orders · Quote revisions and receipts

Keep the quoted material list when your hangar changes, compare prices before sharing and attach receipts for purchases outside the estimate.

![Reviewing a plan change without losing purchased inputs](static/ss/v2.8.14/quote-materials.png)

[Ship order guide](docs/ship-orders.md) · [Receipt screenshots](docs/screenshots.md) · [Release notes](docs/releases/v2.8.14.md)

## Yearly Wrap · Share image (2.8.12)

Open **Analytics → Yearly Wrap → Share image** and pick the figures you want to post. Preview your account or a single pilot, then download the PNG or copy it into Discord. Pilot names are off by default.

![Yearly Wrap image editor with synthetic stats](static/ss/v2.8.12/wrap-editor.png)

[Example PNG and mobile view](docs/screenshots.md) · [Release notes](docs/releases/v2.8.12.md)

## Analytics · Yearly Wrap (2.8.11)

Open **Analytics → Yearly Wrap** to compare ship kills and losses by UTC year for your own account or one pilot. Switch between full killmail value, destroyed ISK and ship counts. Select a month for exact figures or open **All stats** for wallet activity, training, industry and more.

![Yearly Wrap with synthetic account data](static/ss/v2.8.11/yearly-account.png)

[Pilot comparison and mobile preview](docs/screenshots.md) · [Release notes](docs/releases/v2.8.11.md)

## Industry · Revise a quote after purchases (2.8.10)

Choose **Update customer estimate** to revise a quote without deleting purchases or screenshots. The existing tracking link compares actual costs with the revised quote. Purchased items that appear in hangar stock count once. Use **Save draft** to keep changes private.

![Revising a ship estimate with confirmed purchases](static/ss/v2.8.10/revision-builder.png)

[More screenshots](docs/screenshots.md) · [Ship order guide](docs/ship-orders.md) · [Release notes](docs/releases/v2.8.10.md)

## Industry · Ship invoice pricing (2.8.9)

Compare acquisition costs, market prices and customer charges on the same invoice. Pull an ESI appraisal to fill charges, then override individual prices. The customer link shows the discount or overcharge on each quoted item.

![Ship invoice with a plate discount and a Tritanium overcharge](static/ss/v2.8.9/pricing-customer.png)

[More screenshots](docs/screenshots.md) · [Ship order guide](docs/ship-orders.md) · [Release notes](docs/releases/v2.8.9.md)

## Industry · Purchase records and actual costs (2.8.8)

Compare a ship estimate with confirmed purchases on the existing customer link. Attach a cropped wallet screenshot, review the suggested rows and see how much the finished order cost, including stock and fees.

![Customer comparison of actual costs with the ship estimate](static/ss/v2.8.8/purchase-customer.png)

[More screenshots](docs/screenshots.md) · [Ship order guide](docs/ship-orders.md) · [Release notes](docs/releases/v2.8.8.md)

## Industry · Stock on ship invoices (2.8.7)

See which minerals and components came from stock and which still need purchasing. Both sections show quantities and ISK subtotals on the builder and customer invoices.

![Customer invoice with on-hand stock and purchases](static/ss/v2.8.7/stock-customer.png)

[More screenshots](docs/screenshots.md) · [Ship order guide](docs/ship-orders.md) · [Release notes](docs/releases/v2.8.7.md)

## Industry · Individual ships and invoices (2.8.6)

Split a multi-ship order into individual builds with their own BPCs and progress. Pull market appraisals, review materials per ship, and add BPC packs or labor. Share a fixed invoice on the existing customer link.

![Customer invoice with materials per hull and order charges](static/ss/v2.8.6/invoice-customer.png)

[Builder and customer previews](docs/screenshots.md) · [Ship order guide](docs/ship-orders.md) · [Release notes](docs/releases/v2.8.6.md)

## Industry · Component checklists (2.8.5)

Check off the inputs for a saved hull job and show completion times on its existing customer link. [Guide](docs/ship-orders.md) · [Screenshots](docs/screenshots.md)

![Customer view of a partially completed hull checklist](static/ss/v2.8.5/checklist-customer.png)

## Industry · Selected jobs on customer links (2.8.4)

Choose which synced builds a customer can follow on their existing ship order link. [Guide](docs/ship-orders.md) · [Screenshots](docs/screenshots.md)

![A ship order with two selected jobs](static/ss/v2.8.4/linked-jobs.png)

## Industry · Ship jobs and customer tracking (2.8.3)

Save a plan to create a private job. Give your customer a read-only progress link for that order and revoke it whenever needed. [Guide](docs/ship-orders.md) · [Screenshots](docs/screenshots.md)

![Customer progress for a synthetic order](static/ss/v2.8.3/tracking.png)

## Industry · Order a Ship (2.8.2)

Accept coalition requests through a public link. Set priorities in a private queue, plan per-copy ME and TE and resolve missing recipes by searching the SDE or pasting material names. [Order guide](docs/ship-orders.md) · [Screenshots](docs/screenshots.md#order-a-ship--282)

![Synthetic ship orders ranked by priority](static/ss/v2.8.2/queue.png)

## Shared Inventory · 2.8.1

Under **Inventory & Industry → Shared Inventory**, give another EQM account read-only access to up to ten personal hangar cans and an optional Ships tab. Choose the ship classes to hide, preview the result and revoke access at any time. Stock follows the pilot’s normal asset sync.

[Setup and sharing guide](docs/shared-inventory.md) · [All previews](docs/screenshots.md#shared-inventory--281)

![Shared Inventory with fictional accounts and stock](static/ss/v2.8.1/inventory.png)

**Intel organization names (2.7):** repair missing corporation/alliance names in dossiers, history, associations and API/EQMBot/PDF reports; names lead identity cards while IDs remain available. [Coverage and behavior](docs/releases/v2.7.0.md). Included in 2.7.0.

![Organization names — actual components with synthetic API data](static/ss/v2.7.0/intel-organization-names/organization-names-desktop.png)

[Privacy Policy](https://eqm.easyduneadmin.app/privacy-policy.html) · [Terms of Service](https://eqm.easyduneadmin.app/terms-of-service.html) · [Repository policy](PRIVACY.md)

**EVE is Excel in a flight suit.**

EVE Quartermaster is a containerized, database-first EVE Online quartermaster and alliance operations tool. It tracks characters, corporations, assets, blueprints, recipes, skills, standings/contact sync, wallet snapshots, permissions, audit events, and long-term analytics from EVE ESI plus imported SDE data.

**Fleet Intelligence is in development. Use it only as an intelligence signal.** · [Release notes](docs/releases/v2.8.0.md) · [Fleet intelligence guide](docs/fleet-intelligence.md)

Run a corporation or alliance Intel Report to compare 180, 90, 60 and 30 days of public combat. Review common ship combinations, changes in lead hulls, engagement locations, capital appearances and structure kills. Open individual timelines to inspect the supporting evidence. EQMBot includes the assessment in the PDF and JSON attached to `/eqm intel` replies.

![Fleet intelligence overview with a fictional alliance](static/ss/v2.8.0/overview.png)

![Recurring ship combinations in synthetic engagements](static/ss/v2.8.0/compositions.png)

The current version is **v2.8.14**. [Release notes](docs/releases/v2.8.14.md) · [Changelog](CHANGELOG.md) · [Android APK 2.8.14 / build 81](https://github.com/n00bgames/eve-quartermaster/releases/download/v2.8.14/EQM.apk) · [Windows Commander beta.5](https://github.com/n00bgames/eve-quartermaster/releases/download/v2.8.13/EQMCom-0.1.0-beta.5-win-x64.zip). The fitting module remains in development.

### Moon mining rates

Track active and session m³/s for each pilot, then expand the ore breakdown to compare individual yields with fleet totals. [Calculation details](docs/releases/v2.8.13.md)

![Mining rates in the EQM dashboard](static/ss/v2.8.13/ore-rates.png)

### Fleet dashboard

Run two pilot recorders alongside Moon mining in one Commander window. Pair the PC in EQMCom, monitor the fleet from a tablet and review saved resource profiles. [Setup](EQMCom/README.md#fleet-dashboard) · [Gallery](docs/screenshots.md)

![Fleet dashboard with eight simulated clients](static/ss/v2.8.13/mining-tablet.png)

### Ships

Select a linked pilot and browse hulls by facility. Adjust the percentage of Jita Sell, Split or Buy and prepare a Corporate Exchange draft with the seller, location and quantities filled in. [Ships guide](docs/ships.md)

![Ships and Exchange draft with synthetic prices](static/ss/v2.7.13/ships.png)

### General database importer

Open **EQMCom → Import** to preview observation files, combat and hauling recordings, mining summaries and client resources. Verify pilot IDs before saving private sightings. [Supported formats and destinations](docs/report-import.md)

![General database importer with fictional reports](static/ss/v2.7.13/database-import.png)

### EQMCom · Client resources

Compare EVE client memory across focus changes. Open a local Commander recording or follow it in a compatible desktop browser. [Sampling guide](EQMCom/README.md#client-resources)

![EQMCom resource dashboard with simulated readings](static/ss/v2.7.13/eqmcom-resources.png)

### Moon mining in Windows Commander

Commander calls the pilot by name when a laser yield is more than five seconds overdue. It stays quiet when multiple pilots are late and waits for both lasers to resume before calling that pilot again.

![Moon mining and voice alerts with six synthetic pilots](static/ss/v2.7.13/moon-mining.png)

### Manufacturing · Market purchases and job PDFs

Paste multiple wallet transaction screenshots into **Manufacturing → Market purchases**. Review the recognized rows, check weighted average prices and add purchases to Build Inputs. Export TXT or PDF reports and download a PDF for a saved job or the latest 100 ledger entries. [Release notes](docs/releases/v2.7.12.md)

![Synthetic purchase costs](static/ss/v2.7.12/import.png)

### Manufacturing · Blueprint calculator

Search the local SDE and choose up to five stations, personal hangars, corporation divisions or containers. Set ME per blueprint, choose which components to build, buy or exclude, and copy your pickup lists and EVE multibuy. [Planning assumptions and mobile preview](docs/screenshots.md)

![Blueprint calculator using synthetic inventory](static/ss/v2.7.11/planner/planner.png)

[EQM Commander for Windows](https://github.com/n00bgames/eve-quartermaster/releases/download/v2.8.13/EQMCom-0.1.0-beta.5-win-x64.zip) is **untested beta software**. Open **Pilot names** to choose local callsigns and preview pronunciations. EQM still pairs with the original character name. [Setup, privacy and build instructions](EQMCom/README.md) · [More screenshots](docs/screenshots.md)

![Commander pilot names](static/ss/v2.7.10/pilot-names.png)

### Commander · Combat history

Compare damage contributions across your own linked characters, ships and systems in **My Journey**. [Setup and import guide](EQMCom/README.md#combat-history) · [Release notes](docs/releases/v2.7.12.md)

![Combat history using synthetic recordings](static/ss/v2.7.12/commander/history.png)

**Hauling** adds a trip log to Commander. Enable **Include hauling** when pairing or import a recording to compare jumps and undock-to-dock times in My Journey, even on runs with no combat. [Setup and timing rules](EQMCom/README.md#hauling)

![Saved trip details in My Journey](static/ss/v2.7.12/commander/trips.png)

![Hauling in the Windows recorder](static/ss/v2.7.12/commander/hauling.png)

Choose how long a pairing code lasts and optionally remember a pilot on this PC for up to 30 days. [Preview pairing controls](static/ss/v2.7.12/commander/pairing.png) · [Mobile preview](static/ss/v2.7.12/commander/pairing-mobile.png)

![Private combat totals with synthetic pilot data](static/ss/v2.7.9/live-desktop.png)

**Route activity (2.6.4):** gate and jump commands show per-system three-reported-hour jumps/kills and the latest three known public killmails, with full TXT + JSON attachments and explicit partial-history labels. [Coverage/scopes](docs/releases/v2.6.4.md). Released in 2.6.4.

![Route activity — actual formatter, synthetic development capture](static/ss/v2.6.4/route-activity/route-activity.png)

**Planet Resources (v2.6):** actual Planetary Industry page with synthetic survey data.

![Planet Resources](static/ss/v2.6.0/pi-resources/planet-resources-desktop.png)


**Jump routing (2.6.3):** full system chain/per-leg replies, complete text itineraries and five docking/cyno routing choices, including explicitly scoped private Keepstar routes. [Implementation notes](docs/releases/v2.6.3.md).

![Jump formatter — synthetic development capture](static/ss/v2.6.3/jump-routing-preview/jump-reply.png)

**API reports (2.6.2):** readable Intel, D-Scan and Local Scan PDF attachments, scoped automatic Intel refresh and public membership/activity/associate evidence. [Implementation preview](docs/releases/v2.6.2.md).

![Scoped Intel report — synthetic implementation capture](static/ss/v2.6.2/api-report-preview/intel-1.png)

**Watch management (2.6.2):** separate saved-watch management, full form reset after successful saves and inline validation. Multiple corporation watches remain independent. [Preview notes](docs/releases/v2.6.2.md).

![Watch management — synthetic implementation capture](static/ss/v2.6.2/watch-management-preview/watch-management-desktop.png)

**Scoped API keys and EQMBot (2.6.1).** Thirteen API scopes, sixteen Discord commands, role/channel policies, private owner pairing and public market/corporation watches. Configure your Discord application and server policies to activate the bot. [API contract](docs/integrations-v1.md) · [OpenAPI specification](https://eqm.easyduneadmin.app/integrations-openapi.json) · [EQMBot setup/commands](docs/eqmbot.md).

![EQMBot settings — synthetic development preview](static/ss/v2.6.1/eqmbot-preview/eqmbot-application-desktop.png)

![Scoped API key manager — synthetic development preview](static/ss/v2.6.1/scoped-api-keys-preview/integration-keys-desktop.png)

**Market Orders (v2.5.2):** actual interface with synthetic demo data.

![Market Orders](static/ss/v2.5.2/market-orders/market-orders-desktop.png)

**Manufacturing draft duplication (v2.5.1):** actual interface with synthetic records.

![Duplicate manufacturing draft](static/ss/v2.5.1/manufacturing-duplicate/duplicate-desktop.png)

**SP History (v2.5):** actual interface with synthetic records.

![Skill Point History](static/ss/v2.5.0/skill-point-history/history-desktop.png)

**Host ship ownership (v2.4.10):** actual UI with synthetic records.

![Host ship ownership overview](static/ss/v2.4.10/ship-ownership/ownership-desktop.png)


**HyperNet planning from history (v2.4.9):** actual synthetic UI capture.

![HyperNet prefilled offer planning](static/ss/v2.4.9/hypernet-prefill/history-desktop.png)


**Notifications and moon-drill planning (v2.4.8):** [Notification setup](docs/notification-delivery.md) · [Moon scheduling](docs/moon-drill-scheduling.md). Actual synthetic feature previews:

![Notifications and undocked rules](static/ss/v2.4.8/notifications/notifications-desktop.png)

![Moon-drill calendar plans](static/ss/v2.4.8/notifications/moon-scheduling-desktop.png)


**Optimal Attribute Remapper (v2.4.7):** Analyze a pilot’s remaining queue, compare all 2,885 legal remaps, view +0 through +5 implant scenarios, and simulate a cerebral accelerator with its actual expiry. [Guide](docs/attribute-remapper.md) · [Release notes](docs/releases/v2.4.7.md) · [Gallery/provenance](docs/screenshots.md#optimal-attribute-remapper). Included in this release and Android build 39.

[![Optimal Attribute Remapper — actual synthetic v2.4.7 capture](static/ss/v2.4.7/attribute-remapper/attribute-remapper-desktop.png)](static/ss/v2.4.7/attribute-remapper/attribute-remapper-desktop.png)

**CCP HTTP SDE import (v2.4.2):** Choose **CCP SDE API (JSONL)** in Settings and queue a full fetch/import. YAML ZIP remains the default/fallback. [Guide](docs/sde-maintenance.md#ccp-http-sde-source-v242).

![HTTP SDE source and pinned release receipt — synthetic v2.4.2 preview](static/ss/v2.4.2/http-sde-desktop.png)

**Ore Split Calculator (v2.4.2):** Paste ore names and quantities in Mining Ledger, type a percentage or move the slider, and use 5/10/15/20/25/50% presets. Copy whole-unit cuts or remainders. Included in v2.4.2. [Guide](docs/ore-split-calculator.md) · [v2.4.2 release notes](docs/releases/v2.4.2.md).

**Mining Ledger day drill-down (v2.4.4 follow-up):** Click a daily bar to view hourly record-time buckets and that day's totals, analytics, ledger rows and reports. Return to the prior date range in one click. ESI daily totals stay explicitly untimed; hourly bars use imported timestamps, not measured mining rates. [Guide](docs/mining-report.md#day-drill-down-v244-follow-up) · [Gallery and provenance](docs/screenshots.md#mining-ledger-day-drill-down). Actual UI with synthetic data; screenshots retain their pre-rollout development provenance.

[![Mining Ledger hourly drill-down — synthetic pre-rollout preview](static/ss/v2.4.4/mining-hourly-drilldown.png)](static/ss/v2.4.4/mining-hourly-drilldown.png)

![Ore Split Calculator — synthetic development preview, released in v2.4.2](static/ss/v2.4.1/ore-split-desktop.png)

**Local universe data:** PI Scout and static object/type lookups use imported SDE data; unknown star positions stay unavailable. Apply migration `0111_local_universe`, then run a full SDE import. [Operator guide and validation](docs/local-universe.md).

![Local universe data — actual synthetic v2.4.1 development preview](static/ss/v2.4.1/local-universe-desktop.png)

**Dark Mode and consistent palettes:** A seventh interface brings Command Desk's layout to near-black surfaces with soft gray text and muted blue links. Blueprint and related popovers, dialogs and table labels now follow light/dark palettes. [Guide](docs/dark-mode-and-palette.md).

![Dark Mode — actual synthetic v2.4.0 development preview](static/ss/v2.4.0/dark-mode-desktop.png)

[Compare all seven interfaces and eleven built-in palettes](docs/screenshots.md#theme-gallery-for-v240).

**Four space interfaces:** Orbital Ring, Imperial Archive, Void Cartography and Frontier Terminal add distinct navigation, panel shapes, page pictograms and palettes. Frontier includes a hamburger drawer with vertical dropdowns and Profile/Administration sections. Choose them under Appearance. [Guide and previews](docs/space-interfaces.md).

![Four space interfaces — actual synthetic v2.4.0 development preview](static/ss/v2.4.0/space-interface-picker.png)

**Blueprint tech filters:** Narrow owned blueprints to **T2** or **T3**, then **Ships** or **Modules / subsystems**. Combine with owner, BPO/BPC, subtype and search; filtered CSV/JSON exports follow the selection. [Guide](docs/blueprint-tech-filters.md).

![Blueprint tech filters — actual synthetic v2.4.0 development preview](static/ss/v2.4.0/blueprint-tech-filters-desktop.png)

**PI facilities export:** Download installed buildings, recipes, extractor programs and routes as CSV or JSON, filtered by pilot/group, system and planet type. Includes empty and unconfigured facilities. [Guide](docs/pi-facilities-export.md).

![PI facilities export — actual synthetic v2.4.0 development preview](static/ss/v2.4.0/pi-facilities-desktop.png)

> **Fitting Manager / Simulator: Non-Authoritative. For Informational Use Only.** Still in development and not PYFA-complete. Full feature and calculation parity with PYFA is not claimed; verify consequential fitting decisions against PYFA and the EVE client.

See [CHANGELOG.md](CHANGELOG.md) for version-by-version release notes. Application Update now checks checkout permissions before merging; see [ownership repair and helper rollout](docs/application-updates.md#checkout-permissions).

**My Fleet (v2.4.3):** Navigation’s Journey module can show every enabled tracked pilot on one private map and replay the next pilot movement in timestamp order. Export the fleet with the existing segmented 1080p GIF/MP4 mechanics, optionally add original space ambience, and join compatible saved MP4 parts directly to disk. [Guide](docs/my-fleet.md) · [Version notes](docs/releases/v2.4.3.md). Included in v2.4.3; the screenshot below retains its original development-capture provenance.

![My Fleet — synthetic unreleased desktop preview](static/ss/v2.4.2/my-fleet-desktop.png)

**Hull and fleet insights (v2.4.3):** Analyze all owned, currently tracked or explicitly selected pilots by hull, system and imported combat. Export complete private rankings, or save a private filtered aggregate preview and explicitly publish it with hull/class exclusions, optional names, expiration and revocation. Requires matching backend/frontend and migration **0112_journey_analytics_views**. [Guide and privacy boundaries](docs/journey-insights.md).

![Private Journey hull and fleet insights — synthetic implementation capture](static/ss/v2.4.2/journey-insights-desktop.png)



**Jump fatigue calculator (v2.4.6)** inside Navigation's jump plotter. Plan blue/red timers, ship reductions, UTC jump schedules and extra waits using the plotted route; inputs survive alternate-cyno replots. Manual estimates, with no new ESI scope. [Guide](docs/jump-fatigue.md) · [Release notes](docs/releases/v2.4.6.md).

![Jump Fatigue calculator — actual synthetic v2.4.6 capture](static/ss/v2.4.6/jump-fatigue/jump-fatigue-desktop.png)

## Install Time

**Planning estimates, not benchmark guarantees:**

- Allow about **15–30 minutes with Docker already working**, or **30–60+ minutes for a fresh setup**.
- Hardware, downloads, prerequisite restarts, SDE import, initial syncs, and public-server configuration can take longer.
- Difficulty is approachable for someone comfortable following a terminal guide, and moderate if Docker/SSO are new to you.
- Semi-automated Windows/Linux scripts check prerequisites, prepare local configuration/secrets, and build/start containers. You still create the CCP Developer application, configure callbacks, fetch/import the SDE, and link characters. Public hosting also needs HTTPS/reverse-proxy configuration.

**[Go to installation](#install)**

## Current Capabilities

- Account login, first-admin bootstrap, role management, one-time invite links, and per-section permissions.
- EVE SSO linking for characters, with linked-character ownership, unlinking, scope checks, and privacy controls.
- Character asset, wallet, skill, fittings, contracts, and standings sync, plus corporation asset, blueprint, and wallet-division sync. Character dossiers show both unmodified base standings and effective standings calculated from active Diplomacy, Connections, or Criminal Connections levels; Social is identified separately as affecting future gains rather than the current value.
- Asset ledger with sortable columns, fast dropdown filters, partial search, click-to-filter cells, CSV export, and Janice-friendly copy output.
- Blueprint and recipe views powered by SDE import, with BPO/BPC filters, ME/TE badges, owner filters, sortable blueprint lists, and recipe detail modals.
- Corporation page with enrolled corporations, CEO/member metadata where available, sync status, wallet divisions, and eligible sync characters.
- Roster page for corporation-grouped character display.
- Contact/standing propagation tools using writable ESI character contacts.
- Notifications, private messages, and admin audit log for sync transparency.
- Historical analytics foundation with scope-aware, hourly-coalesced snapshot runs, selectable full or change-only retention, metric metadata/versioning, organic-versus-coverage change composition, baseline-aware deltas, honest range coverage, exports, composable widgets, and host-controlled legacy-history compaction.
- ESI-backed Research Projects queue for manufacturing, material/time efficiency, copying, and invention work, with retained installer history and Analytics attribution.
- Planetary Industry workspace with queued per-character ESI sync, colony layouts, extractor program projections, routed factory warnings, storage totals, character/system/planet filters, and historical P0-P4 production analytics with per-commodity pilot rankings.
- PI operation planning with ESI order-depth pricing, pilot/colony constraints, private scenarios, recipe graphs, scouting, build/shopping exports, and native template previews requiring in-game validation. See [the planner guide](docs/pi-operation-planner.md).
- PI supply reports with bright-green surpluses, selected corporate station/Upwell hangar inventory (including nested containers), corporation asset sync, and individual/bulk calculator imports. The Rust-backed Production Calculator expands feedstock tiers into full production chains and shows overlapping, per-tier and per-product timing. [PI workflow and limits](docs/pi-supply-and-production.md).
- PI character groups: My Characters Only by default, verified My Corp Pilots for authorized directors, and All Characters for admins/hosts. Access is enforced server-side.
- Character Skills CSV/JSON exports include visible profiles and queues; EVE UTC and local clocks appear in the top bar.
- Configurable Recruiting workspace with a public corporation page, applicant accounts, limited-scope EVE verification, recruiter review queues, interviews, audited decisions, and capability-based staff access.
- Calendar and Events workspace with month and upcoming views, local/EVE time presentation, RSVPs, multi-character fleet registration, doctrine and role planning, manager-only composition, post-event attendance, walk-in recording, and participation analytics.
- [Fleet Assignments](docs/fleet-assignments.md) with composition presets, pasted rosters, fitting snapshots, multi-select drag-and-drop planning, and authenticated personal assignment links.
- Doctrine Management with operator-configurable priority fields, canonical fittings, optional readiness plans, historical fit snapshots, and safe archival.
- Skill Plans integrated into Character Skills, including editable SDE-dogma-derived minimum requirements, recursive prerequisites, per-item provenance, deduplication, ordering, and character progress.
- Ship Replacement Program instances with generated intake links, EQM character ownership checks, doctrine or general fittings, exact timezone-aware loss recording, immutable historical snapshots, append-only review history, precise valuation/reimbursement fields, and permission-filtered analytics and CSV exports.
- [Quartermaster role](docs/quartermaster-role.md) with view-only blueprint holdings, running industry jobs, and planetary infrastructure across authenticated characters and authorized linked corporations.
- **Structures** supports opt-in Calendar fuel/reinforcement timers with custom reminder lead times, eligible-role EQM inbox notices and flashing banners (Officer+ event managers; migration 0110). It also includes private manual POS records with fuel estimates and a **Reinforced mode** checkbox that counts down strontium, plus owned Upwell structures and POS towers with ESI status, services, timers and fuel. Manual tracking requires only EQM Structures permission and migration 0107; ESI uses your own corporation character and the required EVE roles/scopes, with POS fuel/settings on demand. [Coverage, authorization and freshness](docs/structures.md). **Unreleased development feature.**
- **Local Scan character notes:** add one Public or Private note to every resolved pilot, retain it across future scans, and search note text for all matching character/dossier links. Public notes are shared only with signed-in EQM intel users; private notes are author-only. Excluded from public scan links/PDFs. [Guide](docs/local-scan-character-notes.md). **Unreleased; requires migration 0106 and matching backend/frontend rollout.**
- [Intel Reports](docs/intel-report-builder.md) for systems, characters, corporations and alliances: activity hours, common hulls, active systems, recent zKill pulls, separate internal sightings, hourly ESI system charts and revocable public/private snapshots. Saved dossiers retain priority flags, staff notes, combat evidence and viewer-authorized ESI enrichment. **Unreleased; requires migration 0109 and matching backend/frontend rollout.**
- Killboard discovery through zKillboard with canonical ESI killmail storage, resumable incremental sync, direct source links, and historical kill/loss, ISK, hull, geography, participation, opponent, streak, and wingmate analytics.
- Dynamic Battle Reports for a selected tracked pilot, with browsable retained engagement history, deterministic grouping, illustrated pilot/corporation/alliance/ship identity, team summaries, timeline, damage, SDE-resolved hull classes, clickable pilot zKill links, and revocable public snapshot links.
- Private HyperNet analytics with per-character opt-in (disabled by default), account controls, buying/selling and ship/item breakdowns, and All-Time reporting. See [private analytics](docs/hypernet-private-analytics.md).
- Reversible HyperNet account and character pauses block new EQM bids/offers while retaining history, corrections, outcome updates, and opted-in analytics. See [pause controls](docs/hypernet-pause.md).
- Manual-first HyperNet Tracker with seller-offer economics, buyer-side node purchases, won/lost reconciliation, probability-versus-results analytics, seller-seeded node risk, organic progress history, and combined lifetime performance.
- Persistent Mining Ledger with per-character ESI history, detailed residue-aware imports, named mining operations, production/value graphs, and honest residue-measured efficiency rankings.
- Private Bounty Analytics with retained NPC payout ticks, net/gross/corporate-tax reconciliation, pilot leaderboards, time grouping, historical corporation context, evidence drilldowns, and CSV export.
- Mining Op Settlement workflow with saved-operation or date-range sourcing, actual refined-output entry, hub price snapshots, operation reserves, expenses, support-role compensation, weighted shares, reconciled ISK payouts, editable drafts, and immutable finalized history.
- **System Distances & Warp Time** at the bottom of Navigation: search for a system, choose a starting object and destination, and compare AU distances across gates, NPC stations, accessible Upwell structures, planets, moons and belts. Enter warp speed and align time for a rough reference of `distance ÷ speed + align time`; acceleration and deceleration are excluded. [Data coverage and setup](docs/system-distances.md).
- **New Eden Atlas:** searchable star map with security, hourly activity, stations and agents; **Missions & LP** offers agent discovery, route handoff, mission-reference links, private pilot LP balances, and searchable rewards. [Setup, sources and limitations](docs/navigation-atlas.md).
- Navigation suite with SDE-backed route planning, gatecheck summaries, operational starmap rendering, security-status color coding, and last-hour jump, ship-kill, and pod-kill traffic on every route system.
- Hauling intelligence widgets for industrial kill heat, PvP system intel, smartbomb indicators, and Local Threat analysis with background queue progress for large systems.
- Jump Capable Ship Plotter with automatic routing through ordered, required cyno waypoints, JDC/JFC fuel math, mapped alternate jump points, explicit station-risk warnings, nearby operational map context, and kill/activity intel per jump.
- Sideloadable Android WebView wrapper build script that outputs `EQM.apk`.

## Route tools and maps — v2.4.0 development preview

In the default **Navigation** layout, **Route Checker** and **Jump Capable Ship Plotter** sit above **My Journey** and **New Eden Atlas**. Each panel can be collapsed from its header. [Desktop preview](static/ss/v2.4.0/navigation-panels-collapsed.png) · [Mobile preview](static/ss/v2.4.0/navigation-panels-mobile.png)

## Shareable Intel Reports — v2.4.0 development preview

Run a report on a system, pilot, corporation or alliance. Inspect common combat hulls, active systems, UTC activity and recent killmails, or explicitly pull recent zKill evidence. System reports also show separate internal sightings and available hourly ESI jumps/deaths/NPC totals. Save privately or create an expiring public combat snapshot that can be revoked. Notes, priority flags, scan/manual observations and private ESI stay out of shares. [Workflow, source coverage and rollout](docs/intel-report-builder.md).

![System hourly activity charts with synthetic data](static/ss/v2.4.0/intel-reports-system-charts.png)

![Anonymous public combat snapshot with synthetic data](static/ss/v2.4.0/intel-reports-public.png)

## Intel subject browser — development preview

Browse collapsed **Alliance → Corporation → Pilots** branches, open entity summaries, and mark or clear **Priority Target** on any report. Priority entries appear first alphabetically at each level. New Local Scans create missing pilot stubs automatically. Delete a selected pilot/corporation/alliance report with confirmation while preserving its notes. **Unreleased; migration 0108 and matching backend/frontend rollout required.** [Behavior and retention](docs/intel-reports.md#saved-subjects-local-scan-stubs-and-priority-targets).

![Intel subject hierarchy and priority target controls with synthetic data](static/ss/v2.3.0/intel-subjects-priority.png)

## Searchable character notes — development preview

Tag an entire resolved Local Scan with a Public or Private note, then search its text to find every marked character. Notes persist after the source scan expires and appear on later authenticated scans. Public notes stay inside EQM intel; private notes stay author-only. [Workflow and rollout](docs/local-scan-character-notes.md).

![Note search finding six synthetic characters with the same crew label](static/ss/v2.3.0/character-note-search.png)

## Owned structures — development preview

Track a POS manually without EVE Director: save private fuel/strontium readings, choose tower rates, and check **Reinforced mode** to count down strontium. Manual records need migration 0107 and matching backend/frontend rollout. The separate ESI view monitors corporation Upwell/POS state, fuel and timers with the selected character’s roles and authorization. [Structures guide](docs/structures.md).

Enable **Calendar timers & reminders** on a structure card to select roles and reminder lead times. Calendar events follow fuel/reinforcement deadlines; private manual notes and quantities stay private. [Timer guide](docs/structures.md#calendar-timers-and-role-reminders).

![Structure timer settings with synthetic records](static/ss/v2.4.0/structure-timer-settings.png)

![Structure timer reminder banner with synthetic records](static/ss/v2.4.0/structure-timer-banner.png)

![Manual POS fuel and reinforced strontium tracking with synthetic records](static/ss/v2.3.0/manual-pos-desktop.png)

![Owned Structures with synthetic corporation data](static/ss/v2.3.0/structures-desktop.png)

## Organization membership intelligence

Intel corporation/alliance dossiers now show **Organization strength**: character counts, observed growth/loss, 7/30/90-day net changes, a historical chart, optional daily monitoring and manual refresh. Alliance views also show observed corporation arrivals/departures. Incomplete upstream counts stay incomplete rather than looking like a sudden member exodus. Requires migration 0105 and matching API/frontend; **unreleased development feature**. [Controls and limits](docs/intel-reports.md#corporation-and-alliance-membership-trends).

![Organization strength — actual UI with fictional corporation history](static/ss/v2.0.1/membership-corporation.jpg)

## Requirements

- [x] 64-bit Windows 11 with WSL2, or a current 64-bit Linux distribution
- [x] Docker Desktop, or Docker Engine with Docker Compose v2
- [x] 4 CPU cores recommended for builds, SDE imports, and background sync work
- [x] 8 GB of RAM available to Docker; 16 GB total system RAM recommended
- [x] 20 GB of free disk space for images, SDE files, PostgreSQL data, and growth
- [x] Git and reliable internet access for installation, ESI, image metadata, and SDE updates
- [x] CCP Developer application for ESI/SSO (one-time account setup)

## Screenshots

**Fighter tubes — a small fitting-module improvement:** load and deploy carrier, supercarrier and Caiman squadrons, compare primary and salvo burst DPS, and retain hangar reserves separately. The fitting module remains in development, with more work to come. Actual UI with synthetic data. [Guide](docs/fitting-fighters.md).

[![Supercarrier fighter tubes and damage estimates](static/ss/v2.4.3/fitting-fighter-tubes-supercarrier.png)](static/ss/v2.4.3/fitting-fighter-tubes-supercarrier.png)

**PLEX wallet screenshot import:** scan purchases and sales locally, review directions and prices, then save a checked batch. Actual UI captured with synthetic data. [Guide](docs/plex-tracker.md#wallet-screenshot-import-v243-update).

[![PLEX wallet screenshot review](static/ss/v2.4.3/plex-wallet-import-desktop.png)](static/ss/v2.4.3/plex-wallet-import-desktop.png)

**[Open the complete gallery](docs/screenshots.md)** · [v2.0 development previews](docs/screenshots.md#v20-development-previews) · [v1.0.3 Atlas previews](docs/screenshots.md#v103-navigation-atlas) · [v1.0 highlights](docs/screenshots.md#v10-highlights) · [Suite/module coverage](docs/screenshots.md#suite-gallery) · [All 63 historical images](docs/screenshots.md#historical-image-index)

New images show current components with synthetic demo data. Older screenshots and reconstructed examples are preserved in the gallery with explicit status and replacement notes; they are not represented as current UX.

**2.0 development preview — synthetic demo data, not a published release.**

| D-Scan report | Manual recons and linked local |
| --- | --- |
| [![D-Scan with system and ship total at the top](static/ss/v2.0/dscan-system-total.jpg)](static/ss/v2.0/dscan-system-total.jpg) | [![Manual combat recon and linked-local controls](static/ss/v2.0/dscan-editor.png)](static/ss/v2.0/dscan-editor.png) |

| Report privacy and identity | Anonymous Industry Report |
| --- | --- |
| [![Anonymous private scan with no public link](static/ss/v2.0/scan-private-anonymous.jpg)](static/ss/v2.0/scan-private-anonymous.jpg) | [![Industry stock totals, jobs and PI](static/ss/v2.0/industry-anonymous-stock.jpg)](static/ss/v2.0/industry-anonymous-stock.jpg) |

[Main characters, retroactive names, private reports and dynamic sharing](docs/report-privacy.md) · [Threat-order D-Scan](static/ss/v2.0/dscan-threat-order.jpg)

| Local Scan | Combined account roles |
| --- | --- |
| [![Local Scan system/pilot total, linked portraits and red organization highlights](static/ss/v2.0/local-scan-summary-portraits.jpg)](static/ss/v2.0/local-scan-summary-portraits.jpg) | [![Role editor with Intel Analyst and Quartermaster selected](static/ss/v2.0/multiple-roles.png)](static/ss/v2.0/multiple-roles.png) |

| Full inventory totals | Complete SDE counters |
| --- | --- |
| [![Accessible inventory snapshot with totals and paged browsing](static/ss/v2.0/assets-all-records.png)](static/ss/v2.0/assets-all-records.png) | [![SDE stored totals and import counters](static/ss/v2.0/sde-totals-overview.png)](static/ss/v2.0/sde-totals-overview.png) |

[Load all records and inventory totals](static/ss/v2.0/assets-all-records.png) · [Database pool configuration](docs/database-connections.md) · [Complete SDE totals](static/ss/v2.0/sde-totals-overview.png) · [Nested import counters](static/ss/v2.0/sde-totals-details.png) · [Capture provenance](static/ss/v2.0/capture-receipt.json) · [Release draft](docs/releases/v2.0.md)

| New Eden Star Map | Missions & LP |
| --- | --- |
| [![Star Map preview using public SDE](static/ss/v1.0.3/star-map.png)](static/ss/v1.0.3/star-map.png) | [![Missions and LP preview with synthetic pilot and rewards](static/ss/v1.0.3/missions-lp.png)](static/ss/v1.0.3/missions-lp.png) |

[Mobile map](static/ss/v1.0.3/mobile-map.png) · [Mobile Missions & LP](static/ss/v1.0.3/mobile-missions.png) · [Capture provenance](static/ss/v1.0.3/capture-receipt.json)

| Corporate supply and surpluses | P2 → P3 → P4 production |
| --- | --- |
| [![PI supply demo](static/ss/v1.0/pi-supply.png)](static/ss/v1.0/pi-supply.png) | [![Production Calculator demo](static/ss/v1.0/pi-production.png)](static/ss/v1.0/pi-production.png) |

| Operation planning | Skills and queue exports |
| --- | --- |
| [![PI planner demo](static/ss/v1.0/pi-planner.png)](static/ss/v1.0/pi-planner.png) | [![Skills export demo](static/ss/v1.0/skills-exports.png)](static/ss/v1.0/skills-exports.png) |

## Stack

- **Frontend:** React, TypeScript, Vite, lucide-react.
- **Backend:** FastAPI, SQLAlchemy, Alembic; Rust calculation engines.
- **Database:** PostgreSQL.
- **Worker/cache:** Background workers and Redis. PI planning jobs are persisted in PostgreSQL and execute in the backend process; they are not a distributed job queue.
- **Runtime:** Docker Compose.
- **External data:** EVE ESI/SSO and EVE Static Data Export.
- **Mobile:** Minimal Android WebView shell for sideload testing.

<a id="install"></a>

## Run Locally

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Docker Compose support enabled.
- Git for cloning the repository.
- On Windows, WSL2 is recommended for Docker Desktop Linux containers.
- An EVE developer application if you want ESI/SSO sync locally.
- Optional: Android Studio or Android SDK command-line tools if you want to build `EQM.apk`.


### Scripted Setup

For a quick evaluator install from a fresh clone, use the installer script for your platform:

```powershell
.\install-eqm.bat
```

```bash
chmod +x install-eqm.sh rebuild-eqm.sh update-eqm.sh
./install-eqm.sh
```

The installer checks for Docker Compose, creates `.env` from `.env.example` when needed, generates local auth/encryption secrets, creates the `sde/` folder, builds the containers, and starts EQM at http://localhost:5173. If prerequisites are missing, the Windows installer can offer to install Git, WSL2, and Docker Desktop with `winget`/`wsl`; the Linux installer can offer to install Git/curl with the detected package manager and Docker Engine with Compose using Docker's official installer. These prerequisite installs are prompted and may require administrator or `sudo` approval, a restart, or opening a new terminal before rerunning EQM setup. The installer does not create your EVE developer application or download the SDE for you; follow the EVE SSO and SDE sections below after the containers start.

For day-to-day local rebuilds without pulling new code:

```powershell
.\rebuild-eqm.bat
```

```bash
./rebuild-eqm.sh
```

To update from the current GitHub branch and rebuild containers:

```powershell
.\update-eqm.bat
```

```bash
./update-eqm.sh
```

The update scripts use a fast-forward-only pull so they stop instead of trampling local edits.

For one-click updates, run `install-update-helper.bat` on Windows or `sh ./install-update-helper.sh` on Linux or macOS from the checkout on the Docker host. Then use **Settings → Application Update** above **SDE Maintenance**. EQM checks the configured `origin/main`, reports progress through the restart and refreshes the initiating tab when the new revision is ready. [Host setup](docs/application-updates.md).

![Application Update installing a synthetic revision above SDE Maintenance](static/ss/v2.2.1/app-update-installing.jpg)

#### Linux update-helper permission recovery

Use this only on hosts with root-owned checkout files or permission-denied update failures. Sign in as the unprivileged account that normally runs EQM, open a terminal **in the EQM checkout root**, and wait for any active update/Git operation to finish. These commands apply to the systemd user helper installed by `install-update-helper.sh`; a manually launched helper must be stopped in its own terminal instead.

**1. Stop this checkout's update helper.** The service name is derived using the same checkout-path hash as the installer; this does not stop the EQM app containers.

```bash
(
  set -eu
  eqm_helper="$(python3 - <<'PY'
import hashlib, os
from pathlib import Path
root = Path.cwd().resolve()
if not (root / ".git").is_dir():
    raise SystemExit("Run this from the EQM checkout root.")
print("eqm-update-" + hashlib.sha256(os.fsencode(root)).hexdigest()[:12] + ".service")
PY
)"
  systemctl --user stop "$eqm_helper"
)

```

**2. Download, verify and run the standalone Python checkout repair.** This works even when permissions prevent pulling the update containing the script. Requires Python 3.10+, curl, sha256sum and sudo. The download is pinned to the reviewed commit and checked before execution; `--root` identifies the checkout explicitly because the downloaded script is outside it. Run this block as the normal EQM account, using sudo only for the repair command.

```bash
(
  set -eu
  test -d .git
  eqm_root="$(pwd -P)"
  eqm_repair="$(mktemp /tmp/eqm-checkout.XXXXXX.py)"
  trap 'rm -f "$eqm_repair"' EXIT
  curl --fail --location --silent --show-error \
    'https://raw.githubusercontent.com/n00bgames/eve-quartermaster/9bb56c7508369782bc8b707b3b347ccfa8a5633c/scripts/eqm_checkout.py' \
    --output "$eqm_repair"
  printf '%s  %s\n' \
    'dbda9e127c4ee02e5fe5818c10a7f23ee454976decef994f311ceaffab2dbffa' \
    "$eqm_repair" | sha256sum --check --status
  sudo python3 "$eqm_repair" --root "$eqm_root" --repair-owner "$(id -un)"
  python3 "$eqm_repair" --root "$eqm_root"
  git status --short
)

```

The repair changes only tracked source, its parent directories and Git metadata. It excludes `.env`, runtime volumes, untracked files and symlink targets. If `git status` reports local changes after an earlier partial update, preserve and review them before retrying; do not reset or delete them blindly. If the helper cannot be stopped or the checksum/repair fails, resolve that error before continuing.

Once the checkout is clean, run the normal update with `sh ./update-eqm.sh`, then rerun `sh ./install-update-helper.sh` to start the helper with the new checks. Until then, the helper stays stopped. [Full permission-repair and rollout guide](docs/application-updates.md#checkout-permissions).

To restart the existing web services without pulling or rebuilding:

```powershell
.\restart-eqm.bat
```

```bash
sh ./restart-eqm.sh
```

These restart **backend and frontend**, leaving PostgreSQL, Redis and the queue worker running. Add `--worker` to include the worker; that can interrupt its current job. The helpers check database-backed login/branding, the frontend page and the frontend API proxy for up to 90 seconds, returning a failure exit code if readiness is not confirmed. Run them on the machine hosting that Docker stack. [Restart behavior and troubleshooting](docs/deployment-handoff.md#restart-existing-services).

### First Run

From PowerShell in the repository root:

```powershell
copy .env.example .env
docker compose up --build
```

Then open:

- Frontend: http://localhost:5173
- Backend health: http://localhost:8000/api/health
- OpenAPI docs: http://localhost:8000/docs
- Schema metadata: http://localhost:8000/api/metadata/schema

On first launch, create the administrator account from the bootstrap screen. After that, use the admin account to create invites, configure permissions, import SDE data, and link EVE characters through SSO.

If the frontend loads but data panels are empty or offline, check the containers:

```powershell
docker compose ps
docker compose logs backend
```

To reset all local container data during early testing, stop the stack and remove volumes:

```powershell
docker compose down -v
```

That deletes the local PostgreSQL and Redis volumes, so only use it when you intentionally want a fresh database.

## EVE SSO Configuration

EQM can run for a first look without EVE SSO, but character login and live ESI sync need an EVE Developer application. CCP's EVE SSO uses OAuth 2.0: players sign in through EVE, explicitly approve scopes, and EQM receives scoped access and refresh tokens for the selected character. The EVE SSO docs describe the same registration, callback URL, client ID/secret, scope, and refresh-token flow: https://developers.eveonline.com/docs/services/sso/

![EVE developer application setup](static/ss/developer.png)

### Create An EVE Developer Account And Application

1. Go to https://developers.eveonline.com/ and sign in with an EVE Online account.
2. Open **Applications** / **My Applications** and create a new application.
3. Use a recognizable name, such as `EVE Quartermaster Local`, `EVE Quartermaster Test`, or your corporation/alliance name.
4. Use a private description, such as `Private EVE Online asset, blueprint, industry, and quartermaster tracking tool.`
5. Choose the web application / authentication option that allows EVE SSO plus ESI API scopes. The portal wording can change, but the application must support OAuth authorization-code login and scoped ESI access.
6. Add the callback URL for your EQM backend.

For local testing on the same machine, use exactly:

```text
http://localhost:8000/api/esi/auth/callback
```

For a hosted test instance, use the public HTTPS backend callback:

```text
https://your-domain.example/api/esi/auth/callback
```

The callback in the EVE developer portal and `EVE_SSO_CALLBACK_URL` in `.env` must match exactly. If they do not, EVE login can fail during the callback/token exchange even when the EVE login page itself appears to work.

### Client ID, Secret, And Local `.env`

After saving the EVE application, copy the application **Client ID** and **Secret** from the developer portal. The Client ID is okay to identify the application; the Secret must stay private and must not be committed.

Local EVE SSO settings live in `.env`, which is intentionally ignored by source control. If you used `install-eqm.bat` or `install-eqm.sh`, `.env` is created from `.env.example` for you.

Local development:

```env
EVE_SSO_CLIENT_ID=paste_client_id_here
EVE_SSO_CLIENT_SECRET=paste_client_secret_here
EVE_SSO_CALLBACK_URL=http://localhost:8000/api/esi/auth/callback
FRONTEND_URL=http://localhost:5173
```

Hosted testing:

```env
EVE_SSO_CLIENT_ID=paste_client_id_here
EVE_SSO_CLIENT_SECRET=paste_client_secret_here
EVE_SSO_CALLBACK_URL=https://your-domain.example/api/esi/auth/callback
FRONTEND_URL=https://your-domain.example
```

After changing `.env`, restart or rebuild EQM:

```powershell
.\rebuild-eqm.bat
```

```bash
./rebuild-eqm.sh
```

### Scope Guidance

For a full EQM evaluation, enable every ESI scope that EQM requests from the EVE developer page. Login may work with fewer scopes, but individual features can later show missing-scope warnings or fail when syncing assets, blueprints, skills, fittings, wallets, corporation data, structures, markets, contacts, or navigation support data.

EQM uses scope groups internally:

- **Core authorization** covers the normal character/corporation quartermaster workflow: assets, corporation assets, blueprints, corporation roles, structures, wallets, industry jobs, contracts, skills, and fittings.
- **Contact sync** adds `esi-characters.read_contacts.v1` and `esi-characters.write_contacts.v1` so standing/contact propagation can read and apply contacts.
- **Mail sync** adds EVE mail read/send/organize scopes for the profile mail tools. Public Corporate Exchange listings use `esi-ui.open_window.v1` for a one-time buyer authorization that opens a prefilled, unsent draft in the selected character's running EVE client.
- **Full evaluation** uses the broader scope list below so one developer application can cover current features and near-term modules without repeatedly editing the CCP developer entry.

Current full-evaluation scope list:

```text
publicData
esi-location.read_location.v1
esi-location.read_ship_type.v1
esi-mail.organize_mail.v1
esi-mail.read_mail.v1
esi-mail.send_mail.v1
esi-skills.read_skills.v1
esi-skills.read_skillqueue.v1
esi-wallet.read_character_wallet.v1
esi-wallet.read_corporation_wallet.v1
esi-search.search_structures.v1
esi-clones.read_clones.v1
esi-characters.read_contacts.v1
esi-universe.read_structures.v1
esi-killmails.read_killmails.v1
esi-corporations.read_corporation_membership.v1
esi-assets.read_assets.v1
esi-planets.manage_planets.v1
esi-ui.open_window.v1
esi-ui.write_waypoint.v1
esi-characters.write_contacts.v1
esi-fittings.read_fittings.v1
esi-fittings.write_fittings.v1
esi-markets.structure_markets.v1
esi-corporations.read_structures.v1
esi-characters.read_loyalty.v1
esi-characters.read_chat_channels.v1
esi-characters.read_medals.v1
esi-characters.read_standings.v1
esi-characters.read_agents_research.v1
esi-industry.read_character_jobs.v1
esi-markets.read_character_orders.v1
esi-characters.read_blueprints.v1
esi-characters.read_corporation_roles.v1
esi-location.read_online.v1
esi-contracts.read_character_contracts.v1
esi-clones.read_implants.v1
esi-characters.read_fatigue.v1
esi-killmails.read_corporation_killmails.v1
esi-corporations.track_members.v1
esi-wallet.read_corporation_wallets.v1
esi-characters.read_notifications.v1
esi-corporations.read_divisions.v1
esi-corporations.read_contacts.v1
esi-assets.read_corporation_assets.v1
esi-corporations.read_titles.v1
esi-corporations.read_blueprints.v1
esi-contracts.read_corporation_contracts.v1
esi-corporations.read_standings.v1
esi-corporations.read_starbases.v1
esi-industry.read_corporation_jobs.v1
esi-markets.read_corporation_orders.v1
esi-corporations.read_container_logs.v1
esi-industry.read_character_mining.v1
esi-industry.read_corporation_mining.v1
esi-planets.read_customs_offices.v1
esi-corporations.read_facilities.v1
esi-corporations.read_medals.v1
esi-characters.read_titles.v1
esi-alliances.read_contacts.v1
esi-characters.read_fw_stats.v1
esi-corporations.read_fw_stats.v1
esi-corporations.read_projects.v1
esi-corporations.read_freelance_jobs.v1
esi-characters.read_freelance_jobs.v1
esi-structures.read_corporation.v1
esi-structures.read_character.v1
```

Only grant scopes you are comfortable granting. When scopes are added or changed later, each linked character needs to run EVE SSO again before the new permissions are available to sync workers.

## SDE Import

EQM uses the EVE Static Data Export for type names, groups, market/category metadata, blueprints, industry activities, dogma, skills, systems, stargates, stations, agents, and navigation maps. The official EVE Static Data docs list the current download locations and formats: https://developers.eveonline.com/docs/services/static-data/

Use the **YAML** SDE for EQM. CCP also offers JSON Lines, but EQM's importer is built around YAML files and YAML zip layouts.

**Downloading and importing are separate steps.** The fetch scripts save CCP's files; they do not import them into EQM's database. Updating the app or using ESI Sync does not import a downloaded SDE either. Fetch and import on first setup and when refreshing static data after EVE updates. The Atlas agent finder needs agent records imported by v1.0.3 or later.

For the v1.0.3 update, rebuild the backend and frontend first. Normal backend startup applies migration `0081_mission_atlas`; wait for the backend to be ready before importing. If you have already downloaded a current YAML SDE, reuse that file and proceed directly to **Import The SDE In EQM** below.

### Download The Latest YAML SDE

The repository includes helper scripts that download the latest Tranquility SDE zip into the local `sde/` folder mounted by Docker. Run them from the EQM checkout **on the machine hosting the installation**. For a remote server, run the shell script there, or transfer your downloaded archive into that server's mounted SDE folder; a download on your desktop is not automatically available to a remote backend.

Windows from the repository root:

```powershell
.\sde-fetch.bat
```

Linux/macOS shell from the repository root:

```bash
chmod +x sde-fetch.sh
./sde-fetch.sh
```

Windows uses PowerShell's web download and archive tools. The shell script needs `curl` or `wget`; optional extraction also needs `unzip` or `python3`. The default host output is `./sde/sde.zip`.

You may import directly from the zip by using this SDE path in EQM:

```text
/sde/sde.zip
```

The scripts use CCP's official always-latest YAML SDE endpoint by default:

```text
https://developers.eveonline.com/static-data/eve-online-static-data-latest-yaml.zip
```

If CCP changes the endpoint or you want a test source, override it without editing the script:

```powershell
$env:SDE_URL="https://example.invalid/sde.zip"
.\sde-fetch.bat
```

```bash
SDE_URL="https://example.invalid/sde.zip" ./sde-fetch.sh
```

### Extracted Layout Option

If you prefer extracting it first, ask the helper script to extract the SDE into `./sde` after download.

Windows:

```powershell
.\sde-fetch.bat extract
```

Linux/macOS shell:

```bash
./sde-fetch.sh extract
```

Then use this SDE path in EQM:

```text
/sde
```

Accepted extracted layouts include modern SDE root files:

- `categories.yaml`
- `groups.yaml`
- `types.yaml`
- `blueprints.yaml`

Older FSD layouts are also accepted:

- `fsd/categoryIDs.yaml`
- `fsd/groupIDs.yaml`
- `fsd/typeIDs.yaml`
- `fsd/blueprints.yaml`

If you keep the SDE somewhere else, set `SDE_HOST_PATH` in `.env` to that host folder and recreate the affected containers so Docker uses the updated mount. The fetch scripts support `SDE_DIR` and `SDE_ZIP_NAME` environment overrides, but do not read `.env` or automatically follow `SDE_HOST_PATH`; download or copy the file into the folder you actually mount. In the standard Compose setup that host folder is mounted at `/sde`. `SDE_SOURCE_PATH` sets the backend's default import source; it does not change the Docker mount. Enter a backend/container path in Settings, not a Windows host path. Non-container installations should use the path visible to their backend process.

### Import The SDE In EQM

1. Start the updated EQM backend/frontend, allow startup migrations to finish, and sign in as an admin.
2. Open **Settings -> SDE Import**.
3. Use `/sde/sde.zip` if importing the zip, or `/sde` if importing an extracted folder.
4. Click **Import SDE** for a full refresh. This also imports NPC agents after stations. **Import agents only** is an alternative when your systems, stations and other static data are already current and only the agent directory needs populating; it is not a replacement for importing a newly downloaded complete SDE.
5. Leave Settings open if you want to watch progress. The progress message updates while EQM keeps working.
6. Wait for successful completion; downloading the zip alone is not completion. Refresh the page or use **Refresh** in the SDE panel to confirm category, type, system, stargate, recipe, and dogma counts.
7. Open **Navigation → New Eden Atlas**, click **Refresh data**, and check system details and the agent count. Use **Missions & LP** to find agents and browse rewards. Character LP separately requires a linked pilot with `esi-characters.read_loyalty.v1`.

Navigation, route maps, recipes, blueprint activity, fitting simulation, station guidance, skill grouping, market item matching, and blueprint/category filters all get better as SDE coverage improves. Re-import after major EVE updates or when a new YAML SDE is published.

## Using ESI/SSO Sync

1. Confirm `.env` has `EVE_SSO_CLIENT_ID`, `EVE_SSO_CLIENT_SECRET`, `EVE_SSO_CALLBACK_URL`, and `FRONTEND_URL` set correctly.
2. Sign in to EQM with your local/admin account.
3. Open **ESI Sync**.
4. Use the main EVE SSO authorization link to connect a character. EVE will ask which character to authorize and which scopes to grant.
5. After the callback returns to EQM, the linked character appears on the ESI Sync page and on character-aware pages.
6. If a page shows missing scopes, return to **ESI Sync** and re-authorize that character after adding the missing scope to the EVE developer application. Existing linked characters must also reauthorize when a newly added feature, such as Planetary Industry, needs a scope their stored token predates.
7. Use **Authorize contact sync** only for characters that should read/write EVE contacts for standing propagation.
8. Use the individual sync controls from character-aware pages when you only need one dataset refreshed. **Sync all eligible** is the one-stop character refresh: for every accessible, non-opted-out character it queues every scope-authorized collector registered in the Sync & Freshness Center—assets, skills and queue, fittings, wallet history, contracts, industry jobs, mining history, planetary colonies, standings, jump clones, and active implants—plus eligible corporation industry projects. If multiple active authorizations exist for one character, EQM uses the newest token eligible for each dataset. Wallet hard opt-outs skip wallet collection while allowing the character's other eligible datasets to sync.
9. Use **Corporations** for corporation asset, blueprint, and wallet syncs. Corporation sync requires a linked CEO/director-style character with the relevant corporation scopes.
10. If an ESI token cannot be decrypted after moving environments or changing `TOKEN_ENCRYPTION_KEY`, re-link the affected character through EVE SSO.

Privacy controls live under **Settings -> Character Privacy**. A character can be marked private from shared Quartermaster sync, and that preference is respected by sync-all workflows.

### Character Wallet Analytics And Privacy

Character wallet history is enabled by default for the pilot's private dashboard, but participation in corporation wealth analytics is **disabled by default**. Existing characters are explicitly migrated to not participating; no previous setting is treated as consent. If the linked token includes `esi-wallet.read_character_wallet.v1` and the character has not opted out of all shared EQM sync, **Sync wallet** and **Sync all eligible** collect the current balance, the available ESI wallet-journal window, and the available market-transaction window. EQM retains later observations so daily, weekly, monthly, yearly, and longer-term trends can accrue after ESI's rolling response window moves on. Historical balance points begin with the first EQM wallet snapshot; EQM cannot reconstruct balance history from before collection began.

Individual wallet balances and general wallet history are visible only to the EQM account that owns the character. Directors do not receive another pilot's raw balance or personal wallet timeline, and EQM does not provide a richest-pilot leaderboard. Bounty Analytics is the narrow exception: effective Host and Admin roles may compare retained NPC bounty ticks for all enrolled pilots whose wallet-history collection and synchronization remain enabled; this does not expose balances or unrelated journal and transaction activity.

Wallet privacy has three effective modes:

- **Private collection — the default when no selection has been made:** wallet sync and personal Financial Analytics are enabled for the owning account. The character is excluded from all corporation wallet totals, medians, averages, distributions, growth metrics, and trend series. Staff cannot enable corporation participation for the pilot.
- **Include my wallet in corporation Financial Analytics — explicit opt-in:** wallet collection remains private to the owner, while the character is permitted to contribute to corporation-level calculations. Only the character's owning account can grant or withdraw this consent. Aggregates do not label individual balances, but a small participation pool can make a contributor's value easier to infer; the UI warns the pilot before and after opting in.
- **Hard opt out of wallet history collection and display:** EQM immediately deletes the character's stored wallet snapshots, wallet-journal events, wallet metrics, current balance, and wallet-sync timestamp. Future wallet collection is blocked, including administrator-triggered and Sync All attempts, and the character is excluded from every wallet report and aggregate. Other eligible character data may continue syncing. Staff cannot override this setting. Re-enabling collection starts a new private history from the next successful wallet sync; deleted history is not restored and corporation participation remains off until separately opted in.

Corporation Financial Analytics never grants access to individual member wallet pages. Every synced corporation-owned wallet division automatically contributes to corporation wealth; separately, only character wallets whose owners explicitly opted in can contribute. Corporation views default to a trend-only series rebased to zero, with raw combined wealth, corporation-wallet totals, opted-in pilot totals, median pilot wealth, and average pilot wealth hidden. A director may explicitly enable those totals for authorized officers, but that corporation-level setting cannot enroll characters. With no pilot opt-ins, the dashboard still reports synced corporation-owned wallet divisions while adding no pilot wallet balances.

The Financial Analytics dashboard records current wallet, net and percentage change, average daily growth, largest gain and loss, income, spending, spending velocity, wallet history, and notable wallet-journal events. Market journal entries are correlated with ESI transaction details where available so purchases and sales can include the item, direction, quantity, and unit price. Journal pages are deduplicated by ESI reference ID and atomically upserted, so overlapping pages, repeated syncs, or an already-stored reference refresh the local row instead of failing wallet collection. ESI only returns a rolling journal/transaction window, so EQM's locally retained history becomes more complete over time.

### Analytics privacy and scope

Analytics authorization and analytics identification are separate controls. Hosts and Admins may select **My Pilots**, **All Pilots**, or an available corporation/alliance. Directors may select **My Pilots** plus only corporations and alliances represented by their own linked pilots. A wider role never overrides a privacy choice.

An ordinary character sync opt-out may leave previously collected, non-destructive observations useful to population analytics, but EQM does not disclose that pilot's name in Analytics. Such observations may contribute only to the global **All Pilots** aggregate, only when at least three opted-out pilots form the anonymous cohort, and never to corporation/alliance drilldowns or pilot leaderboards. This minimum-cohort and single-scope rule prevents a viewer from recovering one opted-out pilot's value through simple subtraction between global, corporation, and alliance totals. If the cohort is smaller than three, its observations are suppressed rather than reported.

A HARD STOP privacy action is different: data covered by a destructive opt-out is excluded from the affected analytics for every role, including Host. For example, erasing/turning off wallet-history collection removes that character's wallet history and prevents those erased wallet values from contributing to Financial Analytics. Corporation-owned wallet divisions and explicitly opted-in character-wallet reporting retain their separate Financial Analytics rules described above. Privacy filtering is enforced by the API; hiding a name in the browser is not considered sufficient protection.

## Using EQM Sections

- **Overview:** quick health, totals, recent assets, and a lightweight blueprint preview. Use this as the command-center landing page, not as the full industry workspace.
- **Navigation:** route checker, operational maps, industrial system threat, PvP intel, local threat analysis, Uedama scout status, and the Jump Capable Ship Plotter. Route rows and PvP summaries display the latest hourly jumps, ship kills, and pod kills alongside longer-window kill intelligence. The plotter can auto-route through ordered systems where the pilot already has cynos, filling valid station-backed jumps between each required waypoint; every leg also exposes reachable alternate systems on the map and identifies candidates with no station or only red-risk stations. Select an alternate and use **Replot via…** to rebuild the complete route through it while retaining the initial ship, skill, safety, avoidance, intel, and feasible required-cyno constraints. If a required cyno cannot be retained, the new plot remains visible with an explicit warning naming the omitted system.
- **Characters:** assign EVE characters to EQM accounts, review character dossiers, inspect assets/skills/queues, control visibility, and use character hover cards for quick context. NPC standing rows display the ESI base value beside the skill-modified effective value and name the active Diplomacy, Connections, or Criminal Connections level used; Social changes future standing gains and is therefore not added to the current value.
- **Character Skills:** expand/collapse skill groups, refresh displayed skills, sync one character, or queue **Sync all skills** for every eligible non-opted-out character.
- **Skill Plans:** switch to the Skill Plans tab to create a manual plan or generate minimum requirements from a doctrine or fitting. Generation reads the imported EVE SDE; if requirement data is missing, EQM warns and never fabricates a skill. Generated plans remain fully editable and are only regenerated when explicitly requested. Saved plans can be copied or downloaded as an ordered, level-by-level EVE clipboard list for the client’s **Import Skills from Clipboard** action; EQM warns when an expanded plan exceeds EVE’s 150-level personal-plan limit.
- **Fittings:** sync saved fittings, import EFT-style fits, inspect readiness and dogma-derived resources, assign grouped ammo/scripts, price missing/full fits, jump to assets or market, and use **Send to EVE** to save a visible EQM fit into one of your own linked characters' in-client fitting libraries. Sending requires that character to grant `esi-fittings.write_fittings.v1`; staff permissions never allow one account to send through another account's character token.
- **Doctrines:** authorized officers can configure priority fields, create a doctrine around an existing canonical fit, import a custom EFT fit inline without losing form progress, link an optional Skill Plan, and archive records without invalidating Calendar or SRP history. Legacy Calendar doctrines continue to work until upgraded with the new required management fields.
- **SRP instances and requests:** authorized officers create an SRP instance for an operation and copy its generated submission link. Signed-in members may use that link to submit one or more losses; the instance and any configured doctrine are inherited and locked. Staff can close or reopen intake without deleting history. Standalone requests remain available for backward compatibility and unusual losses.
- **SRP loss records:** each request keeps UTC loss time plus the user-entered timezone, pilot corporation/alliance snapshots, operation and configurable loss-reason snapshots, immutable fit composition, ship type/class, optional system/region/security context, encrypted killmail hash, separate submission/killmail/verified valuations, requested/approved/paid reimbursement, and duplicate/invalid/test/cancelled disposition controls.
- **SRP Analytics:** the Analytics tab computes filtered server-side loss counts, exact ISK totals, calendar-day and active-loss-day averages, reimbursement liability, time series, doctrine/ship/operation/status breakdowns, top losses, data-quality indicators, drilldowns, and detailed or aggregate CSV exports. Members see only their own SRP analytics; officers see the SRP scope already granted by their role. Reporting uses EVE time/UTC by default.
- **Killboard:** open **EQM Violence Ledger** under Fleet & Community to inspect combined-account, character, corporation, or authorized all-entity views over 7, 30, or 90 days. EQM uses zKillboard only to discover killmail IDs/hashes and obtain explicitly labeled estimates/classifications; it fetches and retains the canonical victim, attacker, item, system, and time record from ESI. Public character, corporation, alliance, and faction IDs are translated in batches through ESI and stored in a separate refreshable name cache; deleted or inaccessible entities retain an honest ID fallback. Synchronization is incremental, deduplicated by killmail ID, cached locally, and resumable from a durable target/feed/page cursor. The configured refresh period is checked when the module is visited; **Sync now** remains available. zKillboard discovery is best-effort and must never be interpreted as a complete record of all activity.
- **Battle Reports:** choose one of your tracked pilots—or, for authorized officers, another visible tracked pilot—to reconstruct connected engagements from EQM's retained Killboard records. A dated selector and **Older battle**/**Newer battle** controls browse the selected pilot's retained history using stable seed killmail IDs, so rebuilding or sharing a historical report does not silently jump back to the latest fight. The configurable grouping gap joins the pilot's consecutive activity, then includes affiliation-connected killmails in the same systems and time window while excluding unrelated local losses. Involved, Summary, Timeline, Damage, and Composition views show deterministic teams, organizations, pilots, hulls, SDE-resolved ship classes (for example Battleship, Marauder, and Combat Battlecruiser), losses, damage, efficiency, and direct zKill evidence links. If the best-effort classifier gets a mixed fleet wrong, **Edit teams** provides three live drop zones: drag alliances or corporations between sides, refine an alliance move with a corporation choice, or override an individual non-anchor pilot. EQM rebuilds every dependent total, with pilot choices taking precedence; current-report edits reset when another battle is selected or history is rebuilt. A **Share report** action creates an immutable, unguessable public snapshot of the currently selected engagement—including its manual classifications—that works without an EQM login; creators can copy, audit view counts, and revoke each link without changing the underlying report. ESI remains canonical for killmail facts; zKill supplies discovery and explicitly labeled value estimates. Because public discovery can be incomplete and real battles can contain neutral or conflicting affiliations, EQM exposes its grouping rule and places unresolved participants on a visible **Third parties / ambiguous** side instead of pretending certainty.

### Doctrine, Skill Plan, and SRP data integrity

- Doctrine and Skill Plan removal is archival: linked Calendar events and historical records remain valid, and archived records can no longer be selected for new work.
- Doctrines reference the canonical Fittings record and also retain a small name/ship/time snapshot. A fitting used by an active shared doctrine cannot be made private; EQM has no destructive fitting-delete path.
- SRP records use stable foreign keys for navigation and immutable snapshots for historical truth. Renaming a character, doctrine, fitting, operation, corporation, alliance, ship class, loss reason, or system does not rewrite an older report. Referenced fits remain protected from destructive deletion and archived doctrine/operation records leave their SRP snapshots intact.
- SRP workflow and review mutations write append-only events for creation, submission, edits, review, approval/rejection, payment, reopening, overrides, and archival. The current status is queryable on the loss record but is backed by this audit stream.
- Monetary values use fixed-precision decimal ISK. Authoritative loss value precedence is: manual override, verified review value, verified killmail total, submission-time estimate, then unknown. Unknown is null—not zero—and is reported separately. Expected doctrine-fit value, destroyed/dropped killmail value, total estimate, requested, approved, and paid amounts remain separate.
- Operational analytics count distinct non-draft records and exclude duplicate, invalid, test, and cancelled dispositions by default. Duplicate reports point to their canonical request and remain auditable. Loss charts group by loss time; workflow reporting uses event time.
- Legacy Calendar doctrines remain readable without newly required management fields. Editing them through Doctrine Management upgrades them in place.
- **Alliance Roster:** review corporations and pilots grouped for diplomacy, recruiting, or operational awareness.
- **Recruiting:** hosts and recruitment administrators complete Initial Setup by resolving the corporation from ESI; EQM automatically records its current CEO and associated alliance, while an audited manual CEO override remains available for edge cases. Customize public copy, timezone, activity window, application questions, tags, interview prompts, privacy and retention values, then assign Recruiter or Recruitment Administrator capabilities without changing a user's normal role. Applicants register from the public Recruiting link, save drafts, link characters through the restricted recruitment SSO scope group, choose a main character, acknowledge interviews, communicate with recruiters, submit, or withdraw. Recruiters review the searchable queue, assign applications, add private notes and ratings, schedule interviews, and record applicant-visible status changes; final decisions remain administrator-only.
- **Calendar & Events:** plan operations from the Community section; publish scheduled events with formup systems, local and EVE times, voice/doctrine details, participant limits, fleet roles, and requested hulls. Members can RSVP Going or Maybe for each linked character independently, add several pilots from one EQM account, and optionally record a separate overall account response. Authorized managers can inspect aggregate or identity-visible fleet composition, close or lock registration, reconcile actual attendance after the event, add linked-character or public walk-ins, and compare registrations with real participation in configurable analytics.
- **Market:** paste item lists, compare trade hubs, inspect order depth signals, and jump from market rows into visible assets or fittings.
- **Corporate Exchange:** create and manage fixed-price or auction packages, publish account-free listing links, refresh five-hub appraisals, record external bids, and review seller activity. On a public listing, **Open prefilled EVE Mail** asks the buyer to authorize the character currently online, then opens an addressed purchase-request draft in that character's EVE client for review and sending.
- **HyperNet Tracker:** plan and manually record seller-side HyperNet offers and buyer-side node purchases from Finance and Trade. EQM calculates seller economics (node price, the 5% completion fee, HyperCore cost, payout, net proceeds, profit, return, break-even and target values) while keeping seller-seeded nodes separate from organic sales. Bid records capture the buyer, item, seller, location, total offer nodes, nodes purchased, node price and exposure; won/lost reconciliation calculates item-value-adjusted P/L, ROI, observed win rate, expected wins from purchased-node odds, luck versus expectation, and a combined seller-plus-buyer lifetime result. ESI supplies character, item, location, and market context only—EQM does not claim that ESI exposes HyperNet offers, purchases, participants, winners, or outcomes.
- **Assets:** filter inventory by owner kind, item, owner, location, named corporation hangar division, category, and subtype; resolve authorized Upwell structure names; export CSV; copy Janice-friendly lists; open item context and market/fitting handoffs. EQM retains the raw ESI flag or location ID when ESI cannot disclose a private structure.
- **Industry:** use the full Blueprint Library, BPO/BPC filters, SDE-backed category/subtype filters, Missing BPO pane, blueprint output context, recipes, and material input views. On desktop, hover any blueprint name for a concise shared card: owned instances show ME/TE, BPO/BPC and run state, owner, location, and active industry-job details; recipes and missing-blueprint definitions clearly state when no owned instance data applies.
- **Research Projects:** sync eligible character and corporation industry queues, monitor active manufacturing, ME/TE, copying, and invention projects, inspect facilities and timers, and retain completed work for Analytics. Active, paused, and ready-for-delivery ME/TE and copying jobs also act as a shadow blueprint inventory in Analytics so temporarily installed blueprints are not reported as missing.
- **Planetary Industry:** sync eligible colonies, inspect layouts and stored commodities, translate factory schematic IDs into SDE-backed product names and input recipes, monitor extractor expiry and projected program output, identify factories without inbound routes, and filter by character, system, or planet type. Extractor projections use imported SDE Dogma when available and CCP's documented decay/noise defaults otherwise; reauthorize older linked characters if EQM reports the PI scope is missing. Each successful sync also records a durable P0-P4 production observation: the first establishes current projected throughput, and later observations accrue estimated production for Analytics, tier totals, commodity leaders, and pilot rankings. ESI may not advance colony inventories from passive production alone; if a colony snapshot remains stale, visit the planet in space and interact with or submit a colony change, wait approximately 10 minutes for ESI caching, then use **Sync all eligible** or the character PI sync button. The plain **Refresh** button only reloads EQM's last saved snapshot.
- **Mining Ledger:** queue personal mining-history syncs, import the detailed EVE ledger export for residue/value fields, filter by character/system/date/operation, create named operations with selected miners and boosters, and compare recovered volume, gross extraction, residue loss, estimated value, and measured efficiency. ESI rows remain stored after they age out of CCP's rolling response window.
- **Mining Report (v2.4.1):** export CSV or JSON for the applied date period and character/system/operation filters. Include full-period totals and every day, ore, character and system breakdown across all ledger pages; preserve numeric precision and distinguish unmeasured efficiency from zero. [Report guide](docs/mining-report.md).

![Mining Report export controls and applied dates — synthetic v2.4.1 development preview](static/ss/v2.4.1/mining-report-desktop.png)
- **Bounty Analytics:** review NPC bounty income for wallet-visible characters connected to your own EQM account over 1, 7, 30, or 90 days or all retained history. A tick is one or more `bounty_prizes` journal rows for one pilot with the exact same authoritative ESI timestamp; EQM never invents a wider payout window. Repeated wallet imports remain duplicate-safe through the pilot/reference-ID uniqueness rule, while late-arriving rows with the same timestamp join the same deterministic tick. Pilot, historical-corporation, custom-date, and tax-evidence filters feed tick/hour/day charts, net-income and tax summaries, a traceable leaderboard, and a paged ledger whose ESI reference IDs can be expanded or exported as CSV. ESS transfers, mission rewards and bonuses, loot sales, and all non-`bounty_prizes` income are excluded.
- **Bounty tax and privacy:** ESI's original journal amount is preserved as net bounty. Corporate tax is the authoritative journal `tax` field, and gross is calculated as net plus that tax only when the field exists. Missing tax makes tax and gross **Unknown**—EQM does not apply a corporation's current rate to older payouts. Known-tax totals and evidence coverage remain visible, and every aggregate drills back to contributing tick/reference IDs. The corporation identity present at first import is retained so later corporation changes do not rewrite historical groupings; an authoritative historical tax receiver takes precedence where ESI supplies it. Bounty Analytics is account-private even for staff: it covers only the current user's eligible connected pilots, while corporation filters group those pilots' preserved history rather than exposing other members' wallets. Hard wallet-history opt-out and general sync opt-out remain fully respected. ISK/hour is deliberately not calculated because wallet journals do not supply reliable ratting-session boundaries.
- **Mining Op Settlement:** open the calculator beneath Ledger History, choose a saved operation or date range, and select whether miner shares follow estimated raw value, recovered volume, raw quantity, or equal starting shares. Enter the actual refined minerals and quantities because recorded output is authoritative; optional hub pricing snapshots each unit price, while manual changes are flagged as overrides. Operation reserves and expenses are deducted before fixed-percentage support payouts and weighted shares. Enter percentages as either `10` or `0.10` for 10%; the preview shows the normalized result and must reconcile before saving. Drafts remain editable, while finalized settlements are immutable snapshots of ledger rows, prices, calculations, and payouts.
- **Corporations:** refresh corporation links, sync corporation assets/blueprints/wallet divisions through eligible tokens, and inspect sync stale/error messages.
- **Contracts:** sync current character and eligible corporation contracts, then sort/filter active contract data.
- **Analytics:** capture and inspect snapshots, metric widgets, baseline-aware deltas, Financial Analytics, and exports. The role-aware pilot-scope selector offers **My Pilots**, authorized corporation/alliance scopes, and—for Hosts and Admins—**All Pilots**; the selection also scopes Planetary Industry analytics. Directors are limited to affiliations represented by their own linked pilots. The category bar jumps directly to each analytics section. Anonymous-cohort and HARD STOP behavior is defined in **Analytics privacy and scope** above, while Financial Analytics continues to enforce its stricter owner-controlled balance rules. Bounty Analytics is account-scoped for ordinary users, while effective Host and Admin roles can compare every eligible enrolled pilot. Corporation wealth includes all synced corporation-owned wallet divisions plus only those character wallets whose owners explicitly opted in. Character wallets build durable daily history and item-enriched financial timelines under the owner-controlled privacy rules documented above; character participation defaults off for every existing and future character and never exposes a richest-pilot list. Four standings widgets rank the selected period's top 10 NPC corporation and faction gains and losses by net unmodified base-standing movement across selected pilots; first observations establish coverage rather than appearing as gains, and Social-skill modifiers are excluded so training does not masquerade as reputation movement. The metric registry explicitly defines each metric's entity rollup, time rollup, supported aggregations and transforms, value kind, dimensions, privacy scope, version, and chart compatibility; snapshot writers reject unregistered or incorrectly scoped metrics so future widgets can consume one shared contract. Wallet balance metrics also declare virtual daily and weekly deltas, percentage growth, and 30-day rolling averages; EQM calculates these on demand through the shared registry engine rather than storing redundant derived observations. Historical time-series charts use dynamic visible-data ranges, human-friendly ticks, adaptive daily-to-quarterly date labels, peak headroom, and hover crosshairs rather than forcing every series onto a zero-based scale. Automatic ESI observations are limited to the character or corporation that changed and identical scope/source observations are coalesced for one hour, preventing unrelated syncs from duplicating the full blueprint and skill library. Hosts may choose **Full History** or **Changes + Daily Checkpoints** on Analytics. Full History stores every collected observation for maximum forensic detail at the highest storage cost. Changes + Daily Checkpoints stores changed values plus periodic state snapshots, records removed blueprint series as zero, and retains historical reconstruction at much lower storage cost. Changes + Daily Checkpoints is the default for new installations; upgrades with existing analytics history remain on Full History until a host changes the setting. The choice affects future observations only and never deletes existing history. Charts include the latest observation before the selected window as a baseline, and the coverage placard reports the actual platform history available while clarifying that every metric series has its own timestamps—one snapshot run ID does not mean every collector ran. The Change Composition widget applies **Net change = Organic change + Coverage change** to skill points, corporation wallets, members, and blueprints. Organic change compares owners with a baseline; coverage change identifies values first observed inside the selected period, so onboarding does not appear as training or financial growth. Coverage currently means a first retained observation; more specific causes such as relinking, newly granted scope, privacy opt-in, or delayed first success require their own durable lifecycle events before EQM can label them reliably. While a report is being assembled, EQM shows an explicit **Analytics loading** notice and asks the operator not to refresh. Hosts can use **Inspect storage** to preview redundant legacy automatic snapshots, then optionally compact them while preserving every manual snapshot and the latest complete automatic snapshot for each UTC day. Compaction makes freed PostgreSQL space reusable immediately; returning it to the host filesystem still requires a separately planned `VACUUM FULL` maintenance window.
- **Profile:** manage account details, timezone, private messages, and EVE mail features when mail scopes are present.
- **Settings:** configure character privacy, import SDE data, enable/disable major sections, and manage role/section permissions.
- **ESI Sync:** use the permission-filtered Sync & Freshness Center to review each linked character's durable job status, dataset age, failed or missing syncs, missing scopes, and privacy-disabled collection; link/re-link characters, authorize contact sync, unlink tokens, inspect server status, and import public ESI entities by ID. Contact sync can safely add missing contacts, optionally update differing standings, or use the destructive **Exact Match** mode to preview and then remove destination-only contacts so selected characters match the source one-for-one. Exact Match requires an explicit preview and confirmation, applies creates/updates first, deletes last in ESI-safe batches, and reports per-character deletion counts and samples. Applying either contact-sync mode queues a durable background job: the request returns immediately, progress is shown per destination character, completed work is retained when another target fails, leaving the page does not stop the job, and queued/running contact work is resumed after a backend restart. **Character Data Sync is an ESI workflow** and its bulk coordinator appears as active even while it is between per-dataset jobs. Bulk Character Data, Character Skills, Mining, Research, and Planetary Industry progress is remembered in the browser for six hours: leaving a module stops that page's polling without stopping the server job, and returning resumes the same progress indicator. A backend restart clears those older in-memory bulk coordinators, so stale browser references are discarded safely.
- **User Administration:** invite users, manage local accounts, and assign roles.
- **Audit Log:** review sync peeks, system events, admin activity, and operational history.

## Mining Settlement Limitations

Mining settlements currently pay in ISK and use manually entered actual refined output. EQM does not yet calculate theoretical refining from character skills, implants, structure bonuses, rigs, taxes, sovereignty, or SDE dogma. Physical mineral allocation, largest-remainder unit splitting, revisions, voiding, and payout exports are planned follow-up work; finalized Phase 1 settlements deliberately remain unchanged when prices, SDE data, characters, or ledger history later change.

## HyperNet Tracker Data Limits

HyperNet offer and bid activity is manual in this release. ESI does not provide EQM with offer creation, node sales or purchases, participants, winners, expirations, or outcomes, so users must enter progress and bids and reconcile final results from the in-game offer. Character, item, location, and market context may still be resolved through existing EQM/ESI data. The internal provider abstraction is intended for a future sanctioned source without changing saved records.
## Android APK

The repository includes a small Android wrapper in `android-eqm/`. It builds a sideloadable WebView APK named `EQM.apk`.

On first launch, the app asks for the EQM server URL and stores it locally. Use the native settings button in the upper-right corner to change servers later without rebuilding or reinstalling the APK.

From PowerShell in the repository root:

```powershell
.\build-eqm-apk.bat
```

Override the default app URL for a test build:

```powershell
$env:EQM_URL = "http://192.168.0.20:5173/"
.\build-eqm-apk.bat
```

If Gradle dependencies need to be downloaded:

```powershell
$env:EQM_ONLINE = "1"
.\build-eqm-apk.bat
```

The current wrapper is intended for sideload testing, not Play Store distribution.

## Testing Checklist

Run the isolated Python 3.12 backend suite without adding test packages to the production backend image:

```powershell
docker compose --profile test run --rm backend-tests python -m pytest -q tests
```

Run only the fitting regression fleet while refining fitting calculations:

```powershell
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_fitting_regression_fleet.py tests/test_fitting_reference_fleet.py tests/test_fitting_eft_import.py
```

### Planetary Industry Rust engine

The backend image includes the release build of `eqm-core`. `EQM_PI_ENGINE` controls colony projection execution:

- `python` uses the original Python simulator.
- `shadow` serves Python while running Rust and logging parity mismatches.
- `rust` serves Rust results and automatically falls back to Python on any binary error or timeout.

Docker Compose defaults to `rust`. Set `EQM_PI_ENGINE=python` in `.env` and rebuild the backend for an immediate rollback. The PI page displays the engine that served each projection.

```powershell
docker compose --profile test run --rm eqm-core-tests
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_planetary_simulation.py tests/test_planetary_simulation_engine.py
```

### Fitting Rust hybrid engine

Fitting simulation now runs as a hybrid while combat-stat parity is expanded. `EQM_FITTING_ENGINE` controls the completed Rust slices: CPU, powergrid, calibration, slot limits, subsystem fitting modifiers, the module set allowed to affect stats, capacitor recharge stability/depletion, and the shared stacking or unpenalized reductions used by weapon, repair, mobility, signature, and capacitor modifiers.

- `python` keeps all migrated fitting calculations in Python.
- `shadow` serves Python while comparing the Rust results.
- `rust` serves the Rust results and automatically falls back to Python on any binary error or timeout.

Docker Compose defaults to `rust`. Python still prepares the EVE effect graph and the modifier lists; Rust reduces the migrated modifiers and resolves the nonlinear capacitor curve. Final combat, tank, mobility, targeting, and cargo assembly remains Python. The Fittings page labels this boundary as `Rust resources/math + Python effect graph`. Set `EQM_FITTING_ENGINE=python` and rebuild the backend to roll all fitting Rust slices back independently of Planetary Industry.

```powershell
docker compose --profile test run --rm eqm-core-tests
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_fitting_math_parity.py tests/test_fitting_math_engine.py tests/test_fitting_resources_parity.py tests/test_fitting_resources_engine.py
```

### Analytics Rust engine

`EQM_ANALYTICS_ENGINE` controls the shared Analytics summary evaluator. FastAPI and SQLAlchemy retain authentication, privacy/scope enforcement, and database retrieval. Rust owns the deterministic summary calculations: overview cards, organic-versus-coverage change composition, growth and extraction rankings, standing movement, and daily corporation trend series.

- `python` uses the reference Python calculations.
- `shadow` serves Python while comparing the complete Rust result and logging field-level mismatches.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. The `/api/analytics/summary` response includes `engine_requested`, `engine_used`, and fallback or shadow metadata so a live cutover can be verified directly. Set `EQM_ANALYTICS_ENGINE=python` in `.env` and rebuild the backend for an independent Analytics rollback.

### Jump route Rust engine

`EQM_JUMP_ROUTE_ENGINE` controls the jump-capable route search. Python retains SDE and structure reads, ship access rules, docking filters, operational intel, fuel calculations, and map assembly. Rust owns the spatial grid, range graph, avoidance filtering, and shortest-path search used to fill automatic and required-waypoint route segments.

- `python` uses the reference Python route search.
- `shadow` serves Python while comparing every segment with Rust and logging path or distance mismatches.
- `rust` serves Rust routes and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Jump plotter responses include `route_engine` metadata with the requested engine, engine used, segment count, shadow result, and any fallback reason. Set `EQM_JUMP_ROUTE_ENGINE=python` in `.env` and rebuild the backend for an independent route-search rollback.

### Navigation Threat Analytics Rust engine

`EQM_THREAT_ANALYTICS_ENGINE` controls the shared industrial-threat and PvP-intel reducer. Python retains zKill/ESI retrieval, caching, SDE/name/location enrichment, retention, and system access. Rust owns exact-cent destroyed-value totals, deterministic risk scoring, and victim hull, UTC period, attacker/victim organization, location, final-blow hull, and attacker-group-size rankings.

- `python` uses the reference Python reducers.
- `shadow` serves Python while requiring exact parity across every total, score, label, and ranking.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Industrial Threat and PvP Intel responses include engine metadata. Set `EQM_THREAT_ANALYTICS_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### Event Analytics Rust engine

`EQM_EVENT_ANALYTICS_ENGINE` controls deterministic Event reporting. Python retains event permissions, visibility rules, database loading, user and character identity serialization, and detailed attendance rosters. Rust owns range totals and time buckets plus fleet-composition role, hull, RSVP, registration, confirmation, attendance, requirement-gap, and unregistered-RSVP reductions.

- `python` uses the reference Event calculations.
- `shadow` serves Python while requiring exact normalized-contract parity from Rust.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Event Analytics responses expose engine diagnostics, while composition responses retain the same aggregate contract and add diagnostics without moving identity-sensitive roster assembly out of Python. Set `EQM_EVENT_ANALYTICS_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### Planetary Analytics Rust engine

`EQM_PLANETARY_ANALYTICS_ENGINE` controls Planetary production-history aggregation. Python retains scope/privacy enforcement, snapshot persistence, SQL retrieval, SDE names, and extractor/factory projections. Rust owns cutoff prorating, character/product rollups, tier totals, current production rates, product rankings, and privacy-safe top-character selection.

- `python` uses the reference Planetary history calculations.
- `shadow` serves Python while requiring exact normalized-contract parity from Rust.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Planetary Analytics responses include engine diagnostics. Set `EQM_PLANETARY_ANALYTICS_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### Financial Analytics Rust engine

`EQM_FINANCIAL_ANALYTICS_ENGINE` controls deterministic wallet-history calculations. Python retains permissions, corporation privacy policy, SQL baseline selection, wallet-journal enrichment, and identity metadata. Rust owns daily closes, carry-forward corporation/division series, wallet change and growth statistics, income/spending velocity, notable-event ordering, privacy-safe change series, and wealth distribution.

- `python` uses the reference Financial calculations.
- `shadow` serves Python while requiring exact normalized-contract parity from Rust.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Each personal or corporation result includes engine diagnostics. Set `EQM_FINANCIAL_ANALYTICS_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### Bounty Analytics Rust engine

`EQM_BOUNTY_ANALYTICS_ENGINE` controls deterministic bounty reductions. Python retains wallet-journal access control, ESI row retrieval, authoritative tick construction, tax-status filtering, and reporting-timezone bucket preparation. Rust owns summary totals, tax-coverage reconciliation, pilot leaderboards, and timeline aggregation.

- `python` uses the reference Python reductions.
- `shadow` serves Python while comparing the complete Rust result and logging field-level mismatches.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. `/api/bounty-analytics` includes engine metadata and the Bounty Analytics page displays the engine that served the report. Set `EQM_BOUNTY_ANALYTICS_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### Mining settlement Rust engine

`EQM_SETTLEMENT_MATH_ENGINE` controls the deterministic mining-settlement allocator. Python retains ledger access, contribution aggregation, validation, pricing, and persistence. Rust owns exact-cent fixed/share payouts, deterministic largest-remainder rounding, payout ratios, and whole-unit mineral distribution with reserve retention.

- `python` uses the reference allocator.
- `shadow` serves Python while requiring exact contract parity from Rust.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Settlement previews include engine metadata and display which evaluator served the calculation. Set `EQM_SETTLEMENT_MATH_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### Killboard Analytics Rust engine

`EQM_KILLBOARD_ANALYTICS_ENGINE` controls the deterministic Violence Ledger reducer. Python retains permissions, canonical killmail queries, identity matching, SDE/name enrichment, and recent-kill serialization. Rust owns combat KPIs, exact-cent ISK totals, efficiency and damage ratios, hull/geography/opponent rankings, streaks, wingmate pairs, and daily timeline aggregation.

- `python` uses the reference reducer.
- `shadow` serves Python while requiring exact normalized-contract parity from Rust.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Killboard analytics responses include engine metadata and the Violence Ledger displays the serving engine. Set `EQM_KILLBOARD_ANALYTICS_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### SRP Analytics Rust engine

`EQM_SRP_ANALYTICS_ENGINE` controls the deterministic Ship Replacement Program report reducer. Python retains permissions, SQL filtering, reporting-timezone bucket preparation, workflow audit counts, identities, and CSV export. Rust owns exact-cent loss and reimbursement totals, calendar/active-day averages, time series, data-quality counts, twelve breakdown families, and top rankings.

- `python` uses the reference reducer.
- `shadow` serves Python while requiring exact normalized-contract parity from Rust.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. SRP analytics responses include engine metadata and the SRP quality placard displays the serving engine. Set `EQM_SRP_ANALYTICS_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### Battle Reports Rust engine

`EQM_BATTLE_REPORT_ENGINE` controls deterministic engagement reconstruction. Python retains pilot permissions, retained-killmail queries, reporting-window selection, ESI/SDE/name enrichment, report history, and immutable public-share persistence. Rust owns affiliation-connected killmail selection, side-graph conflict resolution, manual pilot/organization override precedence, teams, participants, timeline, composition, totals, and efficiency calculations.

- `python` uses the reference Battle Report builder.
- `shadow` serves Python while requiring exact full-report parity from Rust.
- `rust` serves Rust results and automatically falls back to the complete Python builder on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Battle Report responses include engine metadata and the report footer displays the serving engine. Set `EQM_BATTLE_REPORT_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

### HyperNet economics Rust engine

`EQM_HYPERNET_ENGINE` controls the deterministic HyperNet evaluator. Python retains permissions, manual record entry, database access, character/item/location enrichment, and lifetime portfolio queries. Rust owns exact-cent offer fees, node prices, HyperCore costs, break-even and target pricing, seeded-node probabilities and risk, progress trajectory, buyer exposure/outcomes, and final offer reconciliation.

- `python` uses the reference HyperNet calculations.
- `shadow` serves Python while requiring exact normalized-contract parity from Rust.
- `rust` serves Rust results and automatically falls back to Python on a binary error, invalid contract, or timeout.

Docker Compose defaults to `rust`. Offer and calculator responses include engine metadata, and `/api/hypernet/meta` reports the configured economics engine. Set `EQM_HYPERNET_ENGINE=python` in `.env` and rebuild the backend for an independent rollback.

```powershell
docker compose --profile test run --rm eqm-core-tests cargo test --locked --test analytics_summary_contract
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_analytics_summary_engine.py tests/test_analytics_series.py
docker compose --profile test run --rm eqm-core-tests cargo test --locked --test jump_route_contract
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_jump_route_engine.py tests/test_jump_freighter_alternates.py
docker compose --profile test run --rm eqm-core-tests cargo test --locked --test bounty_analytics_contract
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_bounty_analytics.py tests/test_bounty_analytics_engine.py
docker compose --profile test run --rm eqm-core-tests cargo test --locked --test killboard_analytics_contract
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_killboard_analytics.py tests/test_killboard_analytics_engine.py
docker compose --profile test run --rm eqm-core-tests cargo test --locked --test srp_analytics_contract
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_srp_analytics.py tests/test_srp_analytics_engine.py -k "not migration_graph"
docker compose --profile test run --rm eqm-core-tests cargo test --locked --test battle_reports_contract
docker compose --profile test run --rm backend-tests python -m pytest -q tests/test_battle_reports.py tests/test_battle_report_engine.py
```

The test image is built from the dedicated Docker `test` stage and includes the repository's backend tests. The normal backend and worker continue to use the final `runtime` stage without pytest.

**Fitting Simulator: For Informational Purposes Only.** Still in development and not PYFA-complete; it does not yet provide full feature or calculation parity with PYFA.

Fitting reference evidence lives under `backend/tests/fixtures/fittings/evidence/`. Every external capture records its simulator/profile version, module and drone state, heat/implant/booster assumptions, and display-rounded expected values. The current fleet includes cold All-V and exported Steihl Lianul skill-profile captures from Pyfa 2.68.0 for a Rail Moa, Rapid Light Caracal, Active Armor Vexor, and command-burst Absolution, with the Absolution also cross-checked in the EVE fitting simulator. EQM uses the currently imported CCP SDE as authoritative when a versioned Pyfa capture contains older module attributes; such source-version differences are documented in the evidence instead of being hidden with hard-coded corrections.

After `docker compose up --build`, confirm:

1. The frontend loads and shows API status `ok`.
2. First admin bootstrap or normal login works.
3. EVE SSO can link a character and returns to the frontend.
4. Asset sync populates readable item/location/owner data.
5. Asset filters, CSV export, and Janice copy respect the current filter.
6. Corporation sync pulls eligible corporation assets, blueprints, member metadata, and wallet divisions where scopes allow.
7. Skill sync completes, skills group under real categories, and category SP totals display.
8. SDE import completes and recipes are browsable.
9. Analytics snapshots show totals immediately, but first-observation baselines do not inflate gain widgets.
10. Navigation route planning works from SDE data, and gatecheck details open for route systems.
11. Jump Capable Ship plotting automatically routes through optional required cyno waypoints, calculates fuel, shows station/cyno guidance and kill/activity intel, and maps selectable alternate systems with explicit `NO STATION` and `ONLY RED STATIONS` warnings. Replot through a selected alternate and confirm the original constraints remain; when a required cyno is infeasible, confirm the replacement route renders with a warning naming it.
12. HyperNet Tracker reproduces the eight-node Marshal calculation, keeps seeded nodes separate from organic sales, records buyer-side node exposure, reconciles won/lost bids and completed/expired offers, and reports odds-based and combined realized analytics without claiming ESI HyperNet access.
13. Local Threat accepts a large paste, shows queue progress, and renders top threats as the background job runs.
14. Notifications, private messages, audit log, and permissions behave according to the signed-in role.

## Roadmap

See [Proposed Changes](docs/proposed_changes.md) for the to-do list, for remaining work. [Themes, personal branding and persistent drag-and-drop layouts](docs/appearance.md) are implemented in the 2.0 development build. Local Scan and [D-Scan](docs/dscan.md) are implemented in the 2.0 development build.

- Hardening pass for public testers, including clearer empty states and friendlier setup diagnostics.
- More complete industry planning: owned vs missing materials, procurement options, build readiness, and market pricing.
- Fittings browser for corporation and opt-in personal fittings.
- Expanded analytics platform: custom widget dashboards, report builder, CSV/JSON exports, and longer retention controls.
- More SDE coverage for market groups, dogma attributes, icons, station/system geography, and richer type metadata.
- More durable background job storage for long threat scans, ESI syncs, and scheduled snapshot capture.
- Signed/release APK path after sideload testing stabilizes.
- Deeper navigation overlays for assets, contracts, structures, cyno ranges, and route-specific operational planning.

## Research Acknowledgments

Some EQM feature direction was inspired by research into [EVE Buddy](https://github.com/ErikKalkoken/evebuddy), an MIT-licensed EVE companion application by Erik Kalkoken and its contributors. In particular, its consolidated multi-character views, cross-character discovery, contextual information windows, background updates, and notification model helped inform our thinking. EQM's resulting features—including the Sync & Freshness Center—are independently implemented around EQM's server architecture, permissions, privacy boundaries, and interface rather than copied from EVE Buddy.

See [3RD PARTY SOURCES.MD](3RD%20PARTY%20SOURCES.MD) for source provenance, licenses, validation references, and the project's rules for recording future third-party research or incorporation.

The [PI operation planner](docs/pi-operation-planner.md) adds ESI-priced production comparisons, a Rust colony allocator, saved scenarios, recipe/inventory tools, scouting and original template previews. Solving PI informed the feature research; EQM includes no source code or community layouts from that project.

## License

EVE Quartermaster is licensed under the **GNU Affero General Public License v3.0 or later**. See `LICENSE` for details.

This project is not affiliated with or endorsed by CCP Games. EVE Online and related names are trademarks of CCP hf. EVE ESI data belongs to its respective owners and is accessed through authorized user tokens.

## AI Collaboration Notice

This project is collaboratively created with generative AI. Human project direction, review, testing, deployment choices, EVE domain decisions, and final stewardship remain with the project maintainers.

See [Local Scan, multiple roles, ESI privacy, and SDE totals](docs/local-scan.md) for the 2.0 development features and rollout requirements.

See [D-Scan formats, public reports, base mass and rollout](docs/dscan.md) for the directional scan module.

### Industry and private Inventory Reports (2.0 development)

Industry Reports contain industrial materials, BPOs/BPCs/reaction formulas, jobs and PI, plus finished stock only from explicitly selected NPC-station/Upwell cans or hangars. Public output always hides creator/owner names. Personal ships/modules, fittings and container detail belong in the separate creator-only Inventory Report, with CSV/PDF and no public links. Old unapproved Industry stock is omitted until regenerated. [Policy and storage rules](docs/report-privacy.md).

| Industry stock selection | Private Inventory Report |
| --- | --- |
| ![Select station cans/hangars for finished stock](static/ss/v2.0/industry-selected-storage.jpg) | ![Private Inventory with named owners and fitted items](static/ss/v2.0/inventory-private-detail.jpg) |

### Battle Report management (2.0 development)

Manage saved battles by ownership/corporation, generation dates or selection, with deletion review and creator-only private snapshots. PDFs now include team totals, ship composition, pilots and timeline. [Access rules and migration 0094](docs/battle-report-management.md).

![Saved Battle Report management with synthetic data](static/ss/v2.0/battle-report-management.jpg)

Industry Reports now show **active jobs → blueprints/reactions → stock totals → ownership detail → PI**, including CSV/PDF. Resolved Upwell names are visible while public owner fields remain anonymous.

![Industry Report with jobs first and resolved structure names](static/ss/v2.0/industry-jobs-first.jpg)

### Personal appearance and layouts (2.0 development)

[Customize EQM](docs/appearance.md) with saved palettes/custom colors, a personal banner, draggable panels, and renamed/reordered navigation groups with modules placed where you want them. Admins can upload the default site banner and login background. Keyboard move controls and reset buttons are included; permissions still control access. Industry/Inventory table headers now sort every row before pagination.

![Themes and navigation editor](static/ss/v2.0/appearance-navigation.jpg)

![Draggable overview panels](static/ss/v2.0/appearance-panels.jpg)

![Sortable Industry Report columns](static/ss/v2.0/industry-sortable-columns.jpg)

[Light palette, branding and login captures](docs/screenshots.md#appearance-layouts-and-sortable-reports). Unreleased synthetic previews; deploy matching API/frontend with migration 0095_appearance.

### Quicklaunch navigation shortcuts (2.0 development)

Build a Quicklaunch section at the top of your navbar: **Customize navigation → Add section**, then use its **Add shortcut** dropdown to choose links from any permitted section. Original links stay in place. Reorder or remove shortcut copies and save the layout to your account. [Controls and rollout](docs/appearance.md) · [Editor and mobile screenshots](docs/screenshots.md#quicklaunch-shortcuts).

![Saved Quicklaunch with original Local Scan link retained](static/ss/v2.0/quicklaunch-navigation.jpg)

### Password recovery and complete asset exports (2.0 development)

Recover accounts with expiring single-use links, configurable email delivery and administrator reset controls. Download every matching asset as CSV or an aggregated Janice list while the ledger stays paginated. [Configuration, permissions and rollout](docs/password-recovery-and-exports.md) · [Screenshots](docs/screenshots.md#password-recovery-and-full-asset-downloads).

![Full asset downloads](static/ss/v2.0/full-asset-downloads.jpg)

![Password recovery](static/ss/v2.0/password-recovery.jpg)

### SDE maintenance (2.0 development)

Download and validate CCP’s latest SDE from Settings, optionally import it, or save the archive for later. Worker jobs keep their progress across reloads and prevent concurrent SDE operations. [Setup and limitations](docs/sde-maintenance.md) · [Screenshots](docs/screenshots.md#sde-maintenance).

![Validated synthetic SDE archive](static/ss/v2.0/sde-maintenance-complete.jpg)


### EVE SSO and private Ship Reports (2.0 development)

Sign in with a linked EVE character, or accept an invitation and link your first character through identity-only EVE SSO. Ship Reports show total hulls, counts per type and private ownership/location detail, with CSV and PDF exports. [Setup and privacy](docs/sso-and-ship-reports.md) · [Screenshots](docs/screenshots.md#eve-sso-and-ship-reports).

![Private ship totals and attribution](static/ss/v2.0/ship-report-summary.jpg)

[SSO login](static/ss/v2.0/eve-sso-login.jpg) · [Invite acceptance](static/ss/v2.0/eve-sso-invite.jpg)

### Ship classes, Fleet Commander and history (2.0 development)

Exclude individual hull classes or choose **Subcaps** when generating a Ship Report. Capsules are always omitted, including in old reports. **Fleet Commander** sits below Director, can generate fleet Ship Reports, and unlocks capital hulls in Analytics; lower roles see noncapital hulls only. Track total hulls, distinct types and individual hull-type history from synchronized observations. [Behavior and privacy](docs/ship-filters-and-analytics.md).

![Ship Report class exclusions and Subcaps preset](static/ss/v2.0/ship-class-exclusions.jpg)

![Fleet Commander ship inventory Analytics with all hull sizes](static/ss/v2.0/ship-analytics-fleet-commander.jpg)

[Lower-role noncapital view](static/ss/v2.0/ship-analytics-subcapital.jpg). Actual UI with synthetic data; unreleased source, no production deployment.

### Intel notes and expandable market history (2.0 development)

Edit or delete your own Intel Report notes, with Admin/Host moderation and protection against overwriting another editor's changes. In Market Appraisal, click an item name to expand its latest five regional trading dates, units traded, average/low/high prices and current hub orders. Change the hub inside the summary; data loads on demand and expanded results scroll with the page. [Notes guide](docs/intel-reports.md#editing-and-deleting-analyst-notes) · [Market history guide](docs/market-history.md).

![Expandable market history in a price check](static/ss/v2.0/market-item-history.jpg)

[Intel note controls](static/ss/v2.0/intel-note-management.jpg). Actual unreleased UI with synthetic accounts and market responses; prices are illustrative, not live quotes.

### Intel ship sightings (2.0 development)

Record a pilot's ship and system when opening a dossier, even without an engagement. Leave time blank to use the report-run time, or enter an older UTC sighting. The Timeline retains sighting and posting times separately; sightings add **0 kills and 0 losses**, with separate counts in ship/system and daily summaries. [Sighting workflow and migration 0099](docs/intel-reports.md#non-combat-ship-sightings).

![Intel sighting timeline with current and historical reports](static/ss/v2.0/intel-sighting-timeline.jpg)

[Sighting-entry fields](static/ss/v2.0/intel-sighting-entry.jpg). Actual unreleased UI with synthetic pilots, locations and sightings; no live operational data.

### Intel affiliations and unknown ships (2.0 development)

Record a system and optional UTC time even when the hull is unknown. **Unknown Ship Type** sightings use the silver-bordered question-mark icon and remain separate from combat statistics. Corporation and alliance logos, names and tags sit beside the pilot portrait and link to zKillboard. [Workflow and migration 0100](docs/intel-reports.md#unknown-hulls-and-affiliation-identity).

![Linked corporation and alliance identity beside the portrait](static/ss/v2.0/intel-affiliation-header.jpg)

[Unknown-hull timeline example](static/ss/v2.0/intel-unknown-ship-sighting.jpg). Actual unreleased UI with synthetic names, tags and locations; public EVE logos are visual references.

### Find remembered battles (2.0 development)

Filter saved Battle Reports below the date range by **My Side / Hostile Side**, pilot, corporation, alliance, class and specific hull/object, pilot-count range, and system. Combine detail clues with AND or OR; search all accessible reports before pagination. Battle dates, systems, side counts and hulls help identify the result quickly. [Search rules and examples](docs/battle-report-management.md#find-a-battle-by-remembered-details).

![Hostile capital battle found by remembered details](static/ss/v2.0/battle-search-results.jpg)

[All search controls below the date selectors](static/ss/v2.0/battle-search-controls.jpg). Unreleased actual UI with synthetic battles, including an illustrative 46-versus-312 encounter; not real operational intelligence.

### In-game item links — v2.0 development preview

Open Show Info links through an unsent draft on your own selected EVE character. Owned BPO/BPC links retain the item instance and include synced ME/TE and copy runs. A quiet optional Overview card links to the creator. [Consent and client limitations](docs/in-game-links.md).

![Owned blueprint link preview](static/ss/v2.0/blueprint-client-link.jpg)

[Optional support card](static/ss/v2.0/overview-support-card.jpg). Actual UI with synthetic holdings and mocked game-window calls; unreleased working-tree feature.

### Persistent Local Scan organization colors (unreleased follow-up)

Pick EVE-style colors directly from generated alliance/corporation rows, save rules across sessions, and carry their snapshot into public reports and PDFs. Corporation overrides take precedence over alliance colors; linked Local Scan results in D-Scan use the same scheme. Requires migration `0101_scan_highlight_colors` and matching API/frontend. [Controls and rollout](docs/scan-colors.md).

![Local Scan with persistent alliance and corporation colors](static/ss/v2.0.1/local-scan-colors.jpg)

Optional **Automatic standings colors** uses one of your own linked characters' read-only corporation/alliance contacts, with a saved source and refresh timestamp. Manual rules take priority; utility-role private collection stays disabled. [Standings source and scope details](docs/scan-colors.md#selected-character-standings-source).

![Selected-character standings color source](static/ss/v2.0.1/local-scan-standings-source.jpg)


### Local Scans become Intel history (unreleased follow-up)

Select a system when generating a Local Scan and each resolved pilot gets an **Unknown Ship Type** sighting at the scan's UTC generation time. Intel dossiers opened later can retrieve it. Sightings survive scan-link expiry/deletion, keep private-scan access restricted to the creator, and contribute 0/0 kills/losses. Migration `0102_local_scan_sightings` backfills surviving saved system-tagged scans. [Behavior and rollout](docs/intel-reports.md#local-scans-feed-the-sighting-timeline).

![Local Scan sightings in the Intel timeline](static/ss/v2.0.1/local-scan-intel-timeline.jpg)

Actual unreleased UI with synthetic pilots/systems; no live operational data. [Generation explanation](static/ss/v2.0.1/local-scan-intel-generation.jpg) · [Mobile](static/ss/v2.0.1/local-scan-intel-mobile.jpg).


### My Journey — private New Eden travel map (unreleased follow-up)

Pick the characters you want to track, log observed system visits at a 15-second sampling target, and replay your route on a pan/zoom map. See per-system visit totals, your selected character's imported killmails and current stored assets, and collection gaps. History stays private to your account, with pause/erase controls and explicit minimal EVE SSO consent. [Usage, limits and migration 0103](docs/journey-map.md).

![Private journey map with visit and context markers](static/ss/v2.0.1/journey-map.jpg)

[Opt-in and sampling controls](static/ss/v2.0.1/journey-controls.jpg) · [System context](static/ss/v2.0.1/journey-system-context.jpg) · [Mobile map](static/ss/v2.0.1/journey-mobile.jpg). Actual unreleased UI, synthetic route/holdings/combat and public CCP coordinates; no live location tracking was performed.


### Matchups — PvP Knowledgebase

Open **Intel → Matchups** to browse published ships by CCP subclass and name or start from a D-Scan. Hull cards show weapon bonuses and base shield, armor and hull resistances. Research public zKillboard loss fits to see fitted modules and charges, estimated stats and possible counter hulls with suggested equipment. [Matchups guide](docs/matchups.md).

Use **Open in Fittings** to preview a loss fit and create an editable private draft with its recorded slots, charges, and drones. [Fittings preview](static/ss/v2.4.0/matchups-loss-preview.png) · [Imported draft](static/ss/v2.4.0/matchups-loss-draft.png)

![Onyx base resistances and the sorted heavy interdictor subclass](static/ss/v2.2.1/matchups-ship-catalog.jpg)

[Example fit and counters](static/ss/v2.2.1/matchups-loss-fit.jpg) · [Mobile catalog](static/ss/v2.2.1/matchups-catalog-mobile.jpg).


### Expandable analytics throughout EQM (unreleased follow-up)

Analytics categories/results now start in collapsed, keyboard-accessible panes across the main Analytics page, Journey, Bounties, Killboard, SRP, Events and private HyperNet analytics. Expand the groups you want to inspect. Journey analytics is also available directly on Analytics with its own pilot/UTC date controls; it stays private to your account and requires Navigation access. Existing filters, exports and privacy controls remain available. [Behavior and coverage](docs/analytics-panes.md).

![Analytics categories collapsed by default](static/ss/v2.3.0/analytics-platform-collapsed.png)

### My Journey analytics (unreleased follow-up)

Rank systems most visited, ship types most flown, recorded hulls with most imported kills, kill locations, lost hulls and pilots by observed jumps. Compare one pilot or all your account's linked pilots across selected UTC dates or all stored history. Choose observed visits or confirmed span for travel ship-use rankings; combat hull positions and bars use kill/loss counts independently. Drill into a pilot from the leaderboard. Full-scope SQL aggregates remain complete when replay rows are limited. Travel is sampled; combat uses existing imports with separate permissions. No new migration or ESI scope. [Definitions and coverage](docs/journey-map.md#journey-analytics).

![Journey analytics with synthetic account-private travel and combat](static/ss/v2.3.0/journey-analytics-desktop.png)

### My Journey — optional hull history (unreleased follow-up)

Opt a linked character into **Record ship types** with minimal read-only ship consent. See hull icons/names beside recorded timeline entries and the current replay position; same-system hull changes add replay steps without increasing system visits. Earlier/location-only observations remain Unknown hull. Account-private, with the existing pause/erase controls; no ship names or individual ship IDs retained. Requires migration **0104** after 0103 and matching API/frontend. [Controls, limits and privacy](docs/journey-map.md#optional-ship-types-and-hull-icons).

![Journey timeline with sampled hull types and icons](static/ss/v2.0.1/journey-ships-timeline.jpg)

[Opt-in controls](static/ss/v2.0.1/journey-ships-controls.jpg) · [Replay hull badge](static/ss/v2.0.1/journey-ships-replay.jpg) · [Mobile timeline](static/ss/v2.0.1/journey-ships-mobile.jpg). Actual unreleased UI, synthetic accounts/routes/hull observations; no live EVE consent or ship tracking performed.


### Visual direction studies — not released interfaces

The [Command Desk prototypes](docs/design/command-desk/README.md) explore three compositions: a tighter Overview, an evidence-led Intel dossier and a numbered Industry manifest. They use fictional data and original vector artwork; they do not change the current application. The three palettes and compact rows are available across the studies.

![Refined Overview study](static/ss/design-studies/command-desk/overview-refined.jpg)

![Intel dossier study](static/ss/design-studies/command-desk/intel-dossier.jpg)


### Unreleased: choose your desk

The [first Command Desk integration](docs/command-desk.md) adds an opt-in shell and Overview backed by the existing data/actions. **EQM-Classic** remains the default and can be selected at any time. The interface choice follows your account; colors, branding, navigation and saved panel arrangements stay yours. Intel/Industry studies above remain prototypes, not integrated replacements.

![Implemented interface selector](static/ss/v2.0.1/command-desk-selector.jpg)

![Implemented Command Desk Overview with synthetic holdings](static/ss/v2.0.1/command-desk-overview.jpg)

### Alliance member corporations — unreleased follow-up

Alliance collection now checks every listed corporation's public ESI member count and saves the census for monitoring. Expand **Alliance member corporations** for logos, CEO portraits/names, counts and a short synopsis, followed by the full public profile and latest cached zKill counters. Search by name/ticker/CEO, sort by size/name, and open a full corporation Intel dossier. Daily monitoring refreshes the same roster; missing counts remain unknown.

![Expandable alliance corporation intelligence — synthetic development capture](static/ss/v2.0.1/alliance-corporation-expanded.jpg)

[Corporation list](static/ss/v2.0.1/alliance-corporations.jpg) · [Mobile](static/ss/v2.0.1/alliance-corporations-mobile.jpg) · [Behavior and rollout](docs/intel-reports.md#alliance-member-corporations). Uses migration 0105 already required for membership monitoring; no additional migration or ESI scopes. Actual unreleased UI with fictional data; not a deployment.

### Market-run Receipts — unreleased follow-up

Paste market purchase transactions and produce an itemized receipt with full/partial quantity exclusions, a separate credit, hauling fee, actual fuel charges and a route. Plan gate legs from EQM's imported map or enter JF/cyno stops manually. Save private by default, optionally share an expiring anonymous/character-attributed link, and export branded PDF/CSV. Market access is sufficient; no wallet scopes or new migration.

![Market-run receipt — actual UI with fictional purchases](static/ss/v2.0.1/receipt-public.jpg)

[Guide and limits](docs/receipts.md) · [Cost controls](static/ss/v2.0.1/receipt-cost-controls.jpg) · [Sample PDF](docs/examples/receipt-demo.pdf) · [Mobile](static/ss/v2.0.1/receipt-mobile.jpg). Unreleased working-tree feature; matching backend/frontend required.

Rounded clipboard unit prices now retain their exact paid totals and show both pasted/effective prices. [Actual synthetic receipt capture](static/ss/v2.0.1/receipt-rounded-price.jpg). Unreleased fix.


### Local Scan capacity (unreleased follow-up)

Local Scan and D-Scan linked local lists support **9,999 unique pilots**, with expanded paste fields and existing batched ESI lookups. Matching backend/frontend deployment is required; no new migration.

![Local Scan with 9,999 synthetic resolved pilots](static/ss/v2.0.1/local-scan-9999.png)


### Full-battle kill discovery (unreleased follow-up)

Use a tracked pilot to locate a fight, then **Find all battle kills** across its systems and editable UTC window. Collect canonical ESI records discovered through zKillboard, see progress/resume/cancel, include kills without the selected pilot, and preserve the expanded scope in team edits and saved public/private reports. Source gaps remain explicit. [Workflow, limits and rollout](docs/battle-discovery.md).

![Full-battle collection with completed progress — synthetic development preview](static/ss/v2.0.1/battle-discovery-editor.png)

### My Journey map controls

Zoom around the pointer, drag to pan, or use touch/keyboard controls. **Zoom-and-Follow** keeps the current replay/latest recorded position centered at a close zoom. **Center** recenters once without changing zoom. Manual navigation releases follow; Fit journey and Focus selected remain available.

![Zoom-and-Follow active — actual UI with a synthetic route](static/ss/v2.3.0/journey-follow-desktop.png)

[Controls and verification](docs/journey-map.md#map-controls) · [Mobile](static/ss/v2.3.0/journey-follow-mobile.png) · [Capture provenance](static/ss/v2.3.0/capture-receipt.json). Unreleased 2.3 follow-up.

### My Journey movie exports

Create a **1080p GIF or MP4** from selected character visits: start with the whole journey, zoom in and follow the route at one visit per second, pause to list imported kills/losses, then zoom back out. Observed ship types, UTC dates/times, EQM branding and the export date stay in the film. Generate locally with progress/cancel, preview and desktop-browser download.

![My Journey export — actual UI and generated synthetic combat preview](static/ss/v2.1/journey-export-desktop.png)

[Timing, combat matching, limits and browser support](docs/journey-map.md#gif-and-mp4-exports) · [1080p engagement frame](static/ss/v2.1/journey-export-engagement.png) · [Mobile controls](static/ss/v2.1/journey-export-mobile.png) · [Capture provenance](static/ss/v2.1/capture-receipt.json). Source follow-up only; matching API/frontend rollout is required. Android WebView saving is not included.

### Sync All reliability

Keep token-rotation writes out of long sync transactions to prevent the captured API lock stall. Gateway errors now use readable notices, and temporary failures when checking an existing Sync All job retry with bounded backoff without starting a duplicate sync.

![Actual Characters page: the existing synthetic sync recovered after a 504 status response](static/ss/v2.2.1/sync-gateway-recovered.png)

[Root cause, validation and rollout](docs/sync-reliability.md) · [Readable gateway notice](static/ss/v2.2.1/sync-gateway-message.png). Requires matching backend and frontend builds.

### My Journey segmented exports

Export the selected UTC dates or a character’s **entire recorded journey** as numbered 1080p GIF/MP4 clips. Each part continues at the next visit or engagement page, up to **500 visits / ten minutes / 128 MiB** per file. Long engagements continue without replaying the visit; oversized files split automatically. Save to a desktop folder or download one clip at a time, with a JSON export index and preserved partial results.

![Entire journey: 501 synthetic visits saved in two consecutive parts](static/ss/v2.2.1/journey-segments-complete.png)

[Scopes, continuation and browser support](docs/journey-map.md#segmented-and-entire-journey-exports) · [Engagement continuation](static/ss/v2.2.1/journey-segments-continuation.png) · [Download preview](static/ss/v2.2.1/journey-segments-download.png). Owner-only paged loading includes visits beyond the replay cap. Requires matching API and frontend builds.

### Journey combat rankings (v2.4.0 correction)

Journey analytics on Analytics and Journey now ranks and graphs **Recorded hulls with most kills** by imported kills. **Ship types most lost** uses imported losses. The visit/span selector applies to most-flown travel hulls; kill/loss counts determine combat card positions, labels and bar lengths. [Definitions](docs/journey-map.md#journey-analytics).

![Journey combat hull rankings use kills and losses with span selected](static/ss/v2.4.0/journey-combat-counts-analytics.png)

Intel Reports can explicitly pull up to **10 zKill pages** (up to 2,000 distinct references) for any supported target, with overlap deduplication, visible coverage counts and retryable partial results. [Pull details](docs/intel-report-builder.md#pull-recent-zkill-evidence).

![Intel Reports ten-page pull coverage — synthetic v2.4.0 preview](static/ss/v2.4.0/intel-reports-ten-pages.png)

### Pilot combat dossiers and association filters

Unreleased v2.4.0: saved Intel dossiers can filter recurring co-attackers by fight size and shared UTC days, rank repeated-day associations, and download a combat-only Markdown dossier. A visible notice distinguishes public combat observations from online hours, absent records from inactivity and associations from proven relationships. [Guide](docs/intel-reports.md#association-filters-and-combat-dossier-downloads).

![Synthetic development preview of pilot association filters and visible evidence limitations](static/ss/v2.4.0/intel-pilot-associations.jpg)

**Selective EVE calendar import (v2.4.8):** [Preview, select and enrich](docs/calendar-import.md).

![Read-only EVE calendar preview](static/ss/v2.4.8/notifications/calendar-import-desktop.png)

**Next scheduled-event carousel — next-release preview:** Hover over the header event card to browse up to five permitted scheduled events, or use its arrows. Touch/keyboard controls, pause/resume and reduced-motion support included. [Details](docs/event-carousel.md).

![Header event carousel — actual synthetic preview](static/ss/v2.4.8/event-carousel/carousel-desktop.png)


## Attribute remapping instructions — 2.5.3

Included in hotfix 2.5.3. Remapping now separates the fixed 17 Base Points from green Remappable points. Results say Increase by N, Decrease by N, or No change, and provide each final green-point setting. A selected accelerator is only used to recover current points after an explicit already-active assertion and review.

![Attribute remapping changes — synthetic demo](https://raw.githubusercontent.com/n00bgames/eve-quartermaster/main/static/ss/v2.5.3/attribute-remapper/attribute-remapper-active-accelerator-desktop.png)

[Desktop/mobile capture provenance](static/ss/v2.5.3/attribute-remapper/capture-receipt.json)


## PI network and product chains — EQM 2.7

An account/pilot overview, icon-rich planet-resource matrix with independent SDE/reported sizes, and an SDE recipe explorer with horizontal dashed-link chains and per-item ESI prices. Released in 2.7.0. Captures use actual components with synthetic accounts, surveys and prices.

![PI colony overview](static/ss/v2.7.0/pi-network/colony-overview-desktop.png)

![Horizontal PI chain](static/ss/v2.7.0/pi-network/single-chain-desktop.png)

[Overview](docs/pi-network-overview.md) · [Product chains](docs/pi-product-chains.md) · [Sizes and imports](docs/pi-resources.md#reported-sizes-and-the-resource-matrix-27) · [Gallery](docs/screenshots.md) · [Release notes](docs/releases/v2.7.0.md).

## Nearby PI planets and direct CSV import — 2.7.1

P0 resources in Product Chains open a planet finder using your EQM main character or another of your own linked pilots. Filter by gate range/richness, distinguish unsurveyed planets, use a manual origin, and explicitly send the system to the selected character's EVE route. Planet Resources now exposes Download CSV template and Import CSV/TSV in the toolbar; imports still require review and Apply. Existing Navigation permissions and effective EVE scopes apply. Released in 2.7.1.

![Nearby resource planets — synthetic source preview](static/ss/v2.7.1/pi-nearby/nearby-planets-desktop.png)

[Finder guide](docs/pi-product-chains.md#nearby-planets-for-a-p0-resource-271) · [CSV guide](docs/pi-resources.md#direct-csv-template-and-import-controls-271) · [Preview notes](docs/releases/v2.7.1.md) · [Gallery](docs/screenshots.md)


### EQMBot PI resource intelligence - 2.7.3

Rank nearby eligible planets with `/eqm planets near:Dudreda resource:Base Metals jumps:10 count:6 public:true`, or get an exact planet's full resource list. Defaults remain private; explicitly public replies use only cached community/SDE data and a separate scope. Includes distances, provenance/staleness, zero versus unknown and complete TXT/JSON attachments. After updating, re-register commands and explicitly select the public-key scope for public planet replies.

![EQMBot planet search - unreleased synthetic formatter preview](static/ss/v2.7.3/pi-resources/planets-desktop.png)

[Behavior and operator steps](docs/releases/v2.7.3.md) · [API contract](docs/integrations-v1.md#detailed-pi-resource-lookups---272) · [Gallery and capture provenance](docs/screenshots.md#eqmbot-pi-resource-intelligence---272)


### Faction warfare timer · 2.7.12

Under **Characters → Faction warfare**, enter a pilot’s retirement time in UTC or find a retirement prompt in selected English Gamelogs. The [direct enlistment timer](docs/screenshots.md#faction-warfare-timer) shows both EVE and local time.

![Direct enlistment countdown for a fictional character](static/ss/v2.7.12/fw/timer.png)

### Start a timer from Commander · 2.7.12

After retiring in EVE, click **FW retired** next to **Pilot names**, choose the pilot and select **Open timer in EQM**. Confirm with **Save timer** in your browser. The [countdown](docs/screenshots.md#commander-retirement-button) starts from the first click. You can adjust the time under **Characters → Faction warfare**.

![Commander pilot picker and retirement time](static/ss/v2.7.12/fw-commander/dialog.png)
