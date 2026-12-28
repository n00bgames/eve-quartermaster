# Ships

Available in EQM 2.7.13. **Ship Reports** remains available for snapshots and exports.

1. Open **Character Functions → Ships**. Choose one of your linked pilots. **Reload ships** reads the last synced asset inventory. For changes made in EVE, sync assets first.
2. Expand a facility or search for a facility, hull or ship class. Empty hulls appear first. **Has contents** means the inventory links another item to the hull, including modules, rigs, cargo, drones or other ships. An empty hull may be assembled or packaged. A location that cannot be traced to a station or structure is shown separately and cannot be listed.
3. Set a percentage between 1% and 200%. The default is **100% of Jita Sell**. Sell uses the lowest sell order for a single hull at Jita 4-4. Buy uses the highest single-hull buy order at that station. Split uses the midpoint. The module uses public ESI orders and caches quotes for two minutes. ESI can also cache market data. A quote is indicative and excludes fittings and contents.
4. Select hulls at one facility and enter quantities. The unit price is rounded to two decimals before multiplication. Override an individual price in the draft, including when a quote is missing. Changing the basis or percentage clears manual overrides.
5. Choose **Create Exchange draft**. EQM checks the selected pilot’s latest stored quantities at that facility, then fills in the linked seller, location, hulls and asking price. A single row creates individually available units. Multiple rows create one complete lot. Remove contents before delivery. Check the saved draft in **Corporate Exchange** and publish it there when ready.

The module requires Assets access. Market and Corporate Exchange permissions govern quotes and listing creation. Only pilots linked to the signed-in account are offered. Creating a draft does not reserve stock, post a game order or create an EVE contract.
