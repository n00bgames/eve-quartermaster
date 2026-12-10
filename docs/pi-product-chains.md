# PI product chains

Status: **Released in 2.7.0**.

Open **Planetary Industry → Product Chains**. The browser builds P0–P4 tiers from the current imported SDE schematics, including recipe quantities and cycle times. It does not transcribe recipes or prices from a reference screenshot. Empty/incomplete, duplicated or cyclic recipe data is reported explicitly instead of inventing a chain.

**All product chains** lists the commodity catalog in five lanes, with EVE item icons, unit prices and per-cycle production. Select, hover or keyboard-focus a material to highlight its upstream ingredients and downstream products. The selection remains useful on touchscreens. The search filters commodity names. Planet-type chips highlight resources available on that type and products whose complete P0 supply can be sourced from it; that does not establish that a single colony has enough CPU, power, routes or storage to build the product.

**Single chain** shows the selected item's complete upstream dependencies in horizontal P0→P4 lanes. Shared ingredients appear once. Dashed directional connectors distinguish this view, and selecting a node opens that commodity's recipe as the new focus. The selected-recipe panel spells out input quantities, output quantity and cycle duration. The graph scrolls inside its container on smaller screens.

## Prices

- **ESI universe average** loads once on opening the view, using the same coalesced public price feed as the colony overview. The feed is not rerequested by the existing 30-second colony projection timer. Missing prices remain unavailable, with fetched times and stale labels.
- **Station sell minimum** is optional for Jita, Amarr, Hek, Dodixie or Rens. Choose the basis and request prices. These are the lowest asks at the configured NPC station in a complete ESI regional order snapshot, not a region-wide minimum.
- The UI loads at most nine catalog commodities per sequential batch, with progress and Stop controls. The server validates commodity IDs against its SDE PI catalog, permits three in-flight books and bounds each book at six seconds. It reuses the existing PI market/ESI caches and pagination validation. Failed, incomplete or empty books show unavailable/no-orders, never a fabricated price. Stopping prevents later batches; an already-started request can finish within its server bound.
- Every item retains its own fetch/expiry metadata. Switching hubs clears the previous station's quotes. No values from different hubs are silently mixed. Prices exclude taxes, order depth, hauling and market impact. No order is placed or changed.

The ordinary EQM PI permission is checked before a quote request and again after upstream waits. No character-market token, new SSO scope, Discord registration or integration API capability is added. The station batch route is part of the authenticated web PI tools, not the public integration OpenAPI contract.
