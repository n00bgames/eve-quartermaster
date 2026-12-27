using System;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading.Tasks;

namespace EQMCom;

// The upload-only credential exists for a single recording, in memory only.
internal sealed class LiveCombat : IDisposable
{
    private readonly HttpClient http;
    private string? token;
    private bool archive;
    internal bool SaveHauling { get; private set; }
    private int sequence;
    private DateTimeOffset next;
    private Task? sending;
    public string Status { get; private set; } = "Local only";
    public bool Connected => token != null;
    internal SavedPair? Device { get; private set; }
    internal bool DeviceRejected { get; private set; }

    internal LiveCombat(HttpMessageHandler? handler = null)
    {
        http = new HttpClient(handler ?? new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false })
        {
            BaseAddress = new Uri("https://eqm.easyduneadmin.app/api/commander/"),
            Timeout = TimeSpan.FromSeconds(5)
        };
    }

    private async Task<HttpResponseMessage> Send(string route, string credential, object payload)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, route);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", credential);
        if (route == "exchange") request.Headers.Add("X-EQM-Device", "1");
        request.Content = JsonContent.Create(payload);
        return await http.SendAsync(request);
    }

    internal async Task<bool> Pair(string code, string listener, SavedPair? saved = null)
    {
        bool resume = code.Length == 0 && saved != null;
        if (resume && !saved!.IsValid)
        {
            DeviceRejected = true;
            Status = "Saved link expired. Create a new code in My Journey.";
            return false;
        }
        if (!resume && !Regex.IsMatch(code, @"^eqmc_[1-9]\d{0,17}_[1-9]\d{0,17}_[A-Za-z0-9_-]{43}$"))
        {
            Status = "Enter the one-time code from My Journey.";
            return false;
        }
        try
        {
            using var response = resume ? await Send("resume", saved!.Token, new { listener })
                                        : await Send("exchange", code, new { listener });
            if (response.IsSuccessStatusCode)
            {
                var reply = await response.Content.ReadFromJsonAsync<JsonElement>();
                string? credential = reply.GetProperty("token").GetString();
                if (credential?.StartsWith("eqmu_", StringComparison.Ordinal) != true)
                    throw new JsonException();
                archive = reply.TryGetProperty("archive", out var consent) && consent.ValueKind == JsonValueKind.True;
                SaveHauling = archive && reply.TryGetProperty("hauling", out var routes) && routes.ValueKind == JsonValueKind.True;
                if (resume && (archive != saved!.Archive || SaveHauling != saved.Hauling))
                {
                    Status = "History preference changed. Pair again in My Journey.";
                    DeviceRejected = true;
                    return false;
                }
                if (!resume && reply.TryGetProperty("device_token", out var device))
                {
                    Device = new SavedPair(device.GetString() ?? "", reply.GetProperty("device_expires_at").GetDateTimeOffset(), archive, SaveHauling);
                    if (!Device.IsValid) throw new JsonException();
                }
                token = credential;
                Status = SaveHauling ? "Paired • save combat and hauling on stop" :
                    archive ? "Paired • save combat on stop" : "Paired with EQM";
                return true;
            }
            DeviceRejected = resume && response.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden or HttpStatusCode.NotFound;
            Status = DeviceRejected ? "Saved link revoked or expired. Create a new code in My Journey."
                : response.StatusCode == HttpStatusCode.Forbidden
                ? "Check pilot name and permissions in My Journey."
                : resume ? "Cannot reconnect. Retry or uncheck reconnect to record locally."
                : "Pairing failed. Create a fresh code in My Journey.";
        }
        catch (Exception) { Status = "EQM unavailable. Retry or clear the code and uncheck reconnect to record locally."; }
        return false;
    }

    public void Offer(Report pilot)
    {
        if (token == null || sending?.IsCompleted == false || DateTimeOffset.UtcNow < next) return;
        next = DateTimeOffset.UtcNow.AddSeconds(5);
        sending = Upload(pilot, false);
    }

    internal async Task Finish(CombatRecorder.Recording recording)
    {
        if (sending != null) await sending;
        bool sendTrips = SaveHauling && recording.Hauling?.Trips.Length > 0;
        bool requested = archive && (recording.Pilot.Damage.Length > 0 || sendTrips);
        bool saved = false;
        if (requested && token != null)
        {
            try
            {
                // Keep the original v1 property casing for both import and paired uploads.
                // Older pairings and combat-only links must never upload itineraries.
                using var body = JsonDocument.Parse(JsonSerializer.SerializeToUtf8Bytes(sendTrips ? recording : recording with { Hauling = null }));
                using var response = await Send("recording", token, body.RootElement);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>();
                    saved = result.GetProperty("id").GetInt32() > 0 && (!sendTrips ||
                        result.TryGetProperty("hauling_saved", out var ack) && ack.ValueKind == JsonValueKind.True);
                }
            }
            catch (Exception) { /* Keep the local v1 file available for manual import. */ }
        }
        await Upload(recording.Pilot, true);
        if (requested) Status = saved ? (sendTrips ? "Hauling history saved in EQM" : "Combat history saved in EQM")
                                      : "History unconfirmed • import local JSON in EQM";
        token = null;
    }

    private async Task Upload(Report pilot, bool finished)
    {
        if (token == null) return;
        var sample = new
        {
            sequence = ++sequence, dealt = pilot.Dealt, taken = pilot.Taken, hits_out = pilot.OutgoingHits,
            hits_in = pilot.IncomingHits, largest_out = pilot.LargestOutgoing ?? 0,
            largest_in = pilot.LargestIncoming ?? 0, other = pilot.Unclassified,
            span = pilot.CombatSeconds ?? 0, finished
        };
        try
        {
            using var response = await Send("sample", token, sample);
            if (response.IsSuccessStatusCode)
            {
                var reply = await response.Content.ReadFromJsonAsync<JsonElement>();
                if (reply.GetProperty("ack").GetInt32() != sample.sequence) throw new JsonException();
                Status = finished ? "Final totals sent to EQM" : $"EQM updated {DateTimeOffset.UtcNow:HH:mm:ss} UTC";
                return;
            }
            if ((int)response.StatusCode is 401 or 403 or 404 or 409 or 422)
            {
                token = null;
                Status = "EQM link ended. Recording remains local.";
                return;
            }
        }
        catch (Exception) { /* The next cumulative sample recovers missed updates. */ }
        Status = finished ? "Final update unavailable. Local file saved." : "EQM offline. Local recording continues, retrying.";
    }

    public void Dispose()
    {
        token = null;
        http.Dispose();
    }
}
