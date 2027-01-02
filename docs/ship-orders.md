# Industry · Order a Ship

Available in EQM 2.8.2. Each Industry account has a separate queue. Manufacturing access is required for chain planning. Assets access enables the same inventory sources as the existing Blueprint calculator.

## Intake and priorities

1. Open **Inventory & Industry → Industry → Open ship queue** or choose **Order a Ship** in the navigation.
2. Choose **Create public order link** and copy the link. Share it with coalition members. Anyone with the address can submit a request, including someone who received a forwarded link. Pilot and contact details are self-reported. Confirm identity, pricing and delivery directly.
3. The public form lists published ship types from the local SDE. Select a hull, enter 1–100 units and a pilot name, and optionally supply contact and pickup details. The confirmation shows a reference. No login, public order lookup or access to inventory, priorities, plans or other requests is provided.
4. **Pause** temporarily closes intake. **Resume** reopens the same address. **Replace link** invalidates the old address and preserves the queue. Each desk accepts up to ten requests per minute with at most 250 active requests.
5. Use the up, down and move-to-top arrows to set priority. The active list refreshes every minute while visible. Mark orders **Building**, **Ready**, **Delivered** or **Cancelled**. History lists the most recent 100 closed orders by creation date. Reopening one puts it at the end. If another tab changed the order, refresh before editing again.

## Build a chain

Choose **Plan build** on an order. The browser starts with enough runs to satisfy the requested hull count. EQM expands manufacturing activities recursively and combines demand for components shared between branches. Select up to five storage sources, then choose Build, Buy or Exclude in Materials. Selecting a station and a hangar inside it counts overlapping stock once. Build order lists prerequisites before consumers. Pickups and Multibuy support copying lists, with a shortcut to Market when permitted.

Choose the hull or a component. Set ME (0–10%) and TE (0–20%) for its blueprint, or choose a matching available original or copy from the Industry list. Default parts ME and TE apply where no override exists. **Add BPC** records an individual copy with remaining runs, ME and TE. Imported values are editable planning inputs. Copies are used in entry order, with separate job rounding. ME changes per-job material quantities, with a minimum of one unit per run for each ingredient. TE changes job duration only. Sequential time excludes parallelism, skills and facility bonuses.

Without copies, the calculator assumes enough runs. When copies are listed, any uncovered runs are flagged and estimated at ME 0 / TE 0. The plan neither consumes nor reserves inventory or blueprint runs. Check availability before committing multiple orders.

## Missing recipes

Select a material in the table or use the **Hull, component or material** picker. Choose **Enter recipe** to fill a gap or **Edit recipe** to override the current recipe. The same workflow works for a missing top-level ship recipe.

- Select the optional SDE blueprint and enter output per run and base job seconds if known. Missing times are displayed as unknown.
- Search the SDE for each component, or paste up to 100 exact material names at once. Acceptable lines include a name alone, a name followed by a tab and quantity, or `200 x Tritanium`. Values are **base inputs for one run**, before ME. Duplicate pasted inputs are combined. Unmatched names stop the import for correction.
- **Apply recipe** recalculates the chain. Newly introduced inputs with manufacturing recipes expand automatically. Inputs without recipes default to Buy. Add another manual recipe for any of them as needed. Reaction and PI recipes do not expand automatically. Circular and disconnected overrides are rejected. Remove a child override before removing its last parent.
- **Save plan** preserves the order’s choices, copies and recipe overrides. Reopening uses current stock and SDE data. **Restore SDE recipe** removes an override. The shared SDE and actual Industry blueprint records are unchanged.

## Ship jobs and customer access (2.8.3)

**Save plan** links one job to the order. Save a pre-2.8.3 plan once to create its job. Later saves update the same job and keep its tracking link. The Manufacturing ledger records gross hull inputs rounded by copy. Open the plan for the full component chain, current stock and purchases. EQM tracks the work locally. You still install the build in EVE.

**Industry → Ship jobs** lists active builds and shared history. Filter by pilot, hull or reference. Open the plan or change the order status. Starting a linked ledger job sets Building and completing it sets Ready. Mark it Delivered after handoff. Cancel or reopen orders through the queue. Closed private jobs leave the Industry list and remain in queue history subject to its 100-order limit.

On a saved plan, choose **Create customer link** and **Copy customer link**. For multiple jobs in Industry, expand **Share job** or **Manage link** first. Anyone with the URL can read the pilot name, hull, quantity, reference and status for that job, without signing in. No contact information, notes, plans, pricing or other orders are included. Updates reflect builder actions and refresh every minute while visible.

**Replace link** invalidates the previous URL. **Revoke link** stops future access. These controls are independent of public order intake. Closing an order or pausing intake leaves its customer link usable until revoked.

