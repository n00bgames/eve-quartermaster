using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace EQMCom;

// Times are differences between observed events, never estimates of gate animation length.
internal sealed record HaulEvent(DateTimeOffset At, string Kind, int? Line,
    string? From = null, string? To = null, long? LegSeconds = null, bool Gap = false);
internal sealed record HaulTrip(HaulEvent[] Events)
{
    public int Jumps => Events.Count(e => e.Kind == "Jump");
    public long? Seconds => Events[0].Kind == "Undock" && Events[^1].Kind == "Dock"
        ? (long)(Events[^1].At - Events[0].At).TotalSeconds : null;
}
internal sealed record HaulReport(HaulTrip[] Trips)
{
    public int Jumps => Trips.Sum(t => t.Jumps);
    public int Completed => Trips.Count(t => t.Seconds.HasValue);
    public long? TotalSeconds => Completed == 0 ? null : Trips.Sum(t => t.Seconds ?? 0);

    internal void Validate()
    {
        if (Trips == null || Trips.Any(t => t?.Events == null || t.Events.Length == 0 ||
                t.Events.Any(e => e == null || e.Kind is not ("Jump" or "Undock" or "Dock"))))
            throw new InvalidDataException("Invalid hauling data in this recording.");
    }
}

internal sealed class HaulLog
{
    private static readonly Regex Jump = new(@"^Jumping from (?<from>[A-Za-z0-9 -]{1,64}) to (?<to>[A-Za-z0-9 -]{1,64})\.?$",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant | RegexOptions.NonBacktracking);
    private static readonly Regex Undock = new(@"^Undocking from .+ to (?<system>[A-Za-z0-9 -]{1,64}) solar system\.?$",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant | RegexOptions.NonBacktracking);
    private static readonly Regex Dock = new(@"^Dock(?:ing|ed) (?:at|in|to|into) .+",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant | RegexOptions.NonBacktracking);
    private static readonly Regex Spaces = new(@"\s+");
    private readonly List<List<HaulEvent>> trips = new();
    public int Count { get; private set; }
    private HaulReport? snapshot;
    internal HaulReport Snapshot() => snapshot ??= new(trips.Select(t => new HaulTrip(t.ToArray())).ToArray());

    internal void Append(DateTimeOffset at, int line, string category, string message)
    {
        bool transition = category.Equals("None", StringComparison.OrdinalIgnoreCase);
        if (!transition && !category.Equals("notify", StringComparison.OrdinalIgnoreCase)) return;
        var text = Spaces.Replace(message.Trim(), " ");
        if (transition && Jump.Match(text) is { Success: true } jump)
            Add(new(at, "Jump", line, jump.Groups["from"].Value, jump.Groups["to"].Value));
        else if (text.StartsWith("Undocking from ", StringComparison.OrdinalIgnoreCase))
        {
            var match = Undock.Match(text);
            Add(new(at, "Undock", line, To: match.Success ? match.Groups["system"].Value : null));
        }
        else if (Dock.IsMatch(text) && (transition || text.StartsWith("Docked ", StringComparison.OrdinalIgnoreCase)))
            Add(new(at, "Dock", line));
    }

    internal void Add(HaulEvent item)
    {
        var current = trips.LastOrDefault();
        var last = current?.LastOrDefault();
        bool open = last != null && last.Kind != "Dock";
        if (last != null && (item.At < last.At ||
            (item.At == last.At && item.Kind == last.Kind && item.From == last.From && item.To == last.To))) return;
        if (item.Kind == "Dock" && !open) return;
        if (item.Kind == "Undock" && item.Line == null && open) return;
        if (item.Kind == "Undock" && last?.Kind == "Undock" && (item.At - last.At).TotalSeconds <= 10) return;
        if (!open || item.Kind == "Undock")
        {
            current = new();
            trips.Add(current);
        }
        else
        {
            bool gap = item.From != null && last!.To != null &&
                !string.Equals(item.From, last.To, StringComparison.OrdinalIgnoreCase);
            item = item with { Gap = gap, LegSeconds = gap ? null : (long)(item.At - last!.At).TotalSeconds };
        }
        current!.Add(item);
        snapshot = null;
        Count++;
    }
}

