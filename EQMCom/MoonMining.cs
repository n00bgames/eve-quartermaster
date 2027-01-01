using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace EQMCom;

internal sealed record MoonSource(string Path, string Pilot, DateTimeOffset Session)
{
    internal static MoonSource Identify(string path)
    {
        var header = CombatRecorder.Identify(path);
        return new(path, header.Listener, header.Start);
    }

    public override string ToString() => $"{Pilot}  ·  {Session:MM-dd HH:mm}";
}

internal sealed record MoonMember(string Pilot, DateTimeOffset LogStartUtc, bool? Drone = null);

internal sealed record MoonSetup(DateTimeOffset FromUtc, MoonMember[] Pilots, bool Running)
{
    private static readonly string FileName = Path.Combine(AppContext.BaseDirectory, "moon-roster.json");

    internal static MoonSetup? Load()
    {
        try
        {
            var setup = JsonSerializer.Deserialize<MoonSetup>(File.ReadAllText(FileName));
            return setup is { Pilots.Length: 6 } && setup.FromUtc != default &&
                setup.Pilots.All(p => !string.IsNullOrWhiteSpace(p?.Pilot)) &&
                setup.Pilots.DistinctBy(p => p.Pilot, StringComparer.OrdinalIgnoreCase).Count() == 6 ? setup : null;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or JsonException) { return null; }
    }

    internal bool Matches(MoonSource?[] sources) => sources.Length == 6 &&
        Pilots.All(p => sources.Any(s => s?.Pilot == p.Pilot && s.Session == p.LogStartUtc));

    internal bool IsDrone(string pilot)
    {
        int index = Array.FindIndex(Pilots,p => string.Equals(p.Pilot,pilot,StringComparison.OrdinalIgnoreCase));
        // Older rosters had no role flags and always assigned the last pilot to drones.
        return index >= 0 && (Pilots[index].Drone ?? (index == 5 && Pilots.All(p => p.Drone == null)));
    }

    internal static MoonSetup Capture(DateTimeOffset since, MoonLog[] logs, bool running) =>
        new(since, logs.Select(l => new MoonMember(l.Source.Pilot,l.Source.Session,l.Drones)).ToArray(), running);

    internal void RestoreOrder(MoonSource[] sources)
    {
        if (sources.Length != 6) return;
        for (int i = 5; i >= 0; --i)
        {
            int j = Array.FindIndex(sources, s => s.Pilot == Pilots[i].Pilot);
            if (j >= 0) (sources[i],sources[j]) = (sources[j],sources[i]);
        }
    }

    internal void Save()
    {
        var temp = FileName + "." + Guid.NewGuid().ToString("N") + ".tmp";
        File.WriteAllText(temp, JsonSerializer.Serialize(this));
        File.Move(temp, FileName, true);
    }
}

internal sealed record OreDrop(DateTimeOffset At, string Ore, long Units, bool Bonus)
{
    private static readonly Regex Tags = new(@"<[^<>]*>", RegexOptions.NonBacktracking);
    private static readonly Regex Yield = new(
        @"^\[\s*(\d{4}\.\d\d\.\d\d \d\d:\d\d:\d\d)\s*\]\s*\(mining\)\s*(Critical mining success!\s*)?You mined (an additional )?(\d{1,3}(?:,\d{3})+|\d+) units? of (.+)$",
        RegexOptions.NonBacktracking | RegexOptions.CultureInvariant);

    internal static OreDrop? Parse(string line)
    {
        var m = Yield.Match(Tags.Replace(line, "").Trim());
        if (!m.Success || !DateTimeOffset.TryParseExact(m.Groups[1].Value, "yyyy.MM.dd HH:mm:ss",
            CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal, out var at)
            || !long.TryParse(m.Groups[4].Value, NumberStyles.AllowThousands, CultureInfo.InvariantCulture, out var units))
            return null;
        return new(at, m.Groups[5].Value.Trim(), units, m.Groups[2].Success || m.Groups[3].Success);
    }
}

// Re-read only changed logs. Reconstruct from complete rows so partial writes and duplicate
// same-second cycles are handled without guessing a unique event ID.
internal sealed class MoonLog(MoonSource source, bool drones, int cycle)
{
    internal MoonSource Source { get; } = source;
    internal bool Drones { get; set; } = drones;
    internal int Cycle { get; } = cycle;
    internal OreDrop[] Drops { get; private set; } = [];
    internal int Unparsed { get; private set; }
    internal string? Error { get; private set; }
    private long length = -1;
    private DateTime written;

