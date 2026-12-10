# PI colony overview

Status: **Released in 2.7.0**.

Open **Planetary Industry → Colonies & supply**. The existing character, system and planet-type filters apply to the overview. Colonies are grouped by their linked **EQM account** and then by pilot. EQM does not infer which characters share an EVE subscription. Account display names do not act as grouping keys.

The network and account totals show planets, ECUs, installed factories, colonies needing attention, potential gross output value over 30 days and projected stock value. Collapse/expand controls, compact mode, an attention filter and extractor end-date display make larger networks easier to scan. Attention mode hides rows without changing the filtered network totals. **Buildings** expands the existing installation, contents, route and projection detail.

## Reading the columns

- **Extraction:** installed ECU program average per hour while active, heads and expiry. Expired programs contribute zero. Incomplete programs show an unknown rate.
- **Inputs needed / h:** positive configured demand minus local production of that commodity. Estimated stock runway pools the colony's projected commodity inventory and divides by the net deficit. It does not prove that inventory is routed to the relevant processor.
- **Production:** the installed SDE recipe, configured hourly output and running/installed processor count. This is capacity with continuous ingredients, not achieved throughput.
- **Surplus / h:** positive local supply minus configured local demand. It can be hauled elsewhere; these are planning flows, not ESI customs-transfer records.
- **Storage:** projected volume and capacity across launchpads, storage facilities and command centers. Factory input buffers are excluded from this fill percentage. Missing capacity remains unknown.
- **Sizes:** canonical SDE radius and diameter in kilometres plus any visible reported-size observation. A reported size with unspecified basis is never converted into radius or diameter.

## Valuation

**Load price estimates** requests one shared public ESI `/markets/prices/` feed, not one request per planet or commodity. The existing market cache table holds a conditional 20-second lease, upstream expiry and a one-minute error cooldown; requests have an eight-second bound. No transaction is held during the external request. A failed refresh retains an explicitly stale prior snapshot. Missing/invalid average prices are not replaced with adjusted prices or zero.

Prices are universe averages, not a chosen hub's executable orders. Every required commodity must have a valid price for a complete value total. The account/network estimate nets commodity supply and demand across the displayed colonies before valuing positive output, so intermediates consumed elsewhere in that group are not counted twice. These network values need not equal the sum of individual colony values. The 30-day estimate assumes continued extraction resets and full factory inputs. It is **gross output value**, excluding purchased inputs, taxes and hauling, rather than profit or an extraction forecast.

Existing character ownership, corporate-role verification, sync consent and PI visibility remain unchanged. Only authorized characters receive account labels. Reported-size visibility uses the viewer's personal surveys plus shared surveys; another pilot's private survey is not inherited merely because their colony is visible.

## Operations

Deploy matching backend/frontend after migration **0119_pi_survey_size**, which adds two nullable survey-history columns. Existing surveys remain unchanged. Shared average quotes reuse the existing market cache table. No new dependency or EVE SSO scope is required. Included in release 2.7.0.
