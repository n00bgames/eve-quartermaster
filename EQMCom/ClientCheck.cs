using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace EQMCom;

// A point-in-time comparison. No handle is retained between checks.
record ClientCheck(string[] Names, string? Profile, string PreviewStatus)
{
    internal static string[] PilotNames()
    {
        var names = new List<string>();
        foreach (var process in Process.GetProcessesByName("exefile"))
        {
            using (process)
            {
                try
                {
                    string title = process.MainWindowTitle;
                    if (process.MainWindowHandle != IntPtr.Zero && title.StartsWith("EVE - ", StringComparison.Ordinal))
                        names.Add(title[6..].Trim());
                }
                catch (InvalidOperationException) { }
                catch (System.ComponentModel.Win32Exception) { }
            }
        }
        return names.ToArray();
    }

    public static ClientCheck Snapshot()
    {
        var names = PilotNames();
        var previews = Process.GetProcessesByName("EVE-X-Preview");
        try
        {
            ClientCheck Missing(string reason) => new(names, null, reason);
            if (previews.Length == 0) return Missing("EVE-X-Preview offline");
            if (previews.Length != 1) return Missing("Multiple preview instances");
            var exe = previews[0].MainModule?.FileName;
            if (exe == null) return Missing("Profile unavailable");
            var file = new FileInfo(Path.ChangeExtension(exe, ".json"));
            if (!file.Exists || file.Length > 2_000_000) return Missing("Profile unavailable");
            using var doc = JsonDocument.Parse(File.ReadAllText(file.FullName));
            var root = doc.RootElement;
            var last = root.GetProperty("global_Settings").GetProperty("LastUsedProfile").GetString();
            var profile = root.GetProperty("_Profiles").GetProperty(last!).GetProperty("Hotkeys");
            if (profile.ValueKind != JsonValueKind.Array) return Missing("Unsupported profile");
            return new(names, profile.GetRawText(), "EVE-X last saved profile");
        }
        catch (Exception) { return new(names, null, "Profile unavailable"); }
        finally { foreach (var p in previews) p.Dispose(); }
    }

    public string Describe(string name)
    {
        if (Names.Count(n => n.Equals(name, StringComparison.OrdinalIgnoreCase)) != 1)
            return "Unassigned  /  No unique EVE window";
        if (Profile == null) return $"Window matched  /  {PreviewStatus}";
        using var bindings = JsonDocument.Parse(Profile);
        var shortcuts = bindings.RootElement.EnumerateArray()
            .Where(b => b.ValueKind == JsonValueKind.Object)
            .SelectMany(b => b.EnumerateObject())
            .Where(p => p.Name.Equals(name, StringComparison.OrdinalIgnoreCase) && p.Value.ValueKind == JsonValueKind.String)
            .Select(p => p.Value.GetString()?.Trim()).Where(x => !string.IsNullOrWhiteSpace(x)).ToArray();
        var key = shortcuts.Length switch
        {
            0 => "No individual shortcut",
            1 => shortcuts[0],
            _ => "Multiple bindings"
        };
        return $"Window matched  /  {PreviewStatus}  /  {key}";
    }
}