    internal bool Read(DateTimeOffset since)
    {
        var prior = Error;
        try
        {
            using var file = File.Open(Source.Path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            long size = file.Length;
            var modified = File.GetLastWriteTimeUtc(file.SafeFileHandle);
            if (size == length && modified == written && prior == null) return false;
            if (size < length || size > 64 * 1024 * 1024) throw new InvalidDataException("Log truncated or over 64 MB.");
            using var reader = new StreamReader(file, Encoding.UTF8, true);
            var text = reader.ReadToEnd();
            string[] rows = text[..(text.LastIndexOf('\n') + 1)].Split('\n');
            var header = Report.Parse(string.Join('\n', rows.Take(5)));
            if (header.Listener != Source.Pilot || header.Start != Source.Session)
                throw new InvalidDataException("Pilot or session changed. Select the new log.");
            var drops = new List<OreDrop>();
            int skipped = 0;
            foreach (var row in rows.Skip(5))
            {
                if (!row.Contains("(mining)", StringComparison.Ordinal)) continue;
                if (OreDrop.Parse(row) is not { } drop) { skipped++; continue; }
                if (drop.At >= since && drop.At >= Source.Session) drops.Add(drop);
            }
            if (drops.Count < Drops.Length || !drops.Take(Drops.Length).SequenceEqual(Drops))
                throw new InvalidDataException("Mining history changed. Previous totals retained.");
            bool changed = prior != null || length < 0 || drops.Count != Drops.Length || skipped != Unparsed;
            length = size;
            written = modified;
            Drops = drops.ToArray();
            Unparsed = skipped;
            Error = null;
            return changed;
        }
        catch (Exception e) when (e is IOException or InvalidDataException or UnauthorizedAccessException or FormatException)
        {
            Error = e.Message;
            return prior != Error;
        }
    }
}

internal sealed record LaserTime(long UpSeconds, long DownSeconds, long AllOffSeconds, int CycleSeconds, bool Learned)
{
    public double? UptimePercent => UpSeconds + DownSeconds == 0 ? null : 100d * UpSeconds / (UpSeconds + DownSeconds);
}

internal sealed record MoonPilot(string Pilot, string Role, DateTimeOffset LogStartUtc, long Units, long BonusUnits,
    Dictionary<string,long> Ores, MiningRates Rates, LaserTime? Lasers, int UnparsedRows, string? Error, OreDrop[] Drops);

internal sealed record MiningRate(decimal? VolumeM3, long ActiveSeconds, long SessionSeconds)
{
    private decimal? PerSecond(long seconds) => seconds > 0 && VolumeM3 is decimal v ? Math.Round(v / seconds, 6) : null;
    public decimal? ActiveM3PerSecond => PerSecond(ActiveSeconds);
    public decimal? SessionM3PerSecond => PerSecond(SessionSeconds);
    internal static string Format(decimal? rate) => rate is null ? "—" : rate is > 0 and < 0.01m ? "<0.01" : $"{rate:N2}";
    internal string Pair => $"{Format(ActiveM3PerSecond)} / {Format(SessionM3PerSecond)}";
}

internal sealed record MiningRates(MiningRate Total, Dictionary<string,MiningRate> ByOre)
{
    internal MiningRates At(long seconds) => seconds == Total.SessionSeconds ? this :
        new(Total with { SessionSeconds = seconds },
            ByOre.ToDictionary(k => k.Key, k => k.Value with { SessionSeconds = seconds }));
}

// Only the union of overlapping intervals counts toward elapsed mining time.
// Two lasers on different ores contribute time to both ores but only once to the pilot.
internal sealed class MiningWindows
{
    private readonly List<(long Start, long End, string Ore)> windows = [];

    internal void Include(MiningWindows pilot) => windows.AddRange(pilot.windows);

    internal void Add(long start, long end, string ore)
    {
        if (end > start) windows.Add((start,end,ore));
    }

    internal void AddDrones(OreDrop[] drops, long floor)
    {
        // Cluster near-simultaneous returns. Infer a flight period from observed
        // starts, ignoring long breaks. A single flight has no measurable cadence.
        var flights = new List<(long Start, HashSet<string> Ores)>();
        foreach (var drop in drops)
        {
            long at = drop.At.ToUnixTimeSeconds();
            if (flights.Count == 0 || at - flights[^1].Start > 10) flights.Add((at, []));
            flights[^1].Ores.Add(drop.Ore);
        }
        var gaps = flights.Zip(flights.Skip(1), (a,b) => b.Start - a.Start).Where(g => g <= 180).Order().ToArray();
        if (gaps.Length == 0) return;
        long period = gaps[(gaps.Length-1)/2];
        foreach (var flight in flights)
            foreach (var ore in flight.Ores)
                Add(Math.Max(floor,flight.Start-period),flight.Start,ore);
    }

    private static long Duration(IEnumerable<(long Start, long End, string Ore)> sorted)
    {
        long seconds = 0, last = long.MinValue;
        foreach (var w in sorted)
        {
            seconds += Math.Max(0, w.End - Math.Max(last,w.Start));
            last = Math.Max(last,w.End);
        }
        return seconds;
    }

