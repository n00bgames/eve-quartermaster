using Microsoft.Win32;
using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace EQMCom;

partial class Board
{
    private async void ReviewLogs(object sender, RoutedEventArgs e)
    {
        Pause();
        Draw();
        string logs = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), @"EVE\logs\Gamelogs");
        var dialog = new OpenFileDialog
        {
            Multiselect = true,
            Title = "Select one to three pilot Gamelogs",
            Filter = "EVE Gamelogs|*.txt",
            InitialDirectory = Directory.Exists(logs) ? logs : ""
        };
        if (dialog.ShowDialog(this) != true) return;
        IsEnabled = false;
        try
        {
            var files = dialog.FileNames;
            var pair = await Task.Run(() => Report.LoadGroup(files));
            IsEnabled = true;
            if (IsLoaded) CreateReview(pair).ShowDialog();
        }
        catch (Exception ex) { MessageBox.Show(this, ex.Message, "Cannot review logs"); }
        finally { IsEnabled = true; }
    }

    internal Window CreateReview(Report[] source, ClientCheck? check = null, bool test = false)
    {
        var panel = new StackPanel { Margin = new Thickness(24) };
        var window = new Window
        {
            Title = "EQM Commander  •  Session review",
            Icon = this.Icon,
            WindowStartupLocation = WindowStartupLocation.CenterOwner,
            Width = 860,
            Height = Math.Min(source.Length == 3 ? 900 : 740, SystemParameters.WorkArea.Height),
            MinWidth = 760,
            MinHeight = 480,
            Background = Background,
            Foreground = Brushes.White,
            Content = new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto }
        };
        if (!test) window.Owner = this;
        window.Resources[typeof(Button)] = FindResource(typeof(Button));
        Button ActionButton(string title, RoutedEventHandler click)
        {
            var button = new Button { Content = title, HorizontalAlignment = HorizontalAlignment.Left };
            button.Click += click;
            return button;
        }

        const string format = "yyyy-MM-dd HH:mm:ss";
        var earliest = source.Min(r => r.Start);
        var latest = source.Max(r => r.Last).AddSeconds(1);
        var from = earliest;
        var until = latest;
        string activity = "";
        var filters = new StackPanel { Margin = new Thickness(0, 12, 0, 0) };
        var fields = new StackPanel { Orientation = Orientation.Horizontal };
        TextBox Field(string title, string value, int width)
        {
            var column = new StackPanel { Margin = new Thickness(0, 0, 10, 0) };
            column.Children.Add(Text(title, 12, MutedText));
            var input = new TextBox
            {
                Text = value,
                Width = width,
                FontSize = 14,
                Padding = new Thickness(6),
                Background = ColorOf("#202E40"),
                Foreground = Brushes.White,
                BorderThickness = new Thickness(0),
                Margin = new Thickness(0, 4, 0, 0),
                MaxLength = 100
            };
            column.Children.Add(input);
            fields.Children.Add(column);
            return input;
        }
        var label = Field("Activity or mission name", "", 200);
        var start = Field("From UTC", from.ToString(format, CultureInfo.InvariantCulture), 166);
        var end = Field("Until UTC (excluded)", until.ToString(format, CultureInfo.InvariantCulture), 166);
        var apply = ActionButton("Apply", (_, _) =>
        {
            bool Parse(string input, out DateTimeOffset at) => DateTimeOffset.TryParseExact(input.Trim(), format,
                CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal, out at);
            if (!Parse(start.Text, out var a) || !Parse(end.Text, out var b) || b <= a || b <= earliest || a >= latest)
            {
                MessageBox.Show(window, "Enter an overlapping UTC range in yyyy-MM-dd HH:mm:ss format. The end must follow the start.", "Check times");
                return;
            }
            from = a;
            until = b;
            activity = label.Text.Trim();
            Render();
        });
        apply.VerticalAlignment = VerticalAlignment.Bottom;
        fields.Children.Add(apply);
        filters.Children.Add(fields);
        void Render()
        {
            panel.Children.Clear();
            var pair = source.Select(report => report.During(from, until)).ToArray();
            var top = new DockPanel();
            var export = ActionButton("Save local report", (_, _) =>
            {
                if (label.Text.Trim() != activity || start.Text.Trim() != from.ToString(format, CultureInfo.InvariantCulture)
                    || end.Text.Trim() != until.ToString(format, CultureInfo.InvariantCulture))
                {
                    MessageBox.Show(window, "Apply your changes before saving.", "Pending edits");
                    return;
                }
                var save = new SaveFileDialog { Filter = "JSON report|*.json", FileName = $"EQMCom-{from:yyyyMMdd-HHmmss}.json" };
                if (save.ShowDialog(window) != true) return;
                try
                {
                    File.WriteAllText(save.FileName, JsonSerializer.Serialize(new
                    {
                        schema = "eqmcom.local.v2",
                        source = "selected-gamelogs",
                        activity,
                        fromUtc = from,
                        untilUtcExclusive = until,
                        capturedUtc = DateTimeOffset.UtcNow,
                        dpsBasis = "First through last recognized damage second inclusive per pilot. Includes idle time between hits.",
                        pilots = pair
                    }, new JsonSerializerOptions { WriteIndented = true }));
                }
                catch (Exception ex) { MessageBox.Show(window, ex.Message, "Cannot save report"); }
            });
            DockPanel.SetDock(export, Dock.Right);
            top.Children.Add(export);
            var match = ActionButton("Check windows + EVE-X", (_, _) =>
            {
                check = ClientCheck.Snapshot();
                Render();
            });
            match.Margin = new Thickness(0, 0, 8, 0);
            DockPanel.SetDock(match, Dock.Right);
            top.Children.Add(match);
            top.Children.Add(Text("Session review", 23, Brushes.White, true));
            panel.Children.Add(top);
            panel.Children.Add(Text($"Local snapshot  /  {pair.Length} {(pair.Length == 1 ? "pilot" : "pilots")}  /  No upload", 13, MutedText));
            panel.Children.Add(filters);
            panel.Children.Add(Text($"{(activity.Length == 0 ? "Unlabelled" : activity)}   /   {from:yyyy-MM-dd HH:mm:ss} – {until:yyyy-MM-dd HH:mm:ss} UTC", 13, ColorsByState[0]));
            foreach (var (i, report) in pair.Index())
            {
                var body = new StackPanel();
                var row = new DockPanel();
                var load = ActionButton("Load Journey JSON", (_, _) =>
                {
                    var open = new OpenFileDialog { Filter = "EQM Journey history response|*.json" };
                    if (open.ShowDialog(window) != true) return;
                    try
                    {
                        if (new FileInfo(open.FileName).Length > 32 * 1024 * 1024)
                            throw new InvalidDataException("Choose a smaller history response.");
                        var history = Journey.Read(File.ReadAllText(open.FileName), report.Listener, report.Start, report.Last);
                        source[i] = source[i] with { History = history };
                        Render();
                    }
                    catch (Exception ex) { MessageBox.Show(window, ex.Message, "Cannot load Journey history"); }
                });
                DockPanel.SetDock(load, Dock.Right);
                row.Children.Add(load);
                row.Children.Add(Text(Names.Label(report.Listener), 19, Brushes.White, true));
                body.Children.Add(row);
                if (check != null) body.Children.Add(Text(check.Describe(report.Listener), 14, ColorsByState[1]));
                body.Children.Add(Text($"Source log   {report.Start:yyyy-MM-dd HH:mm:ss} – {report.Last:yyyy-MM-dd HH:mm:ss} UTC", 13, MutedText));
                string dps = report.Dps?.ToString("N1") ?? "—";
                var stats = Text(report.Damage.Length == 0 ? "No recognized damage records  /  DPS unknown" :
                    $"{dps} DPS     /     {report.Dealt:N0} dealt     /     {report.Taken:N0} taken     /     {report.CombatSeconds}s span",
                    17, ColorsByState[0], true);
                stats.Margin = new Thickness(0, 10, 0, 8);
                body.Children.Add(stats);
                body.Children.Add(Text($"Hits out  {report.OutgoingHits}    /    Hits in  {report.IncomingHits}    /    Other combat lines  {report.Unclassified}", 13, MutedText));
                body.Children.Add(Text($"Biggest hit dealt  {report.LargestOutgoing?.ToString("N0") ?? "—"}    /    Biggest hit taken  {report.LargestIncoming?.ToString("N0") ?? "—"}", 13, MutedText));
                var context = report.History;
                if (context == null) body.Children.Add(Text("Ship and system history unavailable", 14, MutedText));
                else
                {
                    body.Children.Add(Text($"Observed visits  {context.Visits.Length}  /  Unique systems  {context.Visits.Select(v => v.SystemId).Distinct().Count()}"
                        + (context.Partial ? "  /  Partial history" : ""), 14, MutedText));
                    foreach (var visit in context.Visits)
                    {
                        var names = context.Hulls.Where(h => h.VisitId == visit.Id).Select(h => h.Ship);
                        body.Children.Add(Text($"{visit.First:HH:mm:ss}   {visit.System}   /   " +
                            string.Join(" → ", names.DefaultIfEmpty("Unknown ship")), 14, Brushes.White));
                    }
                }
                panel.Children.Add(new Border
                {
                    Background = ColorOf("#142233"),
                    Margin = new Thickness(0, 14, 0, 0),
                    CornerRadius = new CornerRadius(8),
                    Padding = new Thickness(18, 12, 18, 12),
                    Child = body
                });
            }
            var note = Text("DPS uses outgoing damage from the first through last recognized damage second, including pauses. At least two distinct seconds are needed. Saved reports include pilot names and any supplied Journey IDs.", 13, MutedText);
            note.TextWrapping = TextWrapping.Wrap;
            note.Margin = new Thickness(0, 16, 0, 0);
            panel.Children.Add(note);
        }
        Render();
        return window;
    }
}
