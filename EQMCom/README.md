# EQM Commander 0.1.0-beta.5

**Untested beta software.** Windows x64, .NET 10 Desktop Runtime. Local recording is available without an EQM account. Only use with English EVE Online game logs. The companion does not control game clients.

## Moon mining rates

Moon mining shows active and session m³/s beside each pilot. Expand **Ore by pilot** for individual ores. **Fleet by ore** combines everyone’s volume over the same clock. Critical bonuses add volume without adding cycles. Rates and their underlying volumes and durations are saved with the Moon report and sent to the paired dashboard.

- Active time counts overlapping cycles once within each pilot, ore or fleet total. The laser uptime columns still count both lasers separately. For drones, returns within ten seconds of a flight’s first return are grouped together. Commander estimates flight length from the median interval between groups up to three minutes apart. A single return group has no measured speed.
- Session averages include breaks from tracking start, or the pilot’s log start if later. Each ore uses the same session duration as its pilot, so those session rates add up to the pilot total before rounding.
- A dash means there is no usable duration or volume. The offline volume list covers 247 English names from EVE static data. Unknown ores retain their unit counts and suppress affected totals. Earlier reports retain their original fields.

## Fleet dashboard

Use EQM 2.8.13 or later. **Tools** opens the drawer. Recorder 1 starts in combat mode and Recorder 2 starts in hauling mode. Choose a different pilot log in each. Open Moon mining and check the drone roles. Switching tabs and minimizing the board keep the recordings running. Stop and save each recorder independently.

1. Sign in to EQM and open **EQMCom → Dashboard → Pair PC**. Keep the five-minute code private.
2. In Commander open **Tools → EQM dashboard**, paste the code and connect. Each new connection replaces the previous PC for this account. The upload-only link lasts up to 12 hours and is held in memory.
3. On your tablet or second monitor sign in to the same account and choose **Dashboard → Monitor**. Exit with the Exit button or Escape. If updates stop for more than 20 seconds, check the PC link. Network outages leave gaps in the time series. The next successful update includes current cumulative totals.
4. Use **History** for playback. **Focus profile** opens Statistics for the selected session. Resources shows the trend and the existing 11 or 12 client estimate. Client numbers are local to this Commander process. No memory limits or game settings change.
5. Disconnect from either end. Delete a stopped session in History to remove its saved dashboard samples. Closing the browser alone does not disconnect the PC.

While connected the dashboard saves pilot names, ore totals, normal yield counts, laser estimates, combat and travel summaries, saved manual mining totals and resource snapshots about every five seconds. Extra counters expire after 20 seconds and are excluded from the database. Local files, raw logs, notes and targets stay on the PC. A dashboard link is separate from the optional per-pilot My Journey recording links. Disconnect both to stay local. Existing files are not automatically backfilled.

## Moon mining

Open **Moon mining** and check that all six pilot logs are current. Mark each drone-only pilot with **Drone**. Unchecked rows estimate two lasers from paired yields. Leave the cycle on Auto or enter seconds before starting. Changing a role recalculates the entire session. Choose **Start tracking** and minimize to keep recording. **Stop and save** writes a final JSON report. Resume with matching pilots and log start times to rebuild a new report from the original cutoff. Do not add overlapping reports together.

**Voice alert** is on by default. Commander calls the pilot by name when a laser yield is more than five seconds overdue. It stays quiet when multiple pilots are late and waits for both lasers to resume before calling that pilot again. Auto waits for a learned cycle. Manual cycles still require two normal yields after starting. Critical bonuses and drones do not count. The two-second poll checks for continued mining by other pilots, so a call can take longer. The alert respects your voice settings and skips busy audio.

Mining results are estimates from English logs. The roster and recordings contain pilot names. Keep them private. Open **EQMCom → Import** in EQM to save a finished session summary in the browser.

## Client resources

Open **Resources** in Commander. The visible panel and local recorder sample every two seconds. Hidden panels without a local recording skip their own polls. The connected dashboard shares the probe. Focus and background means cover the latest 15 minutes. The numbered clients are anonymous within the window session. Recording is optional. **Record session** writes JSONL in the application's Recordings/Resources folder. Use **Stop recording** and **Open reports** to review the file. No process names, window titles, pilot identities or game input are recorded.

In EQM open **EQMCom → Resources → Open report**. In browsers with local file access, **Follow file** refreshes the chosen recording every five seconds while the page is visible. Files stay on the device. Reopen a file after leaving the module. **Reports** also provides the existing combat and hauling links. **Statistics** compares each client's working set by window state. **Settings** selects the planning target on this browser.

### Repeatable comparison