    internal MiningRates Rates(Dictionary<string,long> ores, long elapsed, bool complete)
    {
        var sorted = windows.OrderBy(w => w.Start).ToArray();
        var durations = sorted.GroupBy(w => w.Ore).ToDictionary(g => g.Key,g => Duration(g));
        var rates = ores.ToDictionary(k => k.Key, k => new MiningRate(
            complete ? OreVolumes.Volume(k.Key,k.Value) : null, durations.GetValueOrDefault(k.Key), elapsed));
        decimal? volume = complete ? 0m : null;
        foreach (var rate in rates.Values) volume += rate.VolumeM3;
        return new(new(volume, Duration(sorted), elapsed), rates);
    }
}

// A log identifies completions, not laser slots. For two staggered lasers the
// older of the last two ordinary yields is the next one due.
internal sealed class MoonWarnings(DateTimeOffset started)
{
    private readonly HashSet<string> armed = new(StringComparer.OrdinalIgnoreCase);

    internal string? Poll(MoonSnapshot snapshot, MoonLog[] logs, DateTimeOffset now, bool enabled)
    {
        var late = new List<(string Pilot, DateTimeOffset Due)>();
        DateTimeOffset latestHealthy = DateTimeOffset.MinValue;
        int miners = snapshot.Pilots.Count(p => p.Lasers != null);
        for (int i = 0; i < snapshot.Pilots.Length; i++)
        {
            var p = snapshot.Pilots[i];
            if (p.Error != null || p.Lasers is not {} clock || (!clock.Learned && logs[i].Cycle == 0))
            {
                armed.Remove(p.Pilot);
                continue;
            }
            DateTimeOffset? newest = null, previous = null;
            for (int j = p.Drops.Length - 1; j >= 0; j--)
            {
                var drop = p.Drops[j];
                if (drop.At < started) break;
                if (drop.Bonus || drop.At > now) continue;
                if (newest == null) newest = drop.At;
                else { previous = drop.At; break; }
            }
            if (previous == null) { armed.Remove(p.Pilot); continue; }
            var due = previous.Value.AddSeconds(clock.CycleSeconds);
            if (now > due.AddSeconds(2))
                late.Add((p.Pilot, due));
            else
            {
                if (newest > latestHealthy) latestHealthy = newest.Value;
                // One remaining laser must not re-arm itself on every cycle.
                if (newest < due.AddSeconds(-Math.Min(2,clock.CycleSeconds / 2)))
                    armed.Add(p.Pilot);
            }
        }
        foreach (var (pilot, due) in late)
        {
            if (now <= due.AddSeconds(5) || !armed.Contains(pilot)) continue;
            // Wait for evidence of continued mining when cycles are staggered.
            // A shared pause consumes the warning so it can't play on restart.
            if (late.Count == 1 && miners > 1 && latestHealthy < due.AddSeconds(-2)) continue;
            armed.Remove(pilot);
            if (enabled && late.Count == 1) return pilot;
        }
        return null;
    }
}

internal sealed record MoonSnapshot(DateTimeOffset FromUtc, long ActiveSeconds, MoonPilot[] Pilots, MiningRates Rates)
{
    public long LaserUnits => Pilots.Where(p => p.Role == "Lasers").Sum(p => p.Units);
    public long DroneUnits => Pilots.Where(p => p.Role == "Drones").Sum(p => p.Units);

    // Estimate the cycle from two successive completions per fitted pair. Reject
    // intervals near twice the established cycle (one laser idle) and long breaks.
    private static int[] Estimate(long[] hits, int manual, out bool learned)
    {
        learned = false;
        var result = Enumerable.Repeat(manual == 0 ? 20 : manual, hits.Length).ToArray();
        if (manual != 0) return result;
        int seconds = 20;
        var sample = new Queue<int>();
        for (int i = 2; i < hits.Length; i++)
        {
            long gap = hits[i] - hits[i - 2];
            result[i] = seconds;
            if (gap < 4 || gap > 180 || (learned && gap > seconds * 1.65)) continue;
            sample.Enqueue((int)gap);
            if (sample.Count > 21) sample.Dequeue();
            if (sample.Count < 5) continue;
            seconds = sample.Order().ElementAt(sample.Count / 2);
            if (!learned) Array.Fill(result, seconds, 0, i);
            learned = true;
            result[i] = seconds;
        }
        return result;
    }

    private static long Elapsed(DateTimeOffset now, DateTimeOffset since, DateTimeOffset session) =>
        Math.Max(0, now.ToUnixTimeSeconds() - Math.Max(since.ToUnixTimeSeconds(),session.ToUnixTimeSeconds()));

