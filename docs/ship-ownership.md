# Current ship holdings and Host ownership

Ship Reports count the latest synchronized asset holdings, including packaged stack quantities. Run a complete character/corporation asset sync, then generate a new report to refresh the counts. Saved reports remain snapshots; historical analytics and saved reports are not rewritten by asset cleanup.

Successful complete ESI asset feeds now remove disappeared ESI stock for that owner. Missing/invalid/changing pagination, duplicate IDs, malformed rows or failed imports retain the previous inventory. Manual assets and other owners are preserved. Blueprint and exchange records survive stock removal with their optional asset link detached; a subsequent protected blueprint refresh replaces detached ESI library entries from its own feed. Incoming older snapshots are rejected when a newer successful sync/observation is known. This does not force a global sync or make ESI data instantaneous.

## Host overview

Open **Ship Reports**, select **Host ownership overview**, then **Generate private Ship Report**. The report lists EQM accounts, their linked pilots, hull counts and types, and hull/location detail. Search by account, pilot, hull or location. Search narrows the displayed owner/detail tables; report totals and CSV/PDF exports retain the complete snapshot. Corporation-owned ships are identified as corporation holdings rather than attributed to a particular user. Unassigned/deleted account ownership is labeled accordingly. Coverage is limited to inventory already synchronized into this installation; no additional ESI visibility or new scopes are granted.

The overview is available only to active Hosts and only its creator can reopen/export their saved report. Current Host authority is checked on generation, reopening and export. Removing Host prevents opening old Host reports. Ordinary Ship Reports keep their existing permissions and do not include EQM account attribution.

## Assign Host

As an existing Host, open **User Administration**, find the account and click **Grant Host access**. Existing roles are retained. Alternatively select **Host** in that account's role checklist and **Save roles**. Host is also available when creating an account or invite. Admins cannot grant Host or alter protected Host accounts. Host grants full EQM administration in addition to this report, so select the intended account carefully.

SSO-only and additive Host assignments count for the last-Host safeguard. Account role changes are audited and serialized to protect against concurrent removal of the last Host. This update grants no account automatically and sends no invitations.

No new migration, dependency or ESI scope is needed. Verification covers complete/empty/incomplete feeds, owner isolation/transfers, foreign-key detachment, transaction failure rollback, snapshots, report/export isolation, SSO/additive roles and actual React desktop/mobile interfaces with synthetic data.
