using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Windows;

namespace EQMCom;

static partial class Verification
{
    internal static int VerifyMoon(string[] files)
    {
        try
        {
            var board = new Board(true);
            TestMoon(board);
            board.Close();
            if (files.Length == 0) return 0;
            Check(files.Length == 6, "pass six pilot logs");
            var sources = files.Select(MoonSource.Identify).ToArray();
            var since = sources.Min(l => l.Session);
            var setup = MoonSetup.Load();
            if (setup != null && setup.Matches(sources))
            {
                setup.RestoreOrder(sources);
                since = setup.FromUtc;
                Console.WriteLine($"Resuming at {since:u}");
            }
            var logs = sources.Select(source => new MoonLog(source, setup?.IsDrone(source.Pilot) == true, 0)).ToArray();
            foreach (var log in logs)
                Check(log.Read(since) && log.Error == null && log.Unparsed == 0 && log.Drops.Length > 0, "actual mining rows");
            var result = MoonSnapshot.Calculate(logs,since);
            var lasers = result.Pilots.Where(p => p.Lasers != null).ToArray();
            Check(lasers.Length == logs.Count(l=>!l.Drones) && lasers.All(p => p.Lasers is { Learned:true, UpSeconds:>0 }) &&
                result.DroneUnits == logs.Where(l=>l.Drones).Sum(l=>l.Drops.Sum(d=>d.Units)), "six pilot mining");
            Console.WriteLine($"Rows {logs.Sum(l => l.Drops.Length)}, critical rows {logs.Sum(l => l.Drops.Count(d => d.Bonus))}, laser units {result.LaserUnits}, drone units {result.DroneUnits}, cycle estimates {string.Join("/", lasers.Select(p => p.Lasers!.CycleSeconds))}");
            return 0;
        }
        catch(Exception ex) { Console.Error.WriteLine(ex); return 1; }
    }

