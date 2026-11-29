# Jump fatigue in the jump plotter

**Available in EQM 2.4.6.** The feature and fresh Android build 38 are included in this release.

Plot a route in Navigation's **Jump Capable Ship Plotter**. The calculator uses
that route's actual legs, distances and plotted ship, including alternate-cyno
replots. An unsubmitted change to the Ship dropdown does not change the existing
route's fatigue profile.

1. Set **Plan starts (EVE / UTC)**, or select **Plan from now**.
2. Enter the remaining blue fatigue and red activation timers **at that start time**,
   in minutes. Decimal minutes are accepted. Zero means the timer is clear.
3. Choose the earliest-jump strategy or wait for blue fatigue to clear before every
   jump. Optional extra waits are added between jumps after the required wait.
4. Read total waits before arrival, arrival time, both arrival timers, and the
   next legal jump time. The table lists every leg, wait, pre/post-jump fatigue
   and activation cooldown. It scrolls horizontally on small screens.

Inputs survive replots, loading, alternate selection and collapsing the plotter.
Invalid or empty timer fields suppress results until corrected. Dates and output
times use UTC, including across midnight, regardless of the browser's time zone.
These are manual planning inputs; EQM does not import live character timers or
silently treat an unentered timer as zero.

## Calculation

For each jump, let `d` be its distance in LY multiplied by the hull's fatigue
distance multiplier. Let `f` be the blue timer remaining in seconds **after**
waiting at the previous stop but **before** this jump:

```text
new red seconds  = min(1800, max(60 × (1 + d), f / 10))
new blue seconds = min(18000, max(600, f) × (1 + d))
```

Both timers decay with elapsed waiting time. The red timer is determined before
the jump adds new fatigue. Hull reduction affects only the distance term, not
the fixed `+1`:

| Plotted ship | Distance multiplier |
| --- | ---: |
| Jump freighter or Rorqual | 0.1 (90% reduction) |
| Black Ops | 0.25 (75% reduction) |
| Combat capitals | 1 (full distance) |

The final destination's cooldown is shown separately and is not added to the
time needed to arrive. The earliest strategy is a lower-bound schedule of timer
waits, **not a complete travel ETA**: warp, undocking, jump animations, cyno setup,
capacitor recovery and other movement are omitted. Extra wait can budget time
between legs. The clear-blue strategy deliberately takes longer.

Scope is the selected ship's **own jump drive**. Stargates, Ansiblexes, portals,
conduit passengers and fleet members with other bonuses are not simulated.
The existing route, fuel calculations and route-engine selection are unchanged.
No database migration, API change or additional ESI scope is needed.

## Sources and verification

- [CCP timer guide](https://support.eveonline.com/hc/en-us/articles/212726865-Jump-Activation-Cooldown-and-Jump-Fatigue): current five-hour blue and thirty-minute red caps.
- [CCP Phoebe final rules and worked examples](https://www.eveonline.com/news/view/phoebe-travel-change-update): formulas, distance-only reductions and examples. The historical thirty-day cap and old Black Ops bonus on that page are superseded.
- [CCP March 2018 changes](https://www.eveonline.com/news/view/sovereignty-warfare-and-jump-fatigue-changes-coming-in-the-march-release): reduced timer caps.
- [CCP Lifeblood notes](https://www.eveonline.com/news/view/patch-notes-for-eve-online-lifeblood): Marshal's 75% Black Ops fatigue-distance reduction.
- CCP dogma attribute `1971` (`jumpFatigueMultiplier`) and public ESI type data are used to check representative hull profiles.

Regression coverage includes CCP's three-jump capital and Ark examples, current
caps, all supported hull profiles, initial timers, extra waits, clear-blue waits,
fractional distances, invalid inputs, UTC rollover, empty routes and replots.
Browser checks use the actual plotter with a synthetic route adapter; they do not
exercise production ESI, SSO or compare timers inside the EVE client.

## Development captures

![Actual plotter calculator with synthetic combat-capital legs](../static/ss/v2.4.6/jump-fatigue/jump-fatigue-desktop.png)

[Full plotter context](../static/ss/v2.4.6/jump-fatigue/jump-fatigue-plotter-desktop.png) ·
[Mobile view](../static/ss/v2.4.6/jump-fatigue/jump-fatigue-mobile.png) ·
[Capture receipt](../static/ss/v2.4.6/jump-fatigue/capture-receipt.json)
