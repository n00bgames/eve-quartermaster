using System;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using Microsoft.Win32.SafeHandles;

namespace EQMCom;

// One selected file, no directory watch and no implicit switch to a newer session.
internal sealed class CombatRecorder
{
    internal const string Schema = "eqmcom.combat.v1";
    internal sealed record Recording(string Schema, DateTimeOffset StartedUtc, DateTimeOffset SavedUtc,
        bool IncludesEarlierRows, string State, bool IncompleteLastLine, Report Pilot)
    {
        public string DpsBasis => "Outgoing damage / inclusive first-to-last damage seconds. Includes pauses. Unknown for one second.";
        [System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
        public HaulReport? Hauling { get; init; }
    }
    private readonly string path;
    private readonly FileId identity;
    private readonly Decoder decoder;
    private readonly byte[] bytes = new byte[65536];
    private readonly char[] chars = new char[65538];
    private readonly StringBuilder pending = new();
    private readonly StringBuilder header = new();
    private readonly DateTimeOffset started = DateTimeOffset.UtcNow;
    private readonly bool includeHistory;
    private Report.CombatLog? log;
    private readonly HaulLog? travel;
    private int EventCount => log!.Count + (travel?.Count ?? 0);
    private bool skipPartial;
    private long offset;
    private int lineNumber;
    private byte[] anchor = [];
    private int persisted = -1;
    public string Output { get; }
    public Recording? LastSaved { get; private set; }
    public bool Partial => pending.Length > 0;
    public Report Snapshot() => log!.Snapshot();

    // Volume and file index distinguish a replacement even if the name and size match.
    [StructLayout(LayoutKind.Sequential)]
    private struct FileInfoWin
    {
        public uint Attributes;
        public System.Runtime.InteropServices.ComTypes.FILETIME Created, Accessed, Written;
        public uint Volume, SizeHigh, SizeLow, Links, IndexHigh, IndexLow;
    }
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GetFileInformationByHandle(SafeFileHandle file, out FileInfoWin info);
    private record struct FileId(uint Volume, uint High, uint Low);
    private static FileId Id(FileStream stream)
    {
        if (!GetFileInformationByHandle(stream.SafeFileHandle, out var info)) throw new Win32Exception();
        return new FileId(info.Volume, info.IndexHigh, info.IndexLow);
    }
    private FileStream Open() => new(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);

    internal static Report Identify(string path)
    {
        using var file = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var reader = new StreamReader(file, new UTF8Encoding(false, true), true);
        var lines = new string[5];
        for (int i = 0; i < 5; i++)
            lines[i] = reader.ReadLine() ?? throw new InvalidDataException("Wait for the pilot Gamelog header to finish.");
        return Report.Parse(string.Join("\n", lines));
    }

    public CombatRecorder(string source, Report expected, bool earlier, string directory, bool hauling = false)
    {
        if (hauling) travel = new HaulLog();
        path = source;
        includeHistory = earlier;
        using var file = Open();
        identity = Id(file);
        Span<byte> bom = stackalloc byte[3];
        file.ReadExactly(bom);
        Encoding encoding = (bom[0], bom[1]) switch
        {
            (255, 254) => new UnicodeEncoding(false, true, true),
            (254, 255) => new UnicodeEncoding(true, true, true),
            _ => new UTF8Encoding(false, true)
        };
        decoder = encoding.GetDecoder();
        offset = encoding is UnicodeEncoding ? 2 : bom.SequenceEqual(Encoding.UTF8.Preamble) ? 3 : 0;
        file.Position = offset;
        ReadThrough(file, file.Length, earlier);
        if (log == null || Snapshot().Listener != expected.Listener || Snapshot().Start != expected.Start)
            throw new InvalidDataException("The selected pilot or session changed. Choose the current Gamelog again.");
        skipPartial = !earlier && Partial;
        Directory.CreateDirectory(directory);
        Output = Path.Combine(directory, $"Combat-{started:yyyyMMdd-HHmmss}-{Guid.NewGuid().ToString("N")[..8]}.json");
        Save("Recording");
    }

    private void ReadThrough(FileStream file, long limit, bool collect)
    {
        if (limit < offset) throw new InvalidDataException("The log was truncated. Select the current Gamelog.");
        if (anchor.Length > 0)
        {
            file.Position = offset - anchor.Length;
            file.ReadExactly(bytes.AsSpan(0, anchor.Length));
            if (!bytes.AsSpan(0, anchor.Length).SequenceEqual(anchor))
                throw new InvalidDataException("The selected log was rewritten. Start a new recording.");
        }
        file.Position = offset;
        while (offset < limit)
        {
            int count = (int)Math.Min(limit - offset, bytes.Length);
            file.ReadExactly(bytes.AsSpan(0, count));
            int used = decoder.GetChars(bytes, 0, count, chars, 0, false);
            int begin = 0;
            for (int i = 0; i < used; i++)
            {
                if (chars[i] != '\n') continue;
                pending.Append(chars, begin, i - begin);
                lineNumber++;
                if (lineNumber <= 5)
                {
                    header.AppendLine(pending.ToString().TrimEnd('\r'));
                    if (lineNumber == 5)
                    {
                        var pilot = Report.Parse(header.ToString());
                        log = new Report.CombatLog(pilot.Listener, pilot.Start, travel);
                    }
                }
                else if (collect && !skipPartial) log!.Append(pending.ToString(), lineNumber);
                skipPartial = false;
                pending.Clear();
                begin = i + 1;
            }
            pending.Append(chars, begin, used - begin);
            if (pending.Length > 262144) throw new InvalidDataException("Unexpectedly long Gamelog line.");
            offset += count;
        }
        anchor = new byte[(int)Math.Min(offset, 128)];
        file.Position = offset - anchor.Length;
        file.ReadExactly(anchor);
    }

    public Recording Poll(bool stop = false, HaulEvent? marker = null)
    {
        using var file = Open();
        if (Id(file) != identity) throw new InvalidDataException("The log was replaced. Select the new session manually.");
        if (file.Length != offset || stop) ReadThrough(file, file.Length, true);
        if (marker != null) travel?.Add(marker);
        if (stop || persisted != EventCount) Save(stop ? "Stopped" : "Recording");
        return LastSaved!;
    }

    public void SaveInterrupted() => Save("Interrupted");

    private void Save(string state)
    {
        var result = new Recording(Schema, started, DateTimeOffset.UtcNow, includeHistory, state, Partial, Snapshot())
            { Hauling = travel?.Snapshot() };
        var temp = Output + ".tmp";
        using (var file = new FileStream(temp, FileMode.Create, FileAccess.Write, FileShare.None))
        {
            JsonSerializer.Serialize(file, result);
            file.Flush(true);
        }
        File.Move(temp, Output, LastSaved != null);
        LastSaved = result;
        persisted = EventCount;
    }

    internal static Recording ReadRecording(string saved)
    {
        using var stream = File.OpenRead(saved);
        var result = JsonSerializer.Deserialize<Recording>(stream);
        if (result?.Schema != Schema || result.Pilot?.Damage == null || result.Pilot.Other == null
            || string.IsNullOrWhiteSpace(result.Pilot.Listener))
            throw new InvalidDataException("Select a saved solo combat recording.");
        result.Hauling?.Validate();
        return result;
    }
}