    private static void TestMoon(Board board)
    {
        var folder = Path.Combine("obj","moon-test",Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(folder);
        var since = MiningSummary.ParseUtc("2026-01-01 16:00:00");
        string Yield(int sec, int n) => $"[ {since.AddSeconds(sec):yyyy.MM.dd HH:mm:ss} ] (mining) <color=#fff>You mined <font size=12>{n}</font> units of Brimful Sylvite\n";
        var logs = Enumerable.Range(0,6).Select(i =>
        {
            var path = Path.Combine(folder,$"{i}.txt");
            var content = $"-----\n  Gamelog\n  Listener: Test Miner {i+1}\n  Session Started: 2026.01.01 16:00:00\n-----\n";
            if (i == 5) content += Yield(15,14) + Yield(100,15);
            else
            {
                foreach (int sec in new[] {20,40,60,80,140})
                {
                    if (i == 1 && sec == 60) continue;
                    content += Yield(sec,50);
                    if (i != 1 || sec != 40) content += Yield(sec,50);
                }
                content += "[ 2026.01.01 16:02:20 ] (mining) Critical mining success! You mined an additional 1,000 units of Coesite\n";
            }
            File.WriteAllText(path,content,i%2 == 1 ? Encoding.Unicode : Encoding.UTF8);
            return new MoonLog(MoonSource.Identify(path),i == 5,i == 1 ? 20 : 0);
        }).ToArray();
        foreach (var log in logs)
            Check(log.Read(since) && !log.Read(since) && log.Unparsed == 0 && log.Error == null,"mining read and unchanged poll");
        var result = MoonSnapshot.Calculate(logs,since);
        var setup = new MoonSetup(since,logs.Select(l=>new MoonMember(l.Source.Pilot,l.Source.Session)).ToArray(),true);
        var sources = logs.Reverse().Select(l=>l.Source).ToArray();
        Check(setup.Matches(sources),"match roster independently of file order");
        setup.RestoreOrder(sources);
        Check(sources.SequenceEqual(logs.Select(l=>l.Source)), "recover pilot roles");
        sources[0] = sources[0] with { Session=since.AddMinutes(1) };
        Check(!setup.Matches(sources),"reject reconnect");
        Check(setup.IsDrone(logs[5].Source.Pilot) && !setup.IsDrone("new pilot") &&
              logs.Take(5).All(l=>!setup.IsDrone(l.Source.Pilot)), "legacy role migration");
        for (int mask = 0; mask < 64; mask++)
        {
            for (int i=0;i<6;i++) logs[i].Drones = (mask & (1 << i)) != 0;
            var snapshot = MoonSnapshot.Calculate(logs,since);
            var saved = JsonSerializer.Deserialize<MoonSetup>(JsonSerializer.Serialize(MoonSetup.Capture(since,logs,true)))!;
            Check(snapshot.LaserUnits + snapshot.DroneUnits == 7379 &&
                  snapshot.DroneUnits == logs.Where(l=>l.Drones).Sum(l=>l.Drops.Sum(d=>d.Units)) &&
                  snapshot.Pilots.Select((p,i)=>p.Pilot==logs[i].Source.Pilot && (p.Lasers==null)==logs[i].Drones &&
                      saved.IsDrone(p.Pilot)==logs[i].Drones).All(ok=>ok), "independent drone roles, totals and persistence");
        }
        for (int i=0;i<6;i++) logs[i].Drones = setup.IsDrone(logs[i].Source.Pilot);
        result = MoonSnapshot.Calculate(logs,since,since.AddSeconds(140));
        var rates = result.Pilots[0].Rates;
        Check(result.Rates.ByOre["Brimful Sylvite"] is { VolumeM3:23790m, ActiveSeconds:120, ActiveM3PerSecond:198.25m }
            && result.Rates.Total.SessionSeconds==140,"fleet ore uses union across pilots and drone flights");
        Check(rates.Total is { VolumeM3:15000m, ActiveSeconds:100, ActiveM3PerSecond:150m, SessionSeconds:140 } &&
            rates.ByOre["Brimful Sylvite"].ActiveM3PerSecond == 50m &&
            rates.ByOre["Coesite"] is { VolumeM3:10000m, ActiveM3PerSecond:null } &&
            result.At(since.AddSeconds(200)).Pilots[0].Rates.Total is {SessionM3PerSecond:75m, ActiveM3PerSecond:150m},
            "paired elapsed time, bonus volume without cycles, session downtime");
        Check(result.Pilots[5].Rates.Total is { VolumeM3:290m, ActiveSeconds:100, ActiveM3PerSecond:2.9m },
            "drone return estimates");
        var source = logs[0].Source with {Path=Path.Combine(folder,"mixed.txt")};
        var header = string.Join('\n',File.ReadLines(logs[0].Source.Path).Take(5)) + "\n";
        MiningRates Mixed(string text, bool drones = false)
        {
            File.WriteAllText(source.Path,header+text);
            var log = new MoonLog(source,drones,20);
            Check(log.Read(since) && log.Error == null,"rate sample");
            return MoonSnapshot.Calculate([log],since,since.AddSeconds(60)).Pilots[0].Rates;
        }
        var mixed = Yield(20,100).Replace("Brimful Sylvite","Veldspar") + Yield(20,3) + Yield(40,2);
        var split = Mixed(mixed);
        Check(split.Total is { VolumeM3:60m, ActiveM3PerSecond:1.5m, SessionM3PerSecond:1m } &&
            split.ByOre["Veldspar"].ActiveM3PerSecond == 0.5m && split.ByOre["Brimful Sylvite"].ActiveM3PerSecond == 1.25m,
            "different unit volumes, parallel ores, solo cycle and break");
        var unknown = Mixed(mixed.Replace("Veldspar","Unknown ore"));
        Check(unknown.Total.SessionM3PerSecond == null && unknown.ByOre["Brimful Sylvite"].VolumeM3 == 50m,
            "missing ore volume doesn't understate the total");
        Check(Mixed(Yield(20,2)+Yield(22,3),true).Total.ActiveM3PerSecond == null &&
            Mixed(Yield(20,2)+Yield(22,3)+Yield(40,3),true).Total.ActiveSeconds == 40,"clustered drone returns");
        Check(result.ActiveSeconds == 100 && result.LaserUnits == 7350 && result.DroneUnits == 29,"moon units and shared break");
        Check(result.Pilots[0].Lasers is { Learned:true, CycleSeconds:20, UpSeconds:200, DownSeconds:0 } &&
            result.Pilots[1].Lasers is {UpSeconds:140, DownSeconds:60, AllOffSeconds:20} &&
            result.Pilots[5].Lasers == null,"paired laser time, single idle, drone exclusion");
        var warnings = new MoonWarnings(since);
        string? Poll(int second, bool enabled = true) => warnings.Poll(result,logs,since.AddSeconds(second),enabled);
        Check(Poll(21) == null && Poll(45) == null && Poll(46) == logs[1].Source.Pilot,
            "one missing laser after five seconds, including manual cycles");
        Check(Poll(47) == null && Poll(67) == null, "no repeat while one or both lasers stay down");
        Check(Poll(81) == null && Poll(106) == null, "shared break is silent");
        var original = result;
        MoonSnapshot Changed(int slot, params int[] times) => original with
        {
            Pilots = original.Pilots.Select((p,i) => i != slot ? p : p with
            {
                Drops = times.Select(t => new OreDrop(since.AddSeconds(t),"Ore",1,false)).ToArray()
            }).ToArray()
        };
        result = Changed(0,20,20,40,60,80,80);
        warnings = new(since);
        Check(Poll(21) == null && Poll(46) == null, "two late pilots are silent");
        result = Changed(1,20,20,40,60,80,80,100);
        warnings = new(since);
        Check(Poll(21) == null && Poll(46) != null && Poll(61) == null && Poll(66) == null,
            "one continuing laser cannot rearm itself");
        result = Changed(1,20,20,40,60,60,80);
        Check(Poll(62) == null && Poll(86) == logs[1].Source.Pilot, "paired recovery allows another warning");
        result = original;
        warnings = new(since.AddSeconds(42));
        Check(Poll(46) == null, "no historical calls on resume");
        warnings = new(since);
        Check(Poll(21) == null && Poll(46,false) == null && Poll(47) == null, "disabled warnings do not queue");
        using (var voice = new Commander())
        {
            if (voice.Available) Check(voice.TestToMemory(null) > 0, "laser speech to memory");
        }
        var window = new MoonWindow(board,true);
        VerifyDashboard(result,logs);
        window.PreviewSession(logs,result,() => Render(window,"moon",new Size(1084,798)));
        var sampleBoard = new Board(true);
        sampleBoard.ShowMoonRoster(result.Pilots.Select(p=>p.Pilot).ToArray(),logs.Select(l=>l.Drones).ToArray(),result,true,false);
        Check(sampleBoard.MoonCards.Children.Count==6 && sampleBoard.MoonButton.Content.ToString()=="Moon • Live","moon board status");
        Render(sampleBoard,"moon-board",new Size(1064,716));
        sampleBoard.Close();
        window.Close();
        var path = logs[0].Source.Path;
        var partial = Yield(160,80);
        File.AppendAllText(path,partial[..^3],Encoding.UTF8);
        logs[0].Read(since);
        Check(logs[0].Drops.Length == 11,"incomplete yield");
        File.AppendAllText(path,partial[^3..],Encoding.UTF8);
        Check(logs[0].Read(since) && logs[0].Drops.Length == 12,"completed yield");
        var live = new MoonLog(logs[0].Source,false,0);
        Check(live.Read(since.AddSeconds(150)) && live.Drops.Length == 1,"start cutoff");
        File.WriteAllText(path,"short");
        Check(logs[0].Read(since) && logs[0].Error != null && logs[0].Drops.Length == 12,"truncation retains yields");
        var save = Path.Combine(folder,"report.json");
        result.Save(save,true);
        result.Save(save,false);
        using var json = JsonDocument.Parse(File.ReadAllText(save));
        Check(json.RootElement.GetProperty("Report").GetProperty("Pilots")[0].GetProperty("Rates")
            .GetProperty("ByOre").GetProperty("Brimful Sylvite").GetProperty("ActiveM3PerSecond").GetDecimal() == 50m,"saved ore rate");
        Check(!json.RootElement.GetProperty("Running").GetBoolean() &&
            json.RootElement.GetProperty("Report").GetProperty("DroneUnits").GetInt64() == 29,"moon autosave");
        Console.WriteLine("Moon mining yield, timing, voice thresholds, group suppression, recovery, roles, resume, partial lines, cutoff, truncation and autosave passed.");
    }

    private static void VerifyDashboard(MoonSnapshot mining,MoonLog[] logs)
    {
        var board=new Board(true);
        var at=mining.FromUtc;
        var p=new Report("Scout",at,at,[],[]);
        var combat=new CombatRecorder.Recording(CombatRecorder.Schema,at,at,false,"Recording",false,p);
        var hauler=combat with {Pilot=p with {Listener="Freighter"},
            Hauling=new HaulReport([new HaulTrip([new HaulEvent(at,"Undock",null),new HaulEvent(at.AddSeconds(10),"Jump",1,"A","B")])])};
        var resource=new ResourceFrame(at,98304,44320,72840,153600,7900,180,0,2,151,
            [new ResourceClient(1,"Focused",1800,3300,2.4,450,30,0,1450)]);
        board.ReportRecording(1,combat);
        board.ReportRecording(2,hauler);
        board.ReportMining(mining,true);
        board.BeginDashboard();
        var body=JsonSerializer.Serialize(board.DashboardSample(1,false,resource));
        using var json=JsonDocument.Parse(body);
        var root=json.RootElement;
        Check(root.GetProperty("Recorders").GetArrayLength()==2 &&
            root.GetProperty("Recorders")[1].GetProperty("Hauling").GetProperty("Jumps").GetInt32()==1 &&
            root.GetProperty("Mining").GetProperty("Pilots")[0].GetProperty("Cycles").GetInt32()==10 &&
            root.GetProperty("Mining").GetProperty("Pilots")[0].GetProperty("Rates").GetProperty("Total")
                .GetProperty("ActiveM3PerSecond").GetDecimal()==150m &&
            !body.Contains("Drops") && !body.Contains("Events") && !body.Contains("Listener"),"dashboard projection");
        File.WriteAllText(Path.Combine("obj","dashboard-sample.json"),body);
        board.ReportRecording(1,combat with {State="Stopped"});
        board.BeginDashboard();
        Check(!board.AlreadyRecording(2,"Scout") && board.AlreadyRecording(1,"Freighter"),"independent dashboard slots");
        var link=new FleetLinkWindow(board);
        Render(link,"dashboard",new Size(514,390));
        link.Close();
        board.SetupDrawer();
        new System.Windows.Interop.WindowInteropHelper(board).EnsureHandle();
        var primary=new CombatWindow(board){Owner=board};
        primary.RestoreWindow();
        var second=board.SecondRecorder();
        second.RestoreWindow();
        Check(!primary.IsVisible && !second.IsVisible && second.Mode.SelectedIndex==1 &&
            second==board.SecondRecorder() && primary!=second,"independent docked recorders");
        var resources=new ResourceWindow(board,true){Owner=board};
        resources.ShowFrame(resource);
        board.DockTool(resources,"Resources");
        var docked=new MoonWindow(board,true){Owner=board};
        board.DockTool(docked,"Moon mining");
        docked.PreviewSession(logs,mining,()=>Render(board,"drawer",new Size(1130,814)));
        board.ShowHome();
        second.Close();primary.Close();resources.Close();docked.Close();
        board.Close();
        Console.WriteLine("Simultaneous mining, combat, hauling and resource sample passed.");
    }
}
