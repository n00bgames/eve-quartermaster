# Skill Point History

Open **Skills → SP History**. Choose one of your pilots or **All my pilots**, select **Last 30 days**, **Last 90 days**, **Last year** or **All recorded history**, then adjust the assumed training rate and choose **Update history**. Sync skills in Character Skills to collect a new observation. This view reads saved EQM history, without contacting ESI or requesting additional scopes.

The chart shows cumulative changes in trained SP, unallocated SP and their combined balance. Each pilot begins at zero at their first observation in the chosen period. Adding a pilot with an existing SP balance does not become a gain. Pilot totals, monthly observed changes, the largest observed intervals, and CSV export use the same filtered data. Mobile charts and tables scroll horizontally.

## Reading the numbers

- **Observed SP gain:** `(last trained + last unallocated) − (first trained + first unallocated)`. Applying unallocated SP to a skill moves it between the two balances; it is not counted twice. Negative changes remain visible.
- **Estimated extra SP:** for each pilot, `max(0, observed net gain − ceil(observed hours × assumed SP/hour))`, then sum the pilot estimates. Unused training allowances from one pilot are not assigned to another. The 2,700 SP/hour default is an unboosted Omega reference, not a measured history. Adjust for implants, remaps, accelerators, training gaps and account training availability.
- **Observed pool increases:** sum of positive unallocated-SP changes visible between syncs. Additions applied before the next sync can be missed.

An extra-SP estimate can include injectors, rewards and grants. It is not an injector ledger or injector-item count. Extractions and corrections can conceal additions, and a zero estimate does not prove that no injections occurred. The supplied rate is a scenario assumption; EQM does not know your historical accelerator or implant changes. [CCP: skill injectors](https://support.eveonline.com/hc/en-us/articles/207605005-Skill-Extractors-and-Skill-Injectors), [CCP: skill training](https://support.eveonline.com/hc/en-us/articles/203217062-Skill-Training).

## Coverage and privacy

Only successful direct character skill observations are counted: `character_skills` runs scoped to that same character, excluding category duplicates, failed/future runs and unrelated copied snapshots. The final row at an identical timestamp is used once. Periods begin and end at their actual available observations; no values are interpolated at period boundaries, and no history before the first retained observation is reconstructed. Monthly changes are assigned to the later observation, not the exact earning time. Older snapshots stored unavailable unallocated SP as zero.

This is personal history: the Skills section permission is required, and even staff accounts can select only their own current pilots in this module. Owners may read their retained history after revoking an ESI link or opting out of new syncs. Responses are private/no-store. Requests exceeding 60,000 observations ask for a shorter period or one pilot rather than silently truncating results.

CSV record types distinguish pilot summaries, observed months and the largest intervals; they are separate views and should not be summed together. The training assumption is included, numbers retain their signs, and text is escaped for spreadsheet safety.

## Future recording and upgrade

Existing history stays untouched. Changed trained or unallocated balances are retained even within the usual hourly coalescing window, and unallocated-SP changes now participate in change-based retention. Identical observations and other datasets retain their existing coalescing behavior. This improves future observations without claiming to reconstruct past injections.

Upgrade matching API, worker and frontend. Existing schema 0113, tokens, scopes and data are retained; no migration or new dependency is needed.

![Desktop SP history](../static/ss/v2.5.0/skill-point-history/history-desktop.png)

![Light palette SP history](../static/ss/v2.5.0/skill-point-history/history-light.png)

![Phone SP history](../static/ss/v2.5.0/skill-point-history/history-mobile.png)

Screenshots show the actual React interface with synthetic records. See the capture receipt beside the images.
