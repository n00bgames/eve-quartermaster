using System;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace EQMCom;

static partial class Verification
{
    public static int Run(string[] files)
    {
        try
        {
            var report = Report.Parse("""
                -----
                  Gamelog
                  Listener: Kestrel Three
                  Session Started: 2026.01.01 00:00:00
                -----
                [ 2026.01.01 00:00:03 ] (combat) <b>1,000</b> <font size=10>to</font> Target
                [ 2026.01.01 00:00:03 ] (combat) <b>1,000</b> <font size=10>to</font> Target
                [ 2026.01.01 00:00:06 ] (combat) 123 from Target
                [ 2026.01.01 00:00:06 ] (combat) missed
                [ 2026.01.01 00:00:07 ] (notify) 2000 to Target
                """);
            Check(report.Dealt == 2000 && report.Taken == 123 && report.Dps == 500 && report.Unclassified == 1, "log stats");
            var captured = TestCombatRecorder();
            RememberedLinks.Verify();
            var retired = DateTimeOffset.FromUnixTimeMilliseconds(1800000000000);
            Check(FwTimerWindow.TimerLink("  Test O'Neil & Co  ", retired) ==
                "https://eqm.easyduneadmin.app/#fw-retire?pilot=Test%20O%27Neil%20%26%20Co&at=1800000000000", "FW link encoding");
            try { FwTimerWindow.TimerLink(" ", retired); throw new InvalidOperationException("Blank FW pilot"); }
            catch (ArgumentException) { }
            var boundary = report.Start.AddSeconds(6);
            var hunt = report.During(report.Start, boundary);
            var mission = report.During(boundary, report.Last.AddSeconds(1));
            Check(hunt.Dealt == 2000 && hunt.Taken == 0 && hunt.Unclassified == 0 &&
                mission.Dealt == 0 && mission.Taken == 123 && mission.Unclassified == 1, "adjacent activity windows");
            var orchid = report with { Listener = "Orchid Two", Damage = [], Other = [] };
            var atlas = report with { Listener = "Atlas One" };
            Check(Report.ValidateGroup([report, orchid, atlas]).Length == 3, "three pilot review");
            try { Report.ValidateGroup([report, orchid, report]); throw new Exception("Duplicate pilot accepted"); }
            catch (InvalidDataException) { }
            const string response = """
                {"character":{"name":"Kestrel Three","eve_id":1},"systems":[{"system_id":5,"name":"Test"}],
                "from_at":"2026-01-01T00:00:00Z","to_at":"2026-01-01T00:01:00Z",
                "visits":[{"id":1,"system_id":5,"first_seen_at":"2026-01-01T00:00:02Z","last_seen_at":"2026-01-01T00:00:07Z","gap_before":true}],
                "ship_segments":[{"visit_id":1,"system_id":5,"ship_type_id":2,"ship_name":"Test hull",
                "first_seen_at":"2026-01-01T00:00:03Z","last_seen_at":"2026-01-01T00:00:06Z"}],
                "truncated":false,"ship_segments_truncated":false}
                """;
            var history = Journey.Read(response, report.Listener, report.Start, report.Last);
            Check(history.Visits.Single().System == "Test" && history.Hulls.Single().TypeId == 2 && !history.Partial, "journey match");
            try { Journey.Read(response, "Other", report.Start, report.Last); throw new Exception("Wrong pilot accepted"); }
            catch (InvalidDataException) { }
            Console.WriteLine("Damage records and Journey checks passed.");
            var match = new ClientCheck(["Kestrel Three"], """[{"Kestrel Three":"F2"}]""", "Saved profile");
            Check(match.Describe("kestrel three").EndsWith("F2"), "preview shortcut");
            Check((match with { Names = ["Kestrel Three", "Kestrel Three"] }).Describe("Kestrel Three").StartsWith("Unassigned"), "ambiguous title");
            if (files.Length != 0)
            {
                var windows = ClientCheck.Snapshot();
                foreach (var pilot in Report.LoadGroup(files))
                    Console.WriteLine($"Session {pilot.Start:u}  damage records {pilot.Damage.Length}, other combat {pilot.Unclassified}, DPS {pilot.Dps?.ToString("F1") ?? "unknown"}, unique window={windows.Describe(pilot.Listener).StartsWith("Window matched")}, {windows.PreviewStatus}");
            }
            var pair = new Replay(2);
            pair.Advance(12);
            Check(pair.Pilots[0].Dps == 400 && pair.Pilots[0].Received == 1750, "damage direction");
            Check(pair.Pilots[1].Dealt == 4140 && pair.Pilots[1].CoveredSeconds == 10, "gap excluded");
            using (var voice = new Commander())
            {
                if (voice.Available)
                {
                    var outputs = voice.Outputs();
                    int selectedCount = 0;
                    foreach (var output in outputs.Skip(1))
                    {
                        if (voice.SetOutput(output)) selectedCount++;
                    }
                    Console.WriteLine($"Selected {selectedCount} of {outputs.Count - 1} SAPI outputs silently.");
                    Check(selectedCount == outputs.Count - 1 && voice.SetOutput(outputs[0]), "route speech and restore default");
                    Check(!voice.SetOutput(null) && !voice.Routed && voice.SetOutput(outputs[0]), "missing device silences speech");
                    voice.Configure(voice.Selected, 0, 70);
                    var bytes = voice.TestToMemory(pair.Timeline[1]);
                    Check(bytes > 1000, "offline speech synthesis");
                    Console.WriteLine($"Synthesized {bytes} bytes into memory with {voice.Names[voice.Selected]}. {voice.Names.Count} voices available.");
                }
                else Console.WriteLine("Speech unavailable. Skipping synthesis test.");
            }
            var r = new Replay(3);
            r.Advance(12);
            Check(r.Timeline.Count == 3 && r.Pilots[0].Hits == 5, "burst deduplication");
            Check(r.Timeline[1].Words == "Kestrel Three, repeated hits.", "critical phrase");
            Check(r.Timeline[2].Words == "Orchid Two, log feed lost.", "feed loss phrase");
            Check(r.Pilots[1].LastSeen == 10 && r.Pilots[2].State == State.Monitoring, "independent feeds");
            var q = new VoiceQueue();
            foreach (var a in r.Timeline.AsEnumerable().Reverse()) if (a.Active) q.Add(a);
            Check(q.Take(12, true) == r.Timeline[1] && q.Take(12, true) == null, "critical priority");
            r.Pilots[1].Muted = true;
            Check(q.Take(12, false) == null, "pilot mute");
            r.Pilots[1].Muted = false;
            q.Add(r.Timeline[2]);
            Check(q.Take(19, false) == null, "obsolete phrase");
            r.Advance(30);
            Check(r.Pilots.All(p => p.State == State.Monitoring) && r.Timeline.Count == 5, "recovery");
            var fleet = new Replay(20);
            fleet.Advance(12);
            Check(fleet.Pilots.Count(p => p.State == State.Critical) == 5, "concurrent alerts");
            var singleStep = new Replay(20);
            for (int i = 0; i <= 12; i++) singleStep.Advance(i);
            Check(singleStep.Timeline.Select(a => a.Words).SequenceEqual(fleet.Timeline.Select(a => a.Words)), "clock catch-up");
            Check(new Replay(3).Timeline.Count == 0, "clean restart");
            Console.WriteLine("Replay and voice queue checks passed.");
            var board = new Board(true);
            TestMoon(board);
            ResourceWindow.Verify(board, Render);
            Check(board.Icon != null, "app icon");
            using (var trayIcon = Board.CreateTrayIcon())
                Check(trayIcon.Width >= 16 && trayIcon.Height >= 16, "tray icon");
            var namePath = Path.Combine("obj", "recorder-test", Guid.NewGuid().ToString("N") + ".json");
            var aliases = new PilotNames();
            aliases.Set("Kestrel Three", true, "Lead One", "Leed One");
            aliases.Set("Kestrel Three", false, "Scout", "");
            aliases.Save(namePath);
            var restored = PilotNames.Load(namePath);
            var testReplay = new Replay(20);
            testReplay.Advance(6);
            restored.Apply(testReplay);
            Check(testReplay.Pilots[0].Name == "Lead One" && testReplay.Timeline.Last().Words == "Leed One, repeated hits.", "pilot speech");
            Check(restored.Label("KESTREL THREE") == "Scout  ·  KESTREL THREE" && captured.Listener == "Kestrel Three", "original identity");
            restored.Set("Kestrel Three", true, "", "");
            restored.Apply(testReplay);
            Check(testReplay.Pilots[0].Name == "Kestrel Three", "clear callsign");
            using (var speaker = new Commander())
            {
                var editor = new PilotNamesWindow(board, speaker);
                Render(editor, "names", new Size(880,640));
                var fw = new FwTimerWindow(board, ["Ember Vale"], retired);
                Render(fw, "fw", new Size(484, 350));
                fw.Close();
                editor.Close();
            }
            Console.WriteLine("Window and tray icons, callsign persistence and pronunciation checks passed.");
            var solo = new CombatWindow(board);
            solo.ShowStats(captured);
            solo.Status.Text = "Saved snapshot";
            solo.Details.Text = "Fictional recorded session for testing.";
            solo.Location.Text = "Local recordings   /   Recordings";
            solo.Review.IsEnabled = true;
            Render(solo, "solo", new Size(804, 676));
            var haul = TestHauling();
            solo.Mode.SelectedIndex = 1;
            solo.ShowStats(haul.Pilot);
            solo.ShowTravel(haul.Hauling);
            solo.LinkStatus.Text = "Offline review";
            Check(solo.HaulPanel.Visibility == Visibility.Visible && solo.JumpCount.Text == "3" &&
                  solo.TravelTime.Text == "00:04:30" && solo.TravelRows.Items.Count == 5, "hauling panel");
            Render(solo, "hauling", new Size(844, 1020));
            solo.Close();
            var one = board.CreateReview([captured], test: true);
            Render(one, "single-review", new Size(844, 630));
            one.Close();
            var mining = new MiningWindow(board, TestMining());
            Render(mining, "mining", new Size(1154, 870));
            mining.Close();
            var review = board.CreateReview([report with { History = history }, orchid, atlas], match, true);
            Render(review, "review", new Size(844, 860));
            review.Close();
            foreach (int count in new[] { 2, 3, 20 })
            {
                board.ShowSample(count, 12);
                Render(board, count.ToString(), new Size(1064, 716));
            }
            board.Close();
            Console.WriteLine("Session review and all three board layouts rendered.");
            return 0;
        }
        catch (Exception ex) { Console.Error.WriteLine(ex); return 1; }
    }

