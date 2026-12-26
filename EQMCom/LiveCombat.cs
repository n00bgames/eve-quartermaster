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
    private int sequence;
    private DateTimeOffset next;
    private Task? sending;
    public string Status { get; private set; } = "Local only";
    public bool Connected => token != null;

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
        request.Content = JsonContent.Create(payload);
        return await http.SendAsync(request);
    }

    internal async Task<bool> Pair(string code, string listener)
    {
        if (!Regex.IsMatch(code, @"^eqmc_[1-9]\d{0,17}_[1-9]\d{0,17}_[A-Za-z0-9_-]{43}$"))
        {
            Status = "Enter the one-time code from My Journey.";
            return false;
        }
        try
        {
            using var response = await Send("exchange", code, new { listener });
            if (response.IsSuccessStatusCode)
            {
                var reply = await response.Content.ReadFromJsonAsync<JsonElement>();
                string? credential = reply.GetProperty("token").GetString();
                if (credential?.StartsWith("eqmu_", StringComparison.Ordinal) != true)
                    throw new JsonException();
                token = credential;
                Status = "Paired with EQM";
                return true;
            }
            Status = response.StatusCode == HttpStatusCode.Forbidden
                ? "Check pilot name and permissions in My Journey."
                : "Pairing failed. Create a fresh code in My Journey.";
        }
        catch (Exception) { Status = "EQM unavailable. Retry or leave the code empty to record locally."; }
        return false;
    }

    public void Offer(Report pilot)
    {
        if (token == null || sending?.IsCompleted == false || DateTimeOffset.UtcNow < next) return;
        next = DateTimeOffset.UtcNow.AddSeconds(5);
        sending = Upload(pilot, false);
    }

    internal async Task Finish(Report pilot)
    {
        if (sending != null) await sending;
        await Upload(pilot, true);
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
