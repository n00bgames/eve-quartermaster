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

## Nearby planets for a P0 resource (2.7.1)

Click any P0 resource in the catalog or single-chain diagram. The nearby-planets dialog defaults to your EQM main character; use its Character selector to choose another of your own linked pilots. A raw material's recipe panel also has a Find nearby planets button. Hover/focus alone does not open the finder or request a location.

Choose a gate range (same system, 1, 3, 5 or 10 jumps) and richest-surveyed or nearest sorting. Only planet types eligible for the selected P0 resource appear. Recorded zero and unsurveyed remain distinct; unknown richness is never invented from the SDE. Personal/shared/community precedence and private survey isolation match Planet Resources. Dates and sources remain visible; community observation dates are unknown. At most 50 results are returned, with the total count and guidance to narrow the range.

The origin is your selected pilot's ESI location at request time, which may itself be cached. Refresh explicitly to check again; the dialog does not track characters in the background or save a new location history. An exact manual starting system works when location consent is missing or ESI is unavailable. Distances use the imported SDE stargate graph, including the origin at zero; they are not a safe-route assessment and do not include cynos or wormholes.

Set destination sends that planet's **system** to the character currently selected in the dialog. It appends a waypoint by default. Check Replace existing waypoints to replace the current route. Nothing is sent by opening the finder, changing character or selecting a planet. The action requires Navigation permission and that pilot's existing effective esi-ui.write_waypoint.v1 authorization; automatic locations additionally require esi-location.read_location.v1. Missing consent explains how to enable the scope and re-link through EVE SSO. No automatic scope grant or consent expansion occurs.

Only the viewer's own linked characters appear, including for Hosts. Tokens never leave the server. The server rechecks PI/Navigation permission, ownership, token revocation and effective scopes after token refresh and upstream waits, including immediately before the EVE write. A destination transport failure reports uncertain delivery and does not automatically retry. Check your in-game route before manually retrying.

New web-only routes under /planetary-industry/resources: GET /nearby-characters, POST /nearby and POST /nearby-destination. They are authenticated/private-no-store and are not public Integration API capabilities. No schema migration or Discord command registration changes.

See the [2.7.1 release notes](releases/v2.7.1.md) and [capture receipt](../static/ss/v2.7.1/pi-nearby/capture-receipt.json).