    private static CombatRecorder.Recording TestHauling()
    {
        var folder = Path.Combine("obj","recorder-test",Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(folder);
        var path = Path.Combine(folder,"hauling.txt");
        const string header = "-----\n  Gamelog\n  Listener: Atlas One\n  Session Started: 2026.01.01 23:00:00\n-----\n";
        const string from = "[ 2026.01.01 23:58:00 ] (None) Undocking from Secret Station to Jita solar system.\n";
        const string gate = "[ 2026.01.01 23:59:01 ] (None) Jumping from <b>Jita</b> to Perimeter\n";
        File.WriteAllText(path, header + "[ 2026.01.01 23:03:01 ] (None) Jumping from New Caldari to Jita\n");
        var pilot = CombatRecorder.Identify(path);
        var recorder = new CombatRecorder(path, pilot, false, folder, true);
        File.AppendAllText(path,from + gate[..39]);
        Check(recorder.Poll().Hauling is { Jumps: 0, TotalSeconds: null } && recorder.Partial,"incomplete jump");
        File.AppendAllText(path,gate[39..] + gate +
            "[ 2026.01.01 23:59:56 ] (notify) Autopilot jumping to Urlen\n" +
            "[ 2026.01.01 23:59:59 ] (None) Jumping from Perimeter to Urlen\n");
        recorder.Poll();
        var before = CombatRecorder.ReadRecording(recorder.Output);
        Check(before.Hauling is { Jumps: 2, Completed: 0 } && before.Pilot.Damage.Length == 0,
            "travel-only checkpoint, duplicate and autopilot");
        File.AppendAllText(path,
            "[ 2026.01.02 00:00:08 ] (combat) 320 from Target\n" +
            "[ 2026.01.02 00:00:13 ] (combat) 1,200 to Target\n" +
            "[ 2026.01.02 00:01:15 ] (None) Jumping from Urlen to Sirppala\n" +
            "[ 2026.01.02 00:02:00 ] (notify) Docking request accepted\n" +
            "[ 2026.01.02 00:02:30 ] (None) Docking at Secret Station\n");
        recorder.Poll(true);
        var saved = CombatRecorder.ReadRecording(recorder.Output);
        Check(saved.Pilot.Dps == 200 && saved.Pilot.Taken == 320 && saved.Hauling is { Completed: 1, TotalSeconds: 270 } &&
            saved.Hauling.Trips[0].Events.Select(x => x.LegSeconds).SequenceEqual(new long?[]{null,61,58,76,75}) &&
            !File.ReadAllText(recorder.Output).Contains("Secret Station"), "combat and observed trip across midnight");
        var regular = new CombatRecorder(path,pilot,true,folder);
        Check(regular.Poll(true).Hauling == null && !File.ReadAllText(regular.Output).Contains("Hauling"),"regular v1 file unchanged");
        var more = new CombatRecorder(path,pilot,true,folder,true);
        var then = pilot.Start.AddHours(2);
        more.Poll(marker:new HaulEvent(then,"Undock",null));
        more.Poll(marker:new HaulEvent(then.AddSeconds(42),"Dock",null));
        File.AppendAllText(path,
            "[ 2026.01.02 01:04:00 ] (None) Jumping from 1-A to 2-B\n" +
            "[ 2026.01.02 01:04:10 ] (None) Jumping from 3-C to 4-D\n");
        var result = more.Poll(true).Hauling!;
        Check(result.Completed == 2 && result.TotalSeconds == 312 && result.Jumps == 6 &&
            result.Trips[0].Seconds == null && result.Trips[^1].Seconds == null &&
            result.Trips[^1].Events[^1] is { Gap:true, LegSeconds:null }, "partial trips, manual markers and route gaps");
        Console.WriteLine("Hauling autosave, jumps, midnight, multiple trips, gaps, manual endpoints and concurrent DPS passed.");
        return saved;
    }

    private static Report TestCombatRecorder()
    {
        var dir = Path.Combine("obj", "recorder-test", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        var path = Path.Combine(dir, "synthetic.txt");
        const string hit = "[ 2026.01.01 00:00:03 ] (combat) <color=0xff00ffff><b>1,234</b> <font size=10>to</font> Target\r\n";
        const string incoming = "[ 2026.01.01 00:00:07 ] (combat) 267 from Target\r\n";
        const string header = "-----\r\n  Gamelog\r\n  Listener: Kestrel Three\r\n  Session Started: 2026.01.01 00:00:00\r\n-----\r\n";
        File.WriteAllText(path, header + hit + incoming[..12]);
        var selected = CombatRecorder.Identify(path);
        var recorder = new CombatRecorder(path, selected, false, dir);
        Check(recorder.Poll().Pilot.Damage.Length == 0, "ignore pre-existing hits");
        File.AppendAllText(path, incoming[12..] + hit + hit + incoming[..37]);
        var partial = recorder.Poll().Pilot;
        Check(partial.Dealt == 2468 && partial.Taken == 0 && partial.Damage[0].Line == 8 && recorder.Partial, "split row and repeated hits");
        Check(recorder.Poll().Pilot.Damage.Length == 2, "duplicate poll");
        File.AppendAllText(path, incoming[37..] + "[ 2026.01.01 00:00:08 ] (combat) miss\r\n[ 2026.01.01 00:00:08 ] (notify) 999 to X\r\n");
        var stopped = recorder.Poll(true);
        var saved = CombatRecorder.ReadRecording(recorder.Output);
        var p = saved.Pilot;
        Check(saved.State == "Stopped" && p.OutgoingHits == 2 && p.IncomingHits == 1 && p.Unclassified == 1 &&
            p.Taken == 267 && p.LargestOutgoing == 1234 && p.Dps == 493.6 && !saved.IncompleteLastLine, "stop and reopen");
        Check(!File.ReadAllText(recorder.Output).Contains("Target"), "target names excluded");
        var review = Report.LoadGroup([path]);
        Check(review.Length == 1 && review[0].Dealt == 3702, "one-file historical review");
        var restart = new CombatRecorder(path, selected, false, dir);
        Check(restart.Poll().Pilot.Damage.Length == 0 && restart.Output != recorder.Output, "fresh recording");
        var include = new CombatRecorder(path, selected, true, dir);
        Check(include.Poll().Pilot.Damage.Length == 5, "intentional historical import");
        File.Move(path, path + ".old");
        File.WriteAllText(path, header + hit);
        try { restart.Poll(); throw new Exception("Replacement not detected"); } catch (InvalidDataException) { }
        var shrink = new CombatRecorder(path, selected, false, dir);
        File.WriteAllText(path, header);
        try { shrink.Poll(); throw new Exception("Truncation not detected"); } catch (InvalidDataException) { }
        File.WriteAllText(path, header, System.Text.Encoding.Unicode);
        var wide = new CombatRecorder(path, selected, false, dir);
        File.AppendAllText(path, string.Concat(Enumerable.Repeat(hit, 5000)), System.Text.Encoding.Unicode);
        Check(wide.Poll(true).Pilot.Dealt == 6170000, "UTF-16 and burst");
        Console.WriteLine("Solo recording, historical review, boundaries, rotation, recovery and 5,000 hits passed.");
        return p;
    }

    private static MiningOp TestMining()
    {
        MiningChange Row(string minute, params string[] counts) => new()
        {
            Utc = $"2026-01-01 14:{minute}:00",
            Running = counts
        };
        var op = new MiningOp("Test belt", "Asteroid", "2026-01-01 15:00:00", "Fictional training example.",
            [new Miner { Pilot = "Kestrel Three", Lasers = "2" }, new Miner { Pilot = "Orchid Two", Lasers = "2" }],
            [Row("00", "2", "2"), Row("40", "1", "0"), Row("50", "0", "0")]);
        var result = MiningSummary.Calculate(op);
        Check(result.ActiveSeconds == 3000 && result.SharedPauseSeconds == 600 &&
            result.Players["Kestrel Three"].IdlePercent == 0 && result.Players["Orchid Two"].IdlePercent == 20 &&
            result.Fleet.IdlePercent == 10 && result.Fleet.LaserPercent == 15, "shared pause and partial racks");
        var extended = op with { EndUtc = "2026-01-01 16:00:00" };
        var file = new MiningFile("eqmcom.mining.v1", op, extended, result);
        var reopened = MiningWindow.Read(System.Text.Json.JsonSerializer.Serialize(file));
        Check(reopened.Totals.SharedPauseSeconds == 4200 && reopened.Totals.Fleet.IdlePercent == 10 &&
            reopened.Original.EndUtc == op.EndUtc, "edit and reopen");
        var zero = MiningSummary.Calculate(op with { Changes = [Row("00", "0", "0"), Row("15", "?", "0")] });
        Check(zero.Fleet.IdlePercent == null && zero.UnknownSeconds == 2700 && zero.SharedPauseSeconds == 900, "unknown and no activity");
        var group = MiningSummary.Calculate(op with
        {
            Roster = [new Miner { Pilot = "A", Player = "Owner" }, new Miner { Pilot = "B", Player = "Owner" },
                new Miner { Pilot = "C" }, new Miner { Pilot = "D", Support = true }],
            Changes = [Row("00", "1", "0", "-", "1"), Row("20", "1", "0", "?", "1"), Row("40", "0", "0", "1", "1")]
        });
        Check(group.Players.Count == 2 && group.Pilots.Count == 3 && group.Fleet.TrackedSeconds == 4800 &&
            group.Fleet.IdlePercent == 25 && group.Fleet.UnknownSeconds == 1200, "alts, unknown states, late join and support");
        Console.WriteLine("Mining time, exclusions, alternate pilots and report round trip passed.");
        return op;
    }

    private static void Render(Window board, string name, Size size)
    {
        var root = (FrameworkElement)board.Content;
        root.Measure(size);
        root.Arrange(new Rect(size));
        root.UpdateLayout();
        var target = new RenderTargetBitmap((int)size.Width, (int)size.Height, 96, 96, PixelFormats.Pbgra32);
        var surface = new DrawingVisual();
        using (var context = surface.RenderOpen())
            context.DrawRectangle(board.Background, null, new Rect(size));
        target.Render(surface);
        target.Render(root);
        var png = new PngBitmapEncoder();
        png.Frames.Add(BitmapFrame.Create(target));
        using var file = File.Create($"preview-{name}.png");
        png.Save(file);
    }
    private static void Check(bool condition, string name)
    {
        if (!condition) throw new InvalidOperationException(name);
    }
}
