# Optimal Attribute Remapper

**Originally included in EQM 2.4.7; green-point inputs and step-by-step instructions updated in hotfix 2.5.3 / Android build 47.**

On **Skills → Character Skills**, choose a pilot and click **Optimal Attribute Remapper**. The calculator reads that character's ESI queue, trained SP, effective attributes, remap availability and—when its existing scope permits—active-clone implants. It reads only on demand; opening Skills does not fetch every pilot's ESI data. The main Skills card keeps its stored sync snapshot; the calculator has its own fetched timestamp.

## Read the result

- **Fixed Base Points** matches EVE's always-17 column. Enter the separate green **Remappable** points: 0–10 per attribute, 14 in total. EQM adds the fixed 17 internally, producing five values between 17 and 27 totalling 99. The calculator tests all **2,885** legal allocations against the remaining queue.
- **At current remap**, **With optimal remap**, and **Remap saves** compare continuous training under the selected implant/accelerator scenario. The best allocation minimizes total training time, weighting remaining SP rather than the number of skills. Current maps that are already optimal are retained on a tie.
- The five result cards and **Copy remap** say **Increase by N**, **Decrease by N** or **No change**, and give the final green-point setting. This tells you which bars to move in EVE. Combined attribute totals, implants and an accelerator are displayed separately.
- The table contains the active implant bonuses and full **+0, +1, +2, +3, +4 and +5** implant sets. Every row is optimized separately; select **Show** to inspect or copy that row's map. These are hypothetical full sets, not purchase advice or implant installation/skill checks.
- Remap availability is shown from ESI's bonus count and timed-remap date. An unavailable remap does not become available through EQM. Estimates assume immediate application and do not simulate waiting for the cooldown.

The recommendation is for **one remap covering this queue in its current order**. It does not reorder skills, plan multiple remaps, infer future skills, inject SP, or apply changes to EVE. A short queue may produce a specialized map that is unsuitable for the following year; check your longer-term training plans before spending a remap.

## Implants and effective attributes

ESI effective attributes may include both active implants and temporary accelerators. EQM subtracts known implant bonuses once and automatically populates the base only if the result is a legal 99-point remap. If that split is uncertain, it leaves the base blank and requires your client-confirmed values. Missing implant scope or SDE dogma never silently becomes a zero-implant assumption: enter the five bonuses manually. No new mandatory ESI scope is introduced; automatic implant data uses the existing optional `esi-clones.read_implants.v1` scope.

You can edit the green-point and implant fields, then confirm they match your client. Illegal totals or missing values suppress estimates. On narrow displays, the input/comparison tables scroll horizontally.

If a selected accelerator is already active on this clone and subtracting its bonuses yields a legal allocation, **Use selected accelerator as already active** can fill the green points from ESI totals. This is an explicit user assertion, not automatic booster detection. Review and confirm the filled values before calculation. Simply selecting a hypothetical accelerator never overwrites the current allocation.

## Cerebral accelerator scenarios

Select a timed accelerator from imported, published SDE types with all five learning bonuses and a booster duration. Values and base durations come from local dogma, not a hardcoded list. Published event items may still be expired or age-restricted; verify the chosen item is usable in EVE. Legacy age-limited accelerators without a timed dogma duration are not offered as automatic presets. **Custom / manually entered** accepts a uniform attribute bonus and a duration when the desired item is absent.

Preset time is the SDE duration multiplied by **1 + 0.2 × Biology level**, initially using the current active Biology level. Change Biology or edit **Time remaining (hours)** for an already-running booster or duration-enhancing implants. EQM does not detect the active booster, its expiry, the pilot's age or item expiry dates. It models **one** accelerator, beginning at the snapshot start. It does not assume repeated use.

The simulation applies boosted training until the specified duration expires—even partway through a level—then uses the normal attribute rate for the rest. Both the current and optimized remap use the same selected implant set and accelerator. **Accelerator saves** separately compares the best boosted map with the best unboosted map for that implant set; those two optimal maps can differ.

Omega is the default timing assumption. Alpha is available at half speed, but the calculator does not validate Alpha skill eligibility, its SP cap, or future subscription changes.

## Queue accuracy

Completed dated entries are removed. The active level's progress is estimated from ESI start/finish dates, bounded by its SP range and current trained SP. Later levels of the same skill count only their incremental remaining SP. ESI SP boundaries are preferred; when absent, imported skill rank gives `ceil(250 × rank × 2^(2.5 × (level−1)))` total SP. Missing primary/secondary attributes or SP metadata block the whole-queue recommendation rather than optimizing an undisclosed subset.

Undated/paused entries are included assuming training resumes now; queue gaps are not included. ESI caching can delay changes to queues and attributes, particularly around booster expiry. Reload after changing the queue, implants, attributes or clone. The estimate holds the chosen implants/clone state fixed and excludes future injections, skill availability restrictions and remaps during the queue.

## Access and deployment

The new `POST /api/esi/character-skills/{token_id}/remap-input` endpoint requires the existing skills/queue scopes, character administration/sync permission, private-collection policy and Skills visibility for other pilots. An opted-out other pilot additionally requires an explicit host/admin override. It returns `private, no-store`; fresh queue data is not persisted by the calculator. OAuth refresh retains the existing protected token-rotation behavior. No game-writing ESI calls are made.

Deploy matching frontend and backend versions. No schema migration, app dependency or new mandatory ESI scope is needed. Version 2.4.7 includes a fresh Android build 39. Source publication and APK availability alone do not update an existing self-hosted server.

Validation: 26 Skills frontend tests (20 new calculator tests), 11 backend tests including existing skill-dogma regressions, 10 actual Skills-page browser checks, TypeScript and isolated production frontend build. Synthetic desktop/mobile screenshots are in [the gallery](screenshots.md#optimal-attribute-remapper). No real pilot analysis, live ESI request using player tokens or in-game remap comparison was performed during development.

Sources: [CCP skill training formula](https://support.eveonline.com/hc/en-us/articles/203217062-Skill-Training), [CCP neural remaps](https://support.eveonline.com/hc/en-us/articles/203267991-Neural-Remaps), [CCP cerebral accelerators](https://support.eveonline.com/hc/en-us/articles/203217232-Cerebral-Accelerators), [CCP Boost accelerator duration example](https://www.eveonline.com/news/view/get-a-20-discount-on-skill-training-boost-bundles), [ESI effective-attribute/cache behavior report](https://github.com/esi/esi-issues/issues/1483). Local imported SDE supplies skill attributes/ranks and accelerator dogma.