The standalone migration `0128_ship_jobs` follows `0126_ship_orders`. No new ESI scope is required.

## Show selected Industry jobs (2.8.4)

1. If the new jobs have not synced yet, run **Research Projects → Sync all projects**.
2. In **Industry → Ship jobs**, open the saved plan or expand **Manage link** if several orders are listed. Choose **Select Industry jobs**. Use **Reload synced jobs** to pick up newly synced entries.
3. Search by product, installer, job ID or status. Check the relevant jobs and choose **Save selected jobs**. The picker includes accessible character and corporation jobs from the builder's account, active, paused and ready work, recent history from the last 30 days and earlier jobs already selected. Up to 250 jobs may be selected.
4. **Preview** the existing customer link. A read-only frame shows product, activity, runs, status, finish time and last sync. Times are UTC. The tracker checks EQM every minute while visible. EVE data advances on the next Industry sync. The overall order status remains under builder control.

New jobs never appear automatically. Uncheck jobs or use **Clear selection**, then save to remove them. Clearing the list hides the panel. Inaccessible jobs are hidden and saving removes those selections. Selections belong to the order and survive replacing or recreating the customer link. Revoking the link disables the entire customer view.

## Component checklist (2.8.5)

Open **Industry → Ship jobs** and expand **Manage link** or **Share job** if several orders appear. You can also open a saved plan directly. Choose **Component checklist** to see every direct input in the saved hull job, including purchased items. Quantities cover the entire order after hull ME and copy rounding, before stock deductions. Lower-level recipes and stock sources stay private.

Check a line when its full quantity is ready. EQM saves the server time in UTC. Unchecking clears the time and returns that line to Pending. Checking it again records a new time. The progress count tracks component types. It leaves the order status and linked EVE jobs unchanged.

The first check shares the whole list on the job's customer link, including pending lines. Choose **Show on customer link** to share before anything is finished. **Hide from customer** keeps the list private even as you check more items. Anyone with the link can read a shared list. The customer view updates on refresh or its next one-minute check.

Existing linked jobs require no new save. Save plan edits before checking off components. Matching item types and quantities retain their completion times on re-save. Changed quantities and new components start pending. Removed lines disappear.

## Individual builds and invoices (2.8.6)

For a multi-hull order, open the plan and choose **Split into individual builds**. Hull #1 keeps the original BPCs. Each additional hull starts with the same settings and empty copy slots. Switch between numbered ships to change BPCs, ME/TE, and Build, Buy or Exclude choices. Each imported BPC can be assigned to one build. The recipe definitions, stock sources and destination apply to the whole order. EQM allocates stock in hull order. An earlier hull can therefore change the requirements of the next one.

**Save plan** saves all ships together and makes the split permanent. A completed batch component carries its UTC time to every hull if the combined quantity still matches. Changed totals start pending. Within a split plan, a later edit resets only the affected hull lines whose quantities or types change.

In **Component checklist**, set each ship to Queued, Building, Finished or Delivered. The customer link shows each stage, the latest change time and the finished count. Finished and delivered ships both count. Checklist visibility controls the component lists independently. The overall order status and selected EVE jobs are still managed at order level.

### Pricing and sharing

1. Jump to **Invoice** at the bottom of the plan. Buy prices the part directly. Build prices its inputs after ME, BPC rounding and stock allocation. Stock used counts at the same rate as purchased units. Exclude leaves that branch off the bill. Expand **Built components** to see the input cost for each build. These overlapping costs are informational.
2. Choose a hub and the lowest sell, highest buy or buy/sell split. **Pull appraisal** uses EQM’s manufacturing appraisal with SDE item matches and ESI orders. Quotes are unit prices and do not account for market depth. Missing quotes leave existing prices in place. Review the source on each row.
3. Enter flat amounts for BPC packs, labor or other charges. Rename or add rows as needed. Empty amounts are omitted. The same unit prices apply to every ship. The invoice shows materials per hull and charges extras once per order.
4. **Save draft** and **Save plan** save the plan and leave the shared estimate unchanged. The draft recalculates with available stock. **Save & share estimate** saves a fixed copy for the order’s customer link. If needed, choose **Create customer link** above. Changes to stock or market prices never reprice that copy. Use **Update customer estimate** to replace it.

Anyone with the link can see shared prices, quantities, built-component costs, extra charges and totals. Invoice sharing is independent of component checklist visibility. Storage locations, BPC identifiers and unpriced notes stay private.

### Comparing unit prices (2.8.9)

The builder and customer see the same three prices after sharing.

- **Acquisition Cost** is the cost of one unit. Enter stock and planned purchase costs separately. Blank stock costs use the quoted charge. As purchases come in, the purchased row shows the average paid for confirmed units. Actual totals use the exact amounts paid, even if the displayed average is rounded.
- **Market Price** shows the last successful appraisal for each item. Jita 4-4 lowest sell is the default. The shared benchmark identifies the trade hub and price basis.
- **Charge to Customer** sets the estimate. It follows market until edited. An override survives reappraisal. Choose **Use market** to follow current and future quotes again. Zero waives the item.

