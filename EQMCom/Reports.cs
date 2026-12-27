using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace EQMCom;

record Damage(int Line, DateTimeOffset At, int Amount, bool Outgoing);
record OtherCombat(int Line, DateTimeOffset At);
record Visit(long Id, DateTimeOffset First, DateTimeOffset Last, long SystemId, string System, bool GapBefore);
record Hull(long VisitId, DateTimeOffset First, DateTimeOffset Last, long TypeId, string Ship);
record Journey(long EveId, Visit[] Visits, Hull[] Hulls, bool Partial)
{
    // Accept the private Journey history response or one export-history page.
    public static Journey Read(string json, string listener, DateTimeOffset start, DateTimeOffset end)
    {
        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;
        bool more = root.TryGetProperty("next_cursor", out var cursor) && cursor.ValueKind == JsonValueKind.String;
        if (root.TryGetProperty("history", out var history)) root = history;
        var character = root.GetProperty("character");
        if (!String.Equals(character.GetProperty("name").GetString(), listener, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("The Journey character does not match the game log listener.");
        var systems = root.GetProperty("systems").EnumerateArray().ToDictionary(
            s => s.GetProperty("system_id").GetInt64(), s => s.GetProperty("name").GetString());
        DateTimeOffset First(JsonElement e) => e.GetProperty("first_seen_at").GetDateTimeOffset();
        DateTimeOffset Last(JsonElement e) => e.GetProperty("last_seen_at").GetDateTimeOffset();
        bool InRange(JsonElement e) => First(e) <= end && Last(e) >= start && First(e) <= Last(e);
        var visits = root.GetProperty("visits").EnumerateArray().Where(InRange).Select(v =>
        {
            long sid = v.GetProperty("system_id").GetInt64();
            return new Visit(v.GetProperty("id").GetInt64(), First(v), Last(v), sid,
                systems.GetValueOrDefault(sid) ?? $"System {sid}", v.GetProperty("gap_before").GetBoolean());
        }).OrderBy(v => v.First).ToArray();
        var byId = visits.ToDictionary(v => v.Id);
        var hulls = new List<Hull>();
        foreach (var s in root.GetProperty("ship_segments").EnumerateArray().Where(InRange))
        {
            long id = s.GetProperty("visit_id").GetInt64();
            if (!byId.TryGetValue(id, out var v) || v.SystemId != s.GetProperty("system_id").GetInt64()
                || First(s) < v.First || Last(s) > v.Last) continue;
            hulls.Add(new Hull(id, First(s), Last(s), s.GetProperty("ship_type_id").GetInt64(),
                s.GetProperty("ship_name").GetString() ?? "Unknown ship"));
        }
        bool partial = more || root.GetProperty("truncated").GetBoolean() || root.GetProperty("ship_segments_truncated").GetBoolean()
            || root.GetProperty("from_at").GetDateTimeOffset() > start || root.GetProperty("to_at").GetDateTimeOffset() <= end
            || (root.TryGetProperty("visit_offset", out var offset) && offset.GetInt32() > 0);
        return new Journey(character.GetProperty("eve_id").GetInt64(), visits, hulls.ToArray(), partial);
    }
}

sealed record Report(string Listener, DateTimeOffset Start, DateTimeOffset Last, Damage[] Damage,
    OtherCombat[] Other, Journey? History = null)
{
    public int Unclassified => Other.Length;
    public int OutgoingHits => Damage.Count(d => d.Outgoing);
    public int IncomingHits => Damage.Length - OutgoingHits;
    public int? LargestOutgoing => Damage.Where(d => d.Outgoing).Max(d => (int?)d.Amount);
    public int? LargestIncoming => Damage.Where(d => !d.Outgoing).Max(d => (int?)d.Amount);
    public long Dealt => Damage.Where(d => d.Outgoing).Sum(d => (long)d.Amount);
    public long Taken => Damage.Where(d => !d.Outgoing).Sum(d => (long)d.Amount);
    public long? CombatSeconds => Damage.Length == 0 ? null :
        1 + (long)(Damage.Max(d => d.At) - Damage.Min(d => d.At)).TotalSeconds;
    public double? Dps => CombatSeconds is > 1 ? (double)Dealt / CombatSeconds : null;

    private static readonly Regex Entry = new(@"^\[\s*(\d{4}\.\d\d\.\d\d \d\d:\d\d:\d\d)\s*\]\s*\(([^)]+)\)\s*(.*)$");
    private static readonly Regex Hit = new(@"^\s*(\d{1,3}(?:,\d{3})+|\d+)\s+(to|from)\s+", RegexOptions.IgnoreCase);
    private static readonly Regex Tags = new(@"<[^<>]*>", RegexOptions.NonBacktracking);
    private static DateTimeOffset Utc(string value) => DateTimeOffset.ParseExact(value, "yyyy.MM.dd HH:mm:ss",
        CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal);

    public static Report Load(string path)
    {
        using var stream = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        if (stream.Length > 64 * 1024 * 1024) throw new InvalidDataException("Select a log under 64 MB.");
        using var reader = new StreamReader(stream, new UTF8Encoding(false, true), true);
        string text = reader.ReadToEnd();
        int complete = text.LastIndexOf('\n');
        return Parse(text[..(complete + 1)]);
    }

    internal static Report Parse(string text)
    {
        var rows = text.Split('\n');
        if (rows.Length < 5 || rows[1].Trim() != "Gamelog" || !rows[2].Trim().StartsWith("Listener:")
            || !rows[3].Trim().StartsWith("Session Started:"))
            throw new InvalidDataException("Select a named English EVE Gamelog.");
        var name = rows[2].Split(':', 2)[1].Trim();
        if (name.Length == 0) throw new InvalidDataException("Unassigned startup log.");
        var start = Utc(rows[3].Split(':', 2)[1].Trim());
        var accumulator = new CombatLog(name, start);
        for (int i = 5; i < rows.Length; i++)
            accumulator.Append(rows[i], i + 1);
        return accumulator.Snapshot();
    }

    internal sealed class CombatLog(string listener, DateTimeOffset session, HaulLog? travel = null)
    {
        private DateTimeOffset last;
        private readonly List<OtherCombat> unknown = new();
        private readonly List<Damage> records = new();
        public int Count => records.Count + unknown.Count;
        public Report Snapshot() => new(listener, session, last < session ? session : last, records.ToArray(), unknown.ToArray());
        public void Append(string row, int number)
        {
            var entry = Entry.Match(row);
            if (!entry.Success) return;
            var at = Utc(entry.Groups[1].Value);
            if (at < session) return;
            if (at > last) last = at;
            if (!entry.Groups[2].Value.Equals("combat", StringComparison.OrdinalIgnoreCase))
            {
                travel?.Append(at, number, entry.Groups[2].Value, Tags.Replace(entry.Groups[3].Value, " "));
                return;
            }
            string line = Tags.Replace(entry.Groups[3].Value, " ");
            var hit = Hit.Match(line);
            if (!hit.Success || !int.TryParse(hit.Groups[1].Value, NumberStyles.AllowThousands,
                    CultureInfo.InvariantCulture, out int amount) || amount == 0)
            {
                unknown.Add(new OtherCombat(number, at));
                return;
            }
            records.Add(new Damage(number, at, amount, hit.Groups[2].Value.Equals("to", StringComparison.OrdinalIgnoreCase)));
        }
    }

    public Report During(DateTimeOffset from, DateTimeOffset until)
    {
        bool Within(DateTimeOffset at) => at >= from && at < until;
        var visits = History?.Visits.Where(v => v.Last >= from && v.First < until).ToArray() ?? [];
        var ids = visits.Select(v => v.Id).ToHashSet();
        return this with
        {
            Damage = Damage.Where(d => Within(d.At)).ToArray(),
            Other = Other.Where(o => Within(o.At)).ToArray(),
            History = History == null ? null : History with
            {
                Visits = visits,
                Hulls = History.Hulls.Where(h => ids.Contains(h.VisitId) && h.Last >= from && h.First < until).ToArray()
            }
        };
    }

    public static Report[] LoadGroup(string[] files)
    {
        if (files.Length is < 1 or > 3) throw new InvalidDataException("Choose one to three files, one per pilot.");
        return ValidateGroup(files.Select(Load).ToArray());
    }

    internal static Report[] ValidateGroup(Report[] reports)
    {
        if (reports.Select(r => r.Listener).Distinct(StringComparer.OrdinalIgnoreCase).Count() != reports.Length)
            throw new InvalidDataException("Choose one game log per distinct pilot. Review relogs separately.");
        return reports.OrderBy(r => r.Start).ToArray();
    }
}
