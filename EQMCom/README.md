# EQM Commander 0.1.0-beta.2

**Untested beta software.** Windows x64, .NET 10 Desktop Runtime. Local recording is available without an EQM account. Only use with English EVE Online game logs. The companion does not control game clients.

## Getting started

Extract the entire ZIP into a private writable folder, then run EQMCom.exe. Keep the DLL and runtime files together. No installation, Windows service or administrator access is needed. Windows may warn about the unsigned beta. Verify the ZIP against the SHA-256 file in the release.

1. Choose **Record combat → Choose Gamelog**. Select one pilot's current file under Documents/EVE/logs/Gamelogs. Check the listener and session time before starting.
2. Leave the pairing code blank to keep all data local. For optional reporting, follow the steps below before pressing Start.
3. **Start recording** follows one file at a time. Earlier rows are excluded by default. Use the checkbox to count earlier combat in the same log. After a relog select the new file.
4. **Stop and save** writes the final local checkpoint. **Open recording** reopens a saved JSON. **Review** lets you adjust an inclusive UTC start and exclusive end. Keep overlapping recordings separate.

Damage dealt, damage taken, hit counts, biggest hits and outgoing DPS come from recognized log lines. DPS divides outgoing damage by the inclusive span from the first to last damage second, including pauses. One damage second leaves DPS unknown. Other combat rows are counted separately. The parser has synthetic coverage only. Compare it with the original log before making decisions.

## Pilot names

Choose **Pilot names** next to **Pilot status**. Edit a replay pilot, or use **Add from Gamelog** to select an EVE pilot by log header. Enter a **Display name** and optional **Pronunciation**, use **Preview** to hear it, then choose **Save names**. Clear both fields and save to restore the original name.

Replay cards and speech use your choices. Combat recording and review show the alias alongside the original pilot name. Live combat stays silent. Pairing and recording files keep the original EVE name. Keep `pilot-names.json` private. Edit mining names directly in **Mining report**.

## Optional live reporting

Sign in at https://eqm.easyduneadmin.app and open Navigation → My Journey. Choose a linked pilot, expand **Live combat**, and create a five-minute pairing code. Paste it into the matching pilot's recorder and start. Protect the code like a password. This build connects only to the hosted EQM service above.

Pairing transmits your pilot name to check the selected character. The upload token is held in memory for this recording. EQM receives cumulative numeric totals every five seconds, including earlier damage if you enabled that option. The server holds the latest report for up to six hours, or 15 minutes after the final update. Use **Disconnect and clear** to revoke the link and erase that report. Connection failures after pairing do not stop local recording. No raw log text, chat, targets, audio or file paths are uploaded.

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
