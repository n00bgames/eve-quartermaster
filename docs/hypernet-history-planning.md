# Plan an offer from HyperNet item history

Open **Item bid history** from a bid card, bid table row or seller offer detail. Scroll to the bottom and click **Plan Or Record Item Based Off This Item**. A new offer form opens with the original item type ID/name, price paid and location already filled in.

For a bid, **Price paid / acquisition cost (ISK)** uses the opened bid’s total recorded spend. Other bids, including losses, are not added; the recorded prize market value is not used as a purchase cost. Changing the history character filter or paging through history does not change the source record shown in the footer. For seller-offer history, the original acquisition cost and quantity are carried over together.

Review and edit the values, enter the new offer’s total price, nodes and any other details, then save a draft or active record. The button itself saves nothing and does not create an in-game offer. Seller selection follows the normal eligible-character default. Dates are fresh, progress starts empty, and cancellation clears the prefill for subsequent ordinary offer creation. Existing HyperNet pause and linked-character eligibility checks still apply.

No new API endpoint, schema migration, dependency or ESI scope is required. Verification uses the actual React tracker/history/form in headless Edge with synthetic bid records, including edited submission, missing locations, zero spend, table and seller-detail entry points, cancellation, paused accounts and mobile layout. No private account or EVE-writing request is involved.
