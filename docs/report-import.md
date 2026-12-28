# General database importer

Available in EQM 2.7.13.

Open **EQMCom → Import → Choose reports**. Select up to 32 files totalling 64 MiB. Parsing and initial review happen in the browser. Each report has a separate action. The file header or schema determines which handler can process the report. A filename cannot choose a database table or URL.

| Format | Action | Destination |
| --- | --- | --- |
| Pilot observations v1, UTF-8 TXT or TSV | Verify names, review, then import | Private sightings visible in character reports for the observation dates |
| Commander combat v1 JSON, with optional hauling | Save to combat history | Matching linked Journey pilot’s private history, including travel events |
| Commander mining v1 or completed moon v1 JSON | Save summary here | Mining summaries on this device under Import |
| Commander resources v1 JSONL | Open dashboard | In-memory Resources and Statistics for this visit |

Mining summaries use the reported totals and per-pilot breakdown. They do not create settlements or change the EVE ledger. The browser library is scoped to the signed-in user on this browser profile. Clearing site data deletes it. Keep your original files.

## Pilot observations v1

Each file starts with this exact tab-separated header. Include a schema value on every data row. Category and label may be empty. Use an ISO 8601 timestamp in UTC with second precision. Up to 9,999 rows are accepted per file.

```tsv
Pilot name	System name	Observed UTC	Category	Label	Schema
Amber Finch	Jita	2026-12-27T15:00:00Z	Fleet	Training	eqm.observations.v1
```

**Verify names** sends names, systems and timestamps to EQM. Only pilot names go to the public EVE character lookup. Verification does not create sightings. Correct any invalid rows in the source, or uncheck matching names you do not want to include. Verification resets checkboxes. EQM checks names again at import and skips changed or unresolved IDs, unknown systems, future times and duplicates. A matching name does not establish who was present.

**Import verified** requires permission to write sightings. EQM saves the verified EVE character ID, system, available region and observation time privately for the signed-in user. It records the time of import separately. Category and label stay in your file. No public share link, ship identity or combat result is created. Reimporting the same character, system and instant for the same user does not add a second row. Completed batches of up to 500 rows remain saved if a later batch fails.

## Adding a format

Add a versioned decoder to `frontend/src/features/commander/reportImport.ts`, a preview and an explicit action. Use a destination with server-side validation, permission checks and retry handling for any server writes. Add a synthetic fixture to the parser tests. Unknown versions fail closed.
