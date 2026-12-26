using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;

namespace EQMCom;

sealed class Miner
{
    public string Pilot { get; set; } = "";
    public string Player { get; set; } = "";
    public string Lasers { get; set; } = "";
    public bool Support { get; set; }
    public string Role { get; set; } = "";
}

sealed class MiningChange
{
    public string Utc { get; set; } = "";
    public string[] Running { get; set; } = [];
    public string Note { get; set; } = "";
}

record MiningOp(string Name, string Category, string EndUtc, string Notes, Miner[] Roster, MiningChange[] Changes);
record MiningFile(string Schema, MiningOp Original, MiningOp Current, MiningSummary Totals);

sealed class Downtime(string name)
{
    public string Name { get; } = name;
    public long TrackedSeconds { get; set; }
    public long IdleSeconds { get; set; }
    public long UnknownSeconds { get; set; }
    public long LaserSeconds { get; set; }
    public long IdleLaserSeconds { get; set; }
    public double? IdlePercent => TrackedSeconds == 0 ? null : 100d * IdleSeconds / TrackedSeconds;
    public double? LaserPercent => LaserSeconds == 0 ? null : 100d * IdleLaserSeconds / LaserSeconds;
}

sealed class MiningSummary
{
    public const string Format = "yyyy-MM-dd HH:mm:ss";
    public long ActiveSeconds { get; private set; }
    public long SharedPauseSeconds { get; private set; }
    public long UnknownSeconds { get; private set; }
    public long ExcludedSeconds { get; private set; }
    public Downtime Fleet { get; } = new("Fleet");
    public Dictionary<string, Downtime> Players { get; } = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<string, Downtime> Pilots { get; } = new(StringComparer.OrdinalIgnoreCase);

    public static DateTimeOffset ParseUtc(string value)
    {
        if (!DateTimeOffset.TryParseExact(value, Format, CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal, out var utc))
            throw new InvalidDataException($"Use UTC times in {Format} format.");
        return utc;
    }

    // Each complete row describes the interval up to the next row. Blank means unknown.
    private record Reading(string Pilot, string Player, int? Active, int? Capacity);
    private static void Count(Downtime target, Reading[] readings, long seconds)
    {
        bool on = readings.Any(x => x.Active > 0);
        if (!on && readings.Any(x => x.Active == null)) target.UnknownSeconds += seconds;
        else
        {
            target.TrackedSeconds += seconds;
            if (!on) target.IdleSeconds += seconds;
        }
        foreach (var r in readings)
        {
            if (r.Capacity is int total && r.Active is int active)
            {
                target.LaserSeconds += total * seconds;
                target.IdleLaserSeconds += (total - active) * seconds;
            }
        }
    }

    public static MiningSummary Calculate(MiningOp op)
    {
        if (op.Roster.Length is < 1 or > 20 || op.Changes.Length == 0)
            throw new InvalidDataException("Provide 1–20 pilots and at least one interval.");
        var totals = new MiningSummary();
        var capacities = new int?[op.Roster.Length];
        var roster = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        for (int i = 0; i < op.Roster.Length; i++)
        {
            var member = op.Roster[i];
            var pilot = member.Pilot.Trim();
            if (pilot.Length == 0 || !roster.Add(pilot)) throw new InvalidDataException("Give every pilot a unique name.");
            if (member.Support) continue;
            if (!string.IsNullOrWhiteSpace(member.Lasers))
            {
                if (!int.TryParse(member.Lasers, out int n) || n is < 1 or > 100)
                    throw new InvalidDataException($"Check the laser count for {pilot} or leave it blank.");
                capacities[i] = n;
            }
            totals.Pilots.Add(pilot, new Downtime(pilot));
            var owner = Owner(member);
            totals.Players.TryAdd(owner, new Downtime(owner));
        }

        var end = ParseUtc(op.EndUtc);
        for (int j = 0; j < op.Changes.Length; j++)
        {
            var row = op.Changes[j];
            var until = j + 1 < op.Changes.Length ? ParseUtc(op.Changes[j + 1].Utc) : end;
            long seconds = (long)(until - ParseUtc(row.Utc)).TotalSeconds;
            if (seconds <= 0) throw new InvalidDataException($"Check time order after row {j + 1}. The end must follow the last row.");
            if (row.Running.Length != op.Roster.Length) throw new InvalidDataException("Pilot columns do not match the roster.");
            var readings = new List<Reading>();
            for (int i = 0; i < op.Roster.Length; i++)
            {
                var m = op.Roster[i];
                string value = (row.Running[i] ?? "").Trim();
                if (m.Support || value is "-" or "–") continue;
                int? active = null;
                if (value != "" && value != "?")
                {
                    if (!int.TryParse(value, out int n) || n < 0 || n > (capacities[i] ?? 100))
                        throw new InvalidDataException($"Row {j + 1}, {m.Pilot}. Enter running lasers, ? or -.");
                    active = n;
                }
                readings.Add(new Reading(m.Pilot.Trim(), Owner(m), active, capacities[i]));
            }
            if (readings.Count == 0) { totals.ExcludedSeconds += seconds; continue; }
            if (!readings.Any(r => r.Active > 0))
            {
                if (readings.Any(r => r.Active == null)) totals.UnknownSeconds += seconds;
                else totals.SharedPauseSeconds += seconds;
                continue;
            }
            totals.ActiveSeconds += seconds;
            foreach (var reading in readings) Count(totals.Pilots[reading.Pilot], [reading], seconds);
            foreach (var group in readings.GroupBy(r => r.Player, StringComparer.OrdinalIgnoreCase))
            {
                var members = group.ToArray();
                Count(totals.Players[group.Key], members, seconds);
                Count(totals.Fleet, members, seconds);
            }
        }
        return totals;
    }
    private static string Owner(Miner m) => string.IsNullOrWhiteSpace(m.Player) ? m.Pilot.Trim() : m.Player.Trim();
}