1. Keep graphics, resolution, scene, account count, other applications and monitor layout fixed. Wait for the clients to warm up. Record a five-minute baseline with another application in front.
2. Manually focus one client for 60 seconds, focus another for 60 seconds and return to the first for 60 seconds. Repeat at least three times. Separately test minimized windows. Note any delays or stutter when returning. Two-second samples cannot measure frame or focus latency.
3. Repeat the same route with one graphics or background frame-rate change at a time. Compare like-for-like samples of the same client, including CPU, private committed memory, resident RAM, GPU memory and paging. Separate quiet mining from high-effect combat.
4. Before adding clients, check the worst available RAM, system commit margin and adapter memory. Add one client at a time. Pause if paging persists, responsiveness falls or memory approaches its limit. Projections use the last background average and assume other loads remain constant. Shared resources mean process totals are approximate.

Counters use MiB for memory and host CPU percentages. GPU memory includes all Windows adapters. A missing counter is unavailable. Private bytes measure committed allocation. A working set includes shared pages. Page faults include soft faults. System page traffic includes file reads and writes. No automatic memory trimming, priority changes, client suspension or pagefile changes are performed.


## Getting started

Extract the entire ZIP into a private writable folder, then run EQMCom.exe. Keep the DLL and runtime files together. No installation, Windows service or administrator access is needed. Windows may warn about the unsigned beta. Verify the ZIP against the SHA-256 file in the release.

1. Choose **Record combat → Choose Gamelog**. Select one pilot's current file under Documents/EVE/logs/Gamelogs. Check the listener and session time before starting.
2. For local recording, leave the code blank and uncheck **Reconnect** if shown. For optional reporting, follow the steps below before pressing Start.
3. **Start recording** follows one file at a time. Earlier rows are excluded by default. Use the checkbox to count earlier combat in the same log. After a relog select the new file.
4. **Stop and save** writes the final local checkpoint. **Open recording** reopens a saved JSON. **Review** lets you adjust an inclusive UTC start and exclusive end. Keep overlapping recordings separate.

Damage dealt, damage taken, hit counts, biggest hits and outgoing DPS come from recognized log lines. DPS divides outgoing damage by the inclusive span from the first to last damage second, including pauses. One damage second leaves DPS unknown. Other combat rows are counted separately. The parser has synthetic coverage only. Compare it with the original log before making decisions.

## Hauling

Choose **Record combat → Choose Gamelog**, select your pilot’s English Gamelog and change **Mode** to **Hauling**. Start before undocking, or check **Include earlier combat and travel** to include the whole current log. Select **Stop and save** after redocking. **Open recording** restores the trip table and combat totals from the same JSON file.

- The first leg runs from undock to the first logged jump. Each later jump shows elapsed time since the preceding jump, including warp, waiting and pauses. The dock row includes the last leg and total time from undock. Times use hours, minutes and seconds.
- Each undock starts a separate trip. Total trip time adds completed trips and excludes time spent docked between them. A same-system trip can have zero jumps. Missing endpoints leave the trip untimed. A route mismatch shows **Gap** instead of a leg duration.
- If a transition is missing, use **Mark undock** or **Mark docked** when it happens. The asterisk shows a manual timestamp from the PC clock. A docking request alone does not finish a trip. Stopping or closing the recorder never creates a dock event.
- No pairing is required for local Hauling. Automatic recognition has been tested with synthetic English log rows only.

**Save trips in EQM.** In **My Journey → Live combat**, enable **Save combat history** and **Include hauling** before creating or replacing the pairing code. This saves system names, event times, line numbers and manual markers for this pilot when you select **Stop and save**, even without damage. A remembered link keeps this choice. Earlier pairings continue to exclude routes.

To import an existing trip, select the matching pilot under **My Journey → Combat history & hauling → Import recording**. Choose the local JSON and confirm route sharing. Select **Hauling** under Activity to find runs, select a pilot row, then choose a trip to inspect the legs. History stays private to the account. Deleting the EQM recording removes both combat and trip data from EQM and leaves the local JSON intact.

## Pilot names

Choose **Pilot names** next to **Pilot status**. Edit a replay pilot, or use **Add from Gamelog** to select an EVE pilot by log header. Enter a **Display name** and optional **Pronunciation**, use **Preview** to hear it, then choose **Save names**. Clear both fields and save to restore the original name.

Replay cards and speech use your choices. Combat recording and review show the alias alongside the original pilot name. Live combat stays silent. Pairing and recording files keep the original EVE name. Keep `pilot-names.json` private. Edit mining names directly in **Mining report**.

## Optional live reporting

