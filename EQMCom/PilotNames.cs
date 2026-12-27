using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace EQMCom;

internal record Callsign(string Display, string Pronunciation)
{
    public string Say(string fallback) => Pronunciation.Length > 0 ? Pronunciation : Display.Length > 0 ? Display : fallback;
}

internal sealed class PilotNames
{
    internal static readonly string SettingsPath = Path.Combine(AppContext.BaseDirectory, "pilot-names.json");
    public Dictionary<string, Callsign> ReplayNames { get; init; } = new();
    public Dictionary<string, Callsign> Characters { get; init; } = new(StringComparer.OrdinalIgnoreCase);

    internal static Callsign Validate(string display, string pronunciation)
    {
        string Clean(string text)
        {
            text = text.Trim();
            if (text.Length > 40 || text.Length != 0 && !Regex.IsMatch(text, @"\A[\p{L}\p{N}][\p{L}\p{N}\p{M} .’'_-]*\z"))
                throw new InvalidDataException("Use up to 40 characters. Start with a letter or number. Spaces, hyphens, apostrophes, periods and underscores are allowed.");
            return text;
        }
        return new Callsign(Clean(display), Clean(pronunciation));
    }

    public void Set(string key, bool simulated, string display, string pronunciation)
    {
        var value = Validate(display, pronunciation);
        var map = simulated ? ReplayNames : Characters;
        if (value.Display == "" && value.Pronunciation == "") map.Remove(key);
        else map[key] = value;
    }

    public void Apply(Replay replay)
    {
        foreach (var pilot in replay.Pilots)
        {
            string original = Replay.Callsigns[pilot.Slot];
            var saved = ReplayNames.GetValueOrDefault(original);
            pilot.Name = saved is { Display.Length: > 0 } ? saved.Display : original;
            pilot.SpokenName = saved?.Say(original) ?? original;
        }
    }

    public string Label(string listener)
    {
        var value = Characters.GetValueOrDefault(listener);
        return value is { Display.Length: > 0 } ? $"{value.Display}  ·  {listener}" : listener;
    }

    public void Save(string? path = null)
    {
        path ??= SettingsPath;
        var temp = path + ".tmp";
        File.WriteAllText(temp, JsonSerializer.Serialize(this, new JsonSerializerOptions { WriteIndented = true }));
        File.Move(temp, path, true);
    }

    public static PilotNames Load(string? path = null)
    {
        var result = new PilotNames();
        path ??= SettingsPath;
        if (!File.Exists(path)) return result;
        try
        {
            var data = JsonSerializer.Deserialize<PilotNames>(File.ReadAllText(path)) ?? throw new InvalidDataException();
            foreach (var (key, value) in data.ReplayNames)
                if (Replay.Callsigns.Contains(key)) result.Set(key, true, value.Display, value.Pronunciation);
            foreach (var (key, value) in data.Characters)
                result.Set(key, false, value.Display, value.Pronunciation);
            return result;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"Could not load pilot names ({ex.GetType().Name}). Using defaults.");
            return new PilotNames();
        }
    }
}