public partial class CombatWindow
{
    private HaulReport? displayedTravel;
    private void TravelLabel(bool paired) => HaulTitle.Text = paired
        ? "Hauling   /   Save to EQM on stop" : "Hauling   /   Local trip log";
    private bool marking;
    private static string Duration(long? seconds) => seconds is long n
        ? $"{n / 3600:00}:{n / 60 % 60:00}:{n % 60:00}" : "—";

    private void ModeChanged(object sender, SelectionChangedEventArgs args)
    {
        if (HaulPanel == null) return;
        bool hauling = Mode.SelectedIndex == 1;
        HaulPanel.Visibility = hauling ? Visibility.Visible : Visibility.Collapsed;
        Earlier.Content = hauling ? "Include earlier combat and travel in this log" : "Include combat already in this log";
        if (hauling)
        {
            ShowTravel(displayedTravel);
            if (IsVisible && WindowState == WindowState.Normal && Height < 1040)
            {
                var screen = System.Windows.Forms.Screen.FromHandle(new System.Windows.Interop.WindowInteropHelper(this).Handle);
                var scale = System.Windows.Media.VisualTreeHelper.GetDpi(this).DpiScaleY;
                var area = screen.WorkingArea;
                Height = Math.Max(Height, Math.Min(1040, area.Height / scale));
                Top = Math.Max(area.Top / scale, Math.Min(Top, area.Bottom / scale - Height));
            }
        }
    }

    private void TravelControls(bool idle, bool recording)
    {
        Mode.IsEnabled = idle && (source != null || shown == null);
        bool open = displayedTravel?.Trips.LastOrDefault()?.Events[^1].Kind is "Undock" or "Jump";
        MarkUndock.IsEnabled = recording && !marking && !open;
        MarkDock.IsEnabled = recording && !marking && open;
    }

    private async void MarkTravel(object sender, RoutedEventArgs e)
    {
        if (active == null || marking || Mode.SelectedIndex != 1) return;
        var current = active;
        var at = DateTimeOffset.FromUnixTimeSeconds(DateTimeOffset.UtcNow.ToUnixTimeSeconds());
        marking = true;
        try
        {
            MarkUndock.IsEnabled = MarkDock.IsEnabled = false;
            while (busy && current == active) await Task.Delay(20);
            if (current == active) await Poll(false, new HaulEvent(at, sender == MarkUndock ? "Undock" : "Dock", null));
        }
        finally { marking = false; UpdateControls(); }
    }

    internal void ShowTravel(HaulReport? report)
    {
        displayedTravel = report;
        var trips = report?.Trips ?? [];
        JumpCount.Text = (report?.Jumps ?? 0).ToString("N0");
        TripCount.Text = $"{report?.Completed ?? 0} / {trips.Length}";
        TravelTime.Text = Duration(report?.TotalSeconds);
        var last = trips.LastOrDefault()?.Events[^1];
        LastLeg.Text = Duration(last?.LegSeconds);
        var entries = trips.SelectMany((trip, index) => trip.Events.Select(item => new
        {
            Trip = index + 1,
            Time = item.At.UtcDateTime.ToString("MM-dd HH:mm:ss"),
            Action = item.Kind + (item.Line == null ? " *" : ""),
            Route = item.Kind == "Jump" ? $"{item.From}  →  {item.To}" : item.To ?? "—",
            Leg = item.Gap ? "Gap" : Duration(item.LegSeconds),
            Total = item.Kind == "Dock" ? Duration(trip.Seconds) : "—"
        })).ToArray();
        TravelRows.ItemsSource = entries;
        if (entries.Length > 0) TravelRows.ScrollIntoView(entries[^1]);
        TravelHint.Text = last == null ? "Waiting for an undock or jump. Use the buttons if EVE omits an event." :
            last.Kind == "Dock" ? (trips[^1].Seconds.HasValue ? "Docked. Trip time includes the final leg to dock." : "Docked. Undock missing, so full trip time is unknown.") :
            trips[^1].Events[0].Kind == "Jump" ? "Undock missing. Full trip time is unknown." :
            $"Undocked at {trips[^1].Events[0].At:HH:mm:ss} UTC. No dock recorded yet.";
        if (trips.Any(t => t.Events.Any(e => e.Gap))) TravelHint.Text += " Route gap detected.";
    }
}