The difference is 100 × (charge − market) / market. A 304,000 ISK charge against a 320,000 ISK quote is a 5% discount. Above-market charges show an overcharge. A missing or zero quote has no percentage. Existing shared copies without market data keep their original charges. Appraise and update the estimate to add comparisons.

### Stock on the invoice (2.8.7)

Select your stock sources in the manufacturing chain. **On hand** shows the minerals and finished components used from those sources. **To buy** shows the remaining purchases. Each section has its own ISK subtotal. A partially stocked item appears in both sections at one shared unit price. Changing the rate in either section updates both.

For example, if the plan needs 12 plates and you have three, **Buy** bills three from stock and nine to buy. **Build** bills the three stocked plates and the inputs used to make the other nine. The build breakdown is informational. Each unit is charged once.

The customer sees the amounts used from stock. Remaining balances and locations stay private. If stock allocation changes before sharing, refresh stock and review the updated amounts. Older shared invoices keep their combined lines until you choose **Update customer estimate**.

### Estimate and actual purchases (2.8.8)

Choose **Save & share estimate** to fix the quoted prices, stock quantities and other charges. Estimates shared before the stock breakdown was introduced need an update before purchases can be recorded. The customer link shows the estimate and actuals together.

1. Under **Actual costs**, choose or paste a cropped PNG, JPEG or WebP screenshot (up to 5 MB and 20 megapixels). Anyone with the customer link can open the entire attached image. Crop out unrelated transactions and private information.
2. Choose **Read wallet screenshot** to scan locally. EQM suggests matching wallet debits for outstanding items. Check the item, quantity and **total paid** for each row. Use **Add item** for additional lines on the same screenshot. You can also enter amounts manually without a screenshot.
3. Choose **Record & share** to save the purchase. The customer sees it on refresh or the next one-minute check. Partial purchases are supported. Only the remaining units can be recorded.

**Actual so far** includes confirmed purchases, stock at its saved acquisition cost or quoted rate, and other charges (including BPCs and labor) once. Planned purchase costs stay out of this total. Once all purchases are covered, **Final actual total** shows the difference from the original estimate. An order supplied entirely from stock needs no purchase entries.

**Remove purchase** deletes that record and its attachment and recalculates the total. Use it only to correct purchase records. **Hide estimate & purchases** hides both amounts and supporting images without deleting them. Revoking or replacing the customer link disables the previous link’s access to images too.

### Revising an estimate after purchases (2.8.10)

Compare **Estimated total** with the saved **Customer estimate**. **Save draft** keeps edits private. **Update customer estimate** replaces the quote on the existing link and keeps purchases, timestamps and screenshots. The comparison uses the latest shared quote. A hidden estimate stays hidden until you show it again.

When purchased units appear in inventory, the invoice counts them once. For example, if the order needs 150 units, 130 are in stock and 40 were purchased, the invoice lists 110 from stock and 40 purchased. This adjustment leaves the manufacturing stock calculation unchanged.

Each purchased item must still appear in the revised estimate with at least the quantity already recorded. If an item conflicts, review the recipe and sourcing choices for the named material. You can save a private draft while you resolve the conflict.

### Keeping quoted materials and attaching receipts (2.8.14)

For an existing estimate with a stock breakdown, **Keep quoted quantities and stock** is the default when EQM can identify all the original items. It applies your draft prices and fees to the quoted units, even after finished components appear in inventory. The manufacturing chain still uses current inventory. If rates change, the previous per-hull and component breakdown is dated and shown for reference. The new total uses the revised material charges and fees.

Use **Rebuild from current plan and stock** to change the quoted materials deliberately. Expand the material changes to review quantities, additions and removals. If rebuilding would drop purchased inputs, choose **Keep quoted quantities** to update prices safely. **Compare with shared estimate** lists the largest price and quantity changes first. **Save draft** keeps the customer copy unchanged. **Update customer estimate** publishes your revision.

Under **Actual costs**, paste or choose a screenshot. Use **Enter item name** for an item or service outside the list. Matching names count against remaining quoted units. Unquoted expenses appear separately in the receipt and count once toward actuals. If a later quote includes the same item, its receipt follows that material. Review any extra rows the wallet reader finds. For proof of a cost already recorded, use **Screenshot only**. This option also works after the last purchase and leaves costs and quantities unchanged.

The projected total adds remaining purchases at quoted rates to actual costs so far. It is an estimate until every outstanding unit has a recorded cost. The customer can see the entire attached screenshot, so crop private information before sharing.
