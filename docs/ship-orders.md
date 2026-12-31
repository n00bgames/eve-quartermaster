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

Operator note: the standalone migration `0126_ship_orders` follows `0124_shared_inventory`. No new ESI scope is required.