    // Refresh session averages during idle polls without reprocessing log rows.
    internal MoonSnapshot At(DateTimeOffset now) => this with
    {
        Rates = Rates.At(Elapsed(now,FromUtc,FromUtc)),
        Pilots = Pilots.Select(p => p with { Rates = p.Rates.At(Elapsed(now,FromUtc,p.LogStartUtc)) }).ToArray()
    };

    internal static MoonSnapshot Calculate(MoonLog[] logs, DateTimeOffset since, DateTimeOffset? asOf = null)
    {
        if (logs.Length == 0 || logs.Select(l => l.Source.Pilot).Distinct(StringComparer.OrdinalIgnoreCase).Count() != logs.Length)
            throw new InvalidDataException("Choose a different pilot for each slot.");
        var edges = new List<(long At, int Slot, int Delta)>();
        var clocks = new LaserTime?[logs.Length];
        var windows = logs.Select(_ => new MiningWindows()).ToArray();
        var now = asOf ?? DateTimeOffset.UtcNow;
        var first = Enumerable.Repeat(long.MaxValue, logs.Length).ToArray();
        for (int i = 0; i < logs.Length; i++)
        {
            var log = logs[i];
            long floor = Math.Max(since.ToUnixTimeSeconds(), log.Source.Session.ToUnixTimeSeconds());
            var drops = log.Drops.Where(d => !d.Bonus).OrderBy(d => d.At).ToArray();
            if (log.Drones)
            {
                windows[i].AddDrones(drops,floor);
                continue;
            }
            var hits = drops.Select(d => d.At.ToUnixTimeSeconds()).ToArray();
            var cycles = Estimate(hits, log.Cycle, out var learned);
            clocks[i] = new(0,0,0,cycles.LastOrDefault(log.Cycle == 0 ? 20 : log.Cycle),learned);
            for (int j = 0; j < hits.Length; j++)
            {
                int seconds = cycles[j];
                long end = hits[j];
                long start = Math.Max(floor, end - seconds);
                // Permit up to two seconds of timestamp jitter for continuous cycles.
                if (j >= 2 && Math.Abs(end - hits[j - 2] - seconds) <= 2) start = Math.Max(floor, hits[j - 2]);
                if (end <= start) continue;
                windows[i].Add(start,end,drops[j].Ore);
                first[i] = Math.Min(first[i], start);
                edges.Add((start,i,1));
                edges.Add((end,i,-1));
            }
        }
        long active = 0, previous = 0;
        var count = new int[logs.Length];
        var up = new long[logs.Length];
        var down = new long[logs.Length];
        var off = new long[logs.Length];
        foreach (var edge in edges.OrderBy(e => e.At))
        {
            long dt = edge.At - previous;
            if (dt > 0 && count.Any(n => n > 0))
            {
                active += dt;
                for (int i = 0; i < logs.Length; i++)
                {
                    if (previous < first[i] || logs[i].Error != null) continue;
                    int n = Math.Min(count[i], 2);
                    up[i] += dt*n;
                    down[i] += dt*(2-n);
                    if (n == 0) off[i] += dt;
                }
            }
            count[edge.Slot] += edge.Delta;
            previous = edge.At;
        }
        var pilots = logs.Select((log,i) =>
        {
            var laser = clocks[i] is { } c ? new LaserTime(up[i], down[i], off[i], c.CycleSeconds, c.Learned) : null;
            var ores = log.Drops.GroupBy(d => d.Ore).ToDictionary(g => g.Key, g => g.Sum(d => d.Units));
            return new MoonPilot(log.Source.Pilot, log.Drones ? "Drones" : "Lasers", log.Source.Session,
                log.Drops.Sum(d => d.Units), log.Drops.Where(d => d.Bonus).Sum(d => d.Units),
                ores, windows[i].Rates(ores,Elapsed(now,since,log.Source.Session),log.Error == null && log.Unparsed == 0),
                laser, log.Unparsed, log.Error, log.Drops);
        }).ToArray();
        var fleet = new MiningWindows();
        foreach (var pilot in windows) fleet.Include(pilot);
        var totals = pilots.SelectMany(p => p.Ores).GroupBy(k => k.Key).ToDictionary(g => g.Key,g => g.Sum(k => k.Value));
        return new(since,active,pilots,fleet.Rates(totals,Elapsed(now,since,since),
            logs.All(l => l.Error == null && l.Unparsed == 0)));
    }

    internal void Save(string path, bool running)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var data = new { Schema = "eqmcom.moon.v1", SavedUtc = DateTimeOffset.UtcNow, Running = running,
            Timing = "Laser uptime sums both lasers and excludes shared breaks. Active m³/s uses overlapping cycles once or estimated drone flights. Session m³/s includes breaks since tracking or log start, whichever is later. Both include bonuses.", Report = this };
        using (var temp = File.Create(path + ".tmp")) JsonSerializer.Serialize(temp, data);
        File.Move(path + ".tmp", path, true);
    }
}
