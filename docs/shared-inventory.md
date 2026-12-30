# Shared Inventory · 2.8.1

Open **Inventory & Industry → Shared Inventory**. Both accounts need Assets access. Ask the recipient for the EQM display name shown at the top of this page. If two accounts use that name, enter the account number shown beside it as well.

1. Select **New share**, enter a title and recipient, then choose one linked pilot and one station or structure. Create separate shares for other pilots, locations or recipients.
2. Pick up to ten assembled cans directly in the personal hangar. **Load EVE names** requests their names using the pilot’s existing asset authorization. The owner can identify cans by item ID even if ESI is unavailable. Check each tab label before sharing. It can differ from the in-game name.
3. Optionally enable **Share ships in this hangar**. Check classes to hide them. **Show all classes** lets you exclude classes before they arrive. The capitals and shuttles shortcut selects the currently known groups. Newly introduced classes are visible unless excluded.
4. Select **Preview share**. Check the account name and number, pilot, facility, tab labels and visible items. Select **Confirm share**. A preview alone grants no access.
5. The recipient opens the same module and chooses the inventory under **Shared with me**. Select a tab to browse it. Search by name, size or group. Sort using the column headings. Totals reflect the filtered rows.
6. The owner can **Edit** a selection or **Revoke access**. To change recipient, revoke the old share and create another. Revocation blocks further reads. Previously seen or copied information cannot be recalled.

## Scope and updates

The recipient sees the sender’s EQM display name, share title, pilot and facility names, selected tab labels, sync time when available and stock totals by item type. Only direct non-ship items inside the selected cans and eligible hangar hulls are included. Loose hangar items, nested cans, fitted modules, ship cargo, custom ship names, capsules and corporate assets are omitted. Ship counts include fitted and empty hulls together. Ships inside cans are omitted.

EQM reads the most recent personal asset sync. Refreshing the page reloads that stored inventory. It does not force ESI to refresh. While the module is open it checks for changes every minute and when the window regains focus. A moved or missing can becomes unavailable after sync. A replacement with the same name has a different item ID and must be selected explicitly. Returning the original can restores visibility. Access requires continued ownership and a linked authorization. Revoke the share to end access permanently.

Estimated ISK uses public ESI average prices when the viewer has Market access. Actual market orders and fitted values can differ. A dash marks missing data. Partial totals only include known values. Size and volume depend on available static data.
