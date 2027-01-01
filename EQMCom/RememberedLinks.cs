using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;

namespace EQMCom;

internal sealed record SavedPair(string Token, DateTimeOffset Expires, bool Archive, bool Hauling = false)
{
    [JsonIgnore]
    internal bool IsValid => Expires > DateTimeOffset.UtcNow && Token != null &&
        Regex.IsMatch(Token, @"\Aeqmd_[1-9]\d{0,17}_[1-9]\d{0,17}_[A-Za-z0-9_-]{43}\z");
    public override string ToString() => "Saved EQM link";
}

internal sealed class RememberedLinks(string? directory = null)
{
    private readonly string folder = directory ?? Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "EQMCom", typeof(RememberedLinks).Assembly.GetName().Name!, "Pairings");

    private static byte[] Key(string listener) =>
        SHA256.HashData(Encoding.UTF8.GetBytes(listener.Trim().ToUpperInvariant()));
    private string FileName(byte[] key) => Path.Combine(folder, Convert.ToHexString(key) + ".bin");

    internal SavedPair? Read(string listener)
    {
        var key = Key(listener);
        string file = FileName(key);
        if (!File.Exists(file)) return null;
        try
        {
            var bytes = ProtectedData.Unprotect(File.ReadAllBytes(file), key, DataProtectionScope.CurrentUser);
            try
            {
                var saved = JsonSerializer.Deserialize<SavedPair>(bytes);
                if (saved?.IsValid == true) return saved;
            }
            finally { CryptographicOperations.ZeroMemory(bytes); }
        }
        catch (Exception e) when (e is CryptographicException or JsonException or IOException or UnauthorizedAccessException)
        {
            return null;
        }
        Store(listener, null);
        return null;
    }

    internal bool Store(string listener, SavedPair? saved)
    {
        var key = Key(listener);
        string file = FileName(key);
        try
        {
            if (saved == null)
            {
                if (Directory.Exists(folder)) File.Delete(file);
                return true;
            }
            Directory.CreateDirectory(folder);
            byte[] bytes = JsonSerializer.SerializeToUtf8Bytes(saved);
            string temp = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                File.WriteAllBytes(temp, ProtectedData.Protect(bytes, key, DataProtectionScope.CurrentUser));
                File.Move(temp, file, true);
            }
            finally
            {
                CryptographicOperations.ZeroMemory(bytes);
                File.Delete(temp);
            }
            return true;
        }
        catch (Exception e) when (e is CryptographicException or IOException or UnauthorizedAccessException)
        {
            return false;
        }
    }

    internal static void Verify()
    {
        var path = Path.Combine("obj", "recorder-test", Guid.NewGuid().ToString("N"));
        var cache = new RememberedLinks(path);
        var value = new SavedPair("eqmd_1_2_" + new string('a', 43), DateTimeOffset.UtcNow.AddDays(1), true);
        const string pilot = "Training One";
        if (!cache.Store(pilot, value) || new RememberedLinks(path).Read("training one") != value ||
            cache.Read("Training Two") != null) throw new Exception("Pairing persistence failed");
        var file = Directory.GetFiles(path)[0];
        if (Encoding.UTF8.GetString(File.ReadAllBytes(file)).Contains(value.Token))
            throw new Exception("Unprotected pairing");
        File.WriteAllBytes(file, [1,2,3]);
        if (cache.Read(pilot) != null || !cache.Store(pilot, value with { Expires = DateTimeOffset.UtcNow.AddDays(-1) }) ||
            cache.Read(pilot) != null || !cache.Store(pilot, value) || !cache.Store(pilot, null) ||
            File.Exists(file)) throw new Exception("Pairing expiration or removal failed");
        Console.WriteLine("Windows-protected pairing, pilot isolation, corruption, expiry and removal passed.");
    }
}

public partial class CombatWindow
{
    private readonly RememberedLinks links = new();
    private SavedPair? savedPair;

    private void ShowLink(SavedPair? saved)
    {
        savedPair = saved;
        Reuse.IsChecked = saved != null;
        Reuse.Content = saved == null ? "" :
            $"Reconnect until {saved.Expires.ToLocalTime():g}  •  {(saved.Hauling ? "Combat + hauling" : saved.Archive ? "Save combat" : "Live totals only")}";
        SavedPanel.Visibility = saved == null ? Visibility.Collapsed : Visibility.Visible;
        LinkStatus.Text = saved == null ? "No separate Journey link" : "Saved link available. A new code takes priority.";
    }

    private void ForgetOnPC(object sender, RoutedEventArgs e)
    {
        if (source == null || !SavedPanel.IsEnabled) return;
        if (links.Store(source.Listener, null))
        {
            ShowLink(null);
            LinkStatus.Text = "Forgot this pilot on this PC. Use Disconnect and clear in EQM to revoke access.";
        }
        else LinkStatus.Text = "Could not remove link. Use Disconnect and clear in EQM to revoke access.";
    }

    private async Task<bool> ConnectRecorder(LiveCombat client, string code, string pilot)
    {
        if (!await client.Pair(code, pilot, Reuse.IsChecked == true ? savedPair : null))
        {
            if (client.DeviceRejected)
            {
                links.Store(pilot, null);
                ShowLink(null);
            }
            return false;
        }
        if (code.Length > 0)
        {
            bool stored = links.Store(pilot, client.Device);
            ShowLink(stored ? client.Device : null);
            StorageNotice.Visibility = stored ? Visibility.Collapsed : Visibility.Visible;
        }
        return true;
    }
}