Sign in at https://eqm.easyduneadmin.app and open Navigation → My Journey. Choose a linked pilot, expand **Live combat**, and create a pairing code. Select the matching Gamelog, paste the code and start recording. Protect the code like a password. This build connects only to the hosted EQM service above.

**Remember this PC** requires an updated server and Windows app. Choose a single-use code valid for 5 minutes (default), 15 minutes or 1 hour. Leave **Remember this PC** at **One recording only** or choose 1, 7 or 30 days. The remembered period starts at first use and does not renew on reconnect. Older versions still support one recording at a time.

After reopening Commander, choose the same pilot’s current Gamelog. Check the expiry and history preference beside **Reconnect**, leave the code blank and select **Start recording**. Each start creates a fresh session and replaces the previous live totals. To skip EQM once, uncheck **Reconnect**. **Forget on PC** removes the saved credential for this pilot and Windows user. **Disconnect and clear** in EQM revokes it on the server. **Replace link** also revokes the previous link and lets you change the history preference.

Pairing transmits your pilot name to check the selected character. The upload token is held in memory for this recording. EQM receives cumulative numeric totals every five seconds, including earlier damage if you enabled that option. The server holds the latest report for up to six hours, or 15 minutes after the final update. Use **Disconnect and clear** to revoke the link and erase that report. Connection failures after pairing do not stop local recording. No raw log text, chat, targets, audio or file paths are uploaded.

## Combat history

Enable **Save combat history** before creating a pairing code to archive the recording on **Stop and save**. The default remains live totals only. Updated servers accept paired history from updated clients. If the link expires or the recording is interrupted, keep the local JSON.

To import a recording, choose the matching linked pilot in **Navigation → My Journey → Combat history & hauling → Import recording** and select a `Recordings/Combat-*.json` file. The importer accepts v1 files with damage or trips, up to 10 MiB, 80,000 damage events, 1,000 trips and 5,000 travel events. Checkpoints are labelled partial. A repeat upload is deduplicated. An import can add trips to an identical combat record. Overlapping files from one log are rejected to protect totals. Check the original file before deleting a partial recording to replace it.

Enable Journey sampling and ship recording before a fight. EQM matches each damage timestamp to that account's sampled visits and ship segments when viewing details. Missing coverage remains unknown unless the recording supplies a valid system name. Choose **All my pilots** to compare records. Select a pilot row to label an operation, inspect the hits, or delete the recording. Combined DPS uses the union of displayed damage spans, including pauses within each span. Reports remain private and independent of live pairing and Intel.

## Other tools

- **Voice output** selects one Windows playback endpoint for Commander speech. Use **Preview** on the paused board to test your recording channel. Catherine is preferred when installed. The app does not install voices, record audio or change the system default. Choose **Refresh devices** after connecting hardware.
- **Start replay** uses fictional pilots and spoken warnings. These warnings are simulated. The combat recorder is silent.
- **Review logs** accepts one to three named English logs. The optional window check reads EVE window titles and individual EVE-X-Preview shortcuts in the last saved profile. No keys are sent and the profile is never modified.
- **Mining report** uses manual observations. Import named log headers for the roster, mark support pilots, assign alts to players and enter fitted laser counts. For each interval enter a running count, 0 for off, ? for unknown or - for absent. Set the end time. All-off intervals are excluded. Fleet downtime is weighted by tracked player time. Save a private JSON to edit again later.

## Local data and testing

Keep Recordings, voice-output.txt and all exported reports private. Files are unencrypted and remain until deleted. Detailed recordings contain your pilot name, UTC times, amounts, directions and source line numbers. No logs or credentials are bundled.

Build from this directory with the .NET 10 SDK. Run verification in a writable working directory. It generates fictional screenshots and temporary test data and checks Windows speech without playing an audible preview.

```powershell
dotnet restore EQMCom.csproj --source .
dotnet publish EQMCom.csproj -c Release --no-restore --self-contained false -o ./dist
dotnet ./dist/EQMCom.dll --verify
```

Source and issue tracker are at https://github.com/n00bgames/eve-quartermaster. See the repository LICENSE for AGPL-3.0-or-later terms. This is an independent project. CCP Games has not endorsed it.

## Faction warfare retirement

After accepting retirement in EVE, click **FW retired** on the board. Select a pilot from the open EVE windows or type a name. Choose **Open timer in EQM** and confirm with **Save timer** within ten minutes. This requires the updated EQM site and a linked pilot owned by your account.

Commander opens the default browser with the pilot name and UTC click time in the URL fragment. EQM checks ownership and keeps the 24-hour timer in that browser. To enter an earlier time or change an active timer, open **Characters → Faction warfare**. Commander cannot retire a pilot in EVE or verify eligibility.
