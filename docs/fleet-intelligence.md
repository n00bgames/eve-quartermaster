# Fleet intelligence · 2.8.0 development preview

**In development. Use as an intelligence signal only.** Verify the supporting evidence with current scouting.

Choose **Intel → Intel Reports → Run / share a report**. Select Corporation or Alliance, resolve the target and press **Run report**. This opens the retained public evidence immediately. For analysts who can write, the browser also requests missing public history. This creates a public-data dossier in the restricted Intel workspace if necessary. Archived dossiers must be restored explicitly. Opening a link, viewing a dossier, reading through the integration API or opening a saved snapshot does not start a backfill.

The main report follows **From** and **Through**. The fleet assessment always covers the 180 days ending at the same exclusive UTC cutoff. Today ends at generation time. A shorter main report still includes the 180-day assessment. Character and system reports keep their 90-day limit. The separate dossier overview also shows the assessment for organizations.

## Reading the assessment

- **Overview** compares the last 180, 90, 60 and 30 days. The six bars are independent 30-day periods, oldest first. Each killmail belongs to its own time period. Engagements count when they start. The oldest and newest fights can be incomplete at the edges.
- **Compositions** groups fights by the hull with a strict majority of observed non-support pilots. Mixed fleets remain mixed. Each pilot contributes one hull, chosen by appearances and then lowest type ID on a tie. A solo appearance is excluded from the group denominator. Counts, median ship quantities when present, ranges, evidence links and frequent pairs help distinguish a recurring composition from a single unusually large fight. Pairs require two engagements and use up to 24 common hull types per fight. Results include eight historical leaders and up to eight more groups ranked by recent appearances.
- **Changes** compare the latest 30 days with the preceding 30. A lead hull must appear at least three times across those periods, with at least five multi-pilot engagements in each and all months checked without an analysis cap. A change of ten percentage points or more is flagged. These descriptive thresholds do not establish statistical significance. Ship classes suggest roles. No fitted tank, range or formal doctrine is asserted.
- **Operations** maps the eight most active systems against UTC hours. Select a row to see its region, space and peak hour. Review victim hulls, structure kills, recurring opponents and co-attackers, and the first observed capital appearances. A capital co-attacker appears on the same killmail. Organizations use the target's entity level and historical affiliations. No diplomatic status is inferred.
- **Engagements** shows the newest 50 reconstructions. Filter for capital or structure activity. Expand a fight for its timeline, observed ships, co-attackers, opponents and ISK, including up to 40 evidence links and 20 hull types. The related zKill link opens an independent system-and-time report. EQM does not publish or save separate Battle Reports for inferred fights.

### How a fight is reconstructed

Killmails arrive in UTC order. A same-system contact needs at least one shared subject pilot or opposing organization and a gap no longer than 30 minutes. A gate crossing needs two shared pilots and a gap no longer than ten minutes. Reconstructed fights last at most six hours. When candidates overlap, the strongest shared pilot and opponent evidence takes priority. Battles, gate camps and unrelated skirmishes can still overlap. Logistics, scouts and surviving ships may be absent. First capital appearance measures elapsed time to a recorded event only.

The fleet section excludes NPC-only evidence. A shared kill counts once with the full estimated victim ISK. A kill within the subject counts as a loss only. The base Intel report retains its original participation counters. Missing values are excluded from known ISK totals and suppress efficiency. Structure kills show participation in destruction, so missed timers, reinforcement attempts and unsuccessful attacks remain unknown.

## Coverage and storage

Monthly collection uses the [zKillboard entity and calendar filters](https://zkillboard.com/api/docs/), newest first. A leased Intel worker fetches one page per turn, reuses shared canonical killmails and fetches missing ESI records in batches of 16 with four concurrent reads. The shared public adapter paces zKill requests and respects backoff. A failed page retains its checkpoint. After three consecutive failures resume from the dossier. The active-job constraint prevents duplicate work for that subject. Only one collection can run per dossier. A different active collection must finish first.

Each month stops at an empty page or 100 pages. Capped months stay partial. Recent and capped months are cached for one hour, older months for seven days. Expand coverage to check the actual cutoff. Checked months indicate that EQM reached the end of the public feed. Missing public uploads cannot be measured.

The general report retains its 10,000-killmail and 250,000-attacker budget. The fleet section reuses complete evidence when possible. Otherwise it divides history by UTC month and bisects overloaded intervals up to twice. Remaining limits are visible. The six-hour cache stores compact monthly evidence and statistics for eligible months, invalidated by count and latest canonical or valuation updates. EQM rejoins contacts across month boundaries for the final report. The local SDE supplies hull groups, geography and gates. Missing metadata can reduce recognition.

Confidence is low for incomplete coverage, fewer than five group engagements, or more than a quarter of victims without identified classes. It rises to moderate at five groups and high at 30 when the other checks pass. Confidence describes sample support. It cannot guarantee future behaviour.

## Sharing and export

Save a snapshot after collection finishes for the broadest evidence. Saving earlier freezes partial results. Public links show only the frozen public projection. Use **Export JSON** for the displayed fleet section, **Export PDF** in the builder for a fresh public report over the loaded dates or the exact saved snapshot, and the dossier Markdown export for a compact summary. The scoped integration API returns the same fleet section in JSON and PDF. [EQMBot](eqmbot.md) attaches both files for corporation and alliance Intel commands. No private notes, character authorizations or Journey records are used. No AI service or new ESI permission is required.
