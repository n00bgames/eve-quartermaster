# Planet Resources — EQM 2.6

Open **Planetary Industry → Planet Resources** to compare SDE planets and dated resource surveys. Search system, planet, type, constellation or region; filter by planet type, region, exact nearby system and gate jumps, resource, minimum density and survey coverage. Click column headings to sort; unknown values remain last. The complete table scrolls horizontally on smaller screens.

## What the numbers mean

- **Density %** is a survey observation, not a promise of units per hour. ESI and the official SDE do not provide these planet-wide percentages or a live resource heatmap.
- **—** means an eligible resource has no recorded survey; **N/A** means the resource is unavailable on that planet type. An explicitly entered local zero remains a measured zero.
- **Mine / Shared** identifies a local observation. Hover for its survey date and notes; **History** lists the latest 50 visible changes, including cleared overrides.
- **⚡ index · n=…** is eveindustry.net's normalized pooled extraction-output annotation and sample count. It can exceed 100 and is independently sortable. It is not a density percentage or a storm bonus. Existing ESI ECU projections remain in **Colonies & supply**.

## Community coverage and refresh

The fixed anonymous source is [eveindustry.net's public planet feed](https://eveindustry.net/api/planets), an internal, unversioned endpoint with no published integration SLA. Its manually submitted survey values cover only part of New Eden. The December 9, 2026 research snapshot contained 6,318 planets and did not cover Dudreda, Hakisalki, Ansen, Arwa, Arifsdald or Hagilur; local surveys are needed there.

An Admin or Host opening the tab triggers a due refresh, or can select **Check community data**. One persisted cache is shared by all users, with a daily refresh interval, cross-process lease and one-hour retry delay after failure. A normal table GET never contacts the provider or ESI. If the feed is unavailable or structurally invalid, the last good observations remain visible with stale/error information. Individual rows with invalid densities, incompatible resources or conflicting SDE planet types are quarantined and counted; their earlier saved observations retain their original timestamp. Planets missing from a later feed retain their original fetched timestamp. Import time is displayed separately: the source does not supply observation dates.

The importer uses only the fixed HTTPS endpoint, no credentials/cookies, no redirects, a 40-second overall download bound and an 8 MiB decoded limit. Canonical planet identities and resource/type combinations are checked against the local SDE. Unresolved source planets are counted; ambiguous identities are never guessed. The saved 6,318-row research feed matched 6,178 valid planets against the deployed SDE, with 31 unresolved and 109 quarantined rows. No local surveys or colony data are sent to the provider.

## Record or import your own survey

1. In EVE, open **Agency → Resource Harvesting → Planets → Planetary Industry**. Select the planet and hover each available P0 resource's density display. Record the percentages and date you actually checked.
2. Select **Survey [planet]** and enter only checked values, or **Paste surveys** to paste CSV/TSV from a spreadsheet. Version 2.7.1 adds **Import CSV/TSV** directly to the toolbar and renames the download **Download CSV template**, producing an actual comma-separated .csv header. Use `System, Planet, Base Metals, …` or `Planet ID, Resource, Density`. Planet numbers may be Roman or numeric; optional `Observed On` and `Notes` columns override the form defaults per row.
3. Choose **Personal** (default) or, if permitted, **Shared**. Enter a survey date and optional notes. Blank cells preserve earlier observations. Each planet/resource may appear once per import; maximum 1,000 rows.
4. Select **Preview survey changes**, inspect the resolved planets and values, then **Apply reviewed surveys**. Editing invalidates the preview. Previews expire after 15 minutes and cannot overwrite an intervening edit in the same scope; reload/review again if needed.

Priority is **your personal observation → shared observation → community observation** for each resource. New edits become the current observation for that scope, even if you enter an older survey date; inspect History before replacing a newer survey. Community refresh cannot erase local observations. **Clear personal/shared override** restores inherited values and appends a history entry rather than erasing the record.

PI access is required throughout. Members may edit their own personal surveys; Officer and higher roles may edit shared surveys; Admin/Host may refresh the community cache. Custom/additive roles use the existing effective-role checks. Even Hosts do not see other users' personal survey records. No new ESI scope or automatic sharing of private colony locations/yields is introduced.

Resource hotspots deplete and regenerate. There is no compulsory every-reset resurvey schedule; recheck relevant planets when choosing colonies, moving extractors or investigating declining output. Survey comparisons complement the in-game heatmap and ESI projections.

## Deployment and validation

Apply migration **0116_pi_resources** after 0115 and deploy matching backend, worker and frontend **2.6.0**. Four additive tables store the community cache/state, survey history and expiring previews. Android **2.6.0 / build 48** is rebuilt with the existing signing certificate. No new dependency or ESI scope.

Coverage includes malformed imports, scope/owner isolation, stale previews, atomic application, overrides/history, bounded anonymous transport, cache failures/coalescing, migration round-trip and actual React desktop/mobile workflows. Synthetic screenshots are in the [gallery](screenshots.md). Seven existing `test_pi_character_scope.py` failures reproduce unchanged on the 2.5.3 baseline; this release preserves that existing permission behavior. Native-engine tests requiring an unavailable extension are explicitly skipped by their existing fixtures.

## Reported sizes and the resource matrix (2.7)

The preview adds planet-type chips, SDE resource/planet icons and fixed 0–100% density shading. Percentages remain visible; unavailable resources, unobserved values and measured zero remain distinct. SDE radius and diameter are separately labelled in kilometres and sortable. A third sortable Reported size (km) column preserves a supplied size without treating an unspecified number as radius or diameter.

The [blank CSV header](../static/templates/eqm-pi-survey-template.csv) and in-app template include Planet Type, Reported Size km, Size Basis, all 15 P0 columns, Observed On and Notes. Use unspecified, radius or diameter as Size Basis. A single Radius km or Diameter km input column also works. Conflicting size columns/bases are rejected. Quoted thousands separators are accepted. Sizes must be finite, positive and at most 10,000,000 km; they never overwrite SDE geometry.

Choose a CSV/TSV file in Paste surveys, or paste its text. Enter a date and retain provenance notes when copying a table with an unknown original observation date. An import date does not establish a fresh in-game survey. Preview resolves identities/types against the local SDE and displays values and sizes before saving. Blanks preserve readings, including size; zero is an actual 0% density. Size-only updates work. Later density-only updates do not erase a prior size.

Size history has the same personal/shared precedence and visibility as resource observations. Clear override relinquishes density and size in that scope, restoring inherited values without erasing history. Other users' personal sizes remain private, including from Hosts. Colony rows show only the viewer's visible size observations.

Requires migration 0119_pi_survey_size after 0118: two nullable survey-table columns, reported_size_km and size_basis. Matching backend/frontend are required to retain sizes; older deployments ignore unrecognized CSV metadata columns. Existing readings/previews remain compatible. Included in 2.7.0. Survey imports remain an explicit user action.

## Direct CSV template and import controls (2.7.1)

1. Choose **Download CSV template** in the Planet Resources toolbar. It downloads eqm-planet-survey-template.csv as text/csv, with quoted comma-separated headers: System, Planet, Planet Type, Reported Size km, Size Basis, all 15 P0 resources, Observed On and Notes.
2. Fill one row per planet. Use numeric or Roman planet numbers, percentages from 0 to 100, and unspecified when the reported size's basis is unknown. Leave unchecked values blank. Include the date actually observed; when copying old data, retain its provenance and do not treat the import date as a fresh survey.
3. Choose **Import CSV/TSV** in the toolbar. The file opens in the editable survey editor. Pasting and the editor's file chooser remain available. File reading alone does not preview, save, refresh community data or share anything. Files must be smaller than 1 MB.
4. Set visibility/date/notes, then **Preview survey changes**. Check the SDE-matched identities, resources and sizes before **Apply reviewed surveys**. Existing 1,000-row, validation, permission, conflict and history rules are unchanged.

CSV may identify planets with System + Planet or Planet ID. Blank readings and sizes preserve earlier values; zero is a measured density, not an empty value. Personal remains the default. Downloading a template is available to PI viewers; importing requires the existing personal/shared edit permissions. The actual browser-downloaded CSV was filled with synthetic data and round-tripped through EQM's real backend parser, including quoted sizes/notes and zero/blank distinctions.
