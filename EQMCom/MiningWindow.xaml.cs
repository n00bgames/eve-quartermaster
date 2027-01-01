using Microsoft.Win32;
using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Threading;

namespace EQMCom;

partial class MiningWindow : Window
{
    private const string Schema = "eqmcom.mining.v1";
    private static readonly string[] Categories = ["Unspecified", "Asteroid", "Moon", "Ice", "Event"];
    private static readonly JsonSerializerOptions Json = new() { WriteIndented = true };
    private Miner[] miners = [];
    private MiningChange[] changes = [];
    private MiningOp? original;
    private string baseline = "";
    private bool updating;
    private static string Stamp(DateTimeOffset t) => t.ToString(MiningSummary.Format, CultureInfo.InvariantCulture);
    private static MiningOp Blank(Miner[] roster)
    {
        var now = DateTimeOffset.UtcNow;
        return new MiningOp("Mining op", Categories[0], Stamp(now.AddSeconds(1)), "", roster,
            [new MiningChange { Utc = Stamp(now), Running = Enumerable.Repeat("?", roster.Length).ToArray() }]);
    }

    internal MiningWindow(Board board, MiningOp? demo = null)
    {
        InitializeComponent();
        Icon = board.Icon;
        Resources[typeof(Button)] = board.FindResource(typeof(Button));
        Category.ItemsSource = Categories;
        LoadOp(demo ?? Blank([NewMiner(1), NewMiner(2)]), null);
        End.TextChanged += (_, _) => { if (!updating) Recalculate(); };
        Closing += (_, e) => { if (!CanReplace()) e.Cancel = true; };
    }

    private static Miner NewMiner(int number) => new() { Pilot = $"Pilot {number}" };
    private void Commit()
    {
        foreach (var grid in new[] { Roster, Changes })
        {
            grid.CommitEdit(DataGridEditingUnit.Cell, true);
            grid.CommitEdit(DataGridEditingUnit.Row, true);
        }
    }

    private MiningOp Current() => new(OpName.Text, (string)Category.SelectedItem, End.Text.Trim(), Notes.Text, miners, changes);
    private static MiningOp Clone(MiningOp op) => JsonSerializer.Deserialize<MiningOp>(JsonSerializer.Serialize(op))!;
    private bool CanReplace()
    {
        Commit();
        return baseline == JsonSerializer.Serialize(Current()) ||
            MessageBox.Show(this, "Discard unsaved mining report edits?", "Mining report",
                MessageBoxButton.YesNo, MessageBoxImage.Question, MessageBoxResult.No) == MessageBoxResult.Yes;
    }

    private void LoadOp(MiningOp op, MiningOp? first)
    {
        if (!Categories.Contains(op.Category)) throw new InvalidDataException("Unrecognized Industry activity.");
        MiningSummary.Calculate(op);
        updating = true;
        try
        {
            original = first;
            miners = op.Roster;
            changes = op.Changes;
            OpName.Text = op.Name;
            Category.SelectedItem = op.Category;
            End.Text = op.EndUtc;
            Notes.Text = op.Notes;
            Bind();
            baseline = JsonSerializer.Serialize(Current());
        }
        finally { updating = false; }
        Recalculate();
    }

    private void Bind()
    {
        Roster.ItemsSource = miners;
        Changes.ItemsSource = null;
        Changes.Columns.Clear();
        Changes.Columns.Add(new DataGridTextColumn { Header = "Start · UTC", Binding = new Binding("Utc"), Width = 182 });
        for (int i = 0; i < miners.Length; i++)
        {
            Changes.Columns.Add(new DataGridTextColumn
            {
                Header = miners[i].Pilot,
                Width = new DataGridLength(1, DataGridLengthUnitType.Star),
                MinWidth = 150,
                Binding = new Binding($"Running[{i}]") { Mode = BindingMode.TwoWay },
                IsReadOnly = miners[i].Support
            });
        }
        Changes.Columns.Add(new DataGridTextColumn { Header = "Interval note", Binding = new Binding("Note"), Width = 168 });
        Changes.ItemsSource = changes;
        Recalculate();
    }

    private void AfterEdit(object sender, DataGridCellEditEndingEventArgs e)
    {
        if (updating) return;
        Dispatcher.BeginInvoke(DispatcherPriority.Background, new Action(() =>
        {
            if (sender == Roster && Changes.Columns.Count == miners.Length + 2)
                for (int i = 0; i < miners.Length; i++)
                {
                    Changes.Columns[i + 1].Header = miners[i].Pilot;
                    Changes.Columns[i + 1].IsReadOnly = miners[i].Support;
                }
            Recalculate();
        }));
    }

    private static string Minutes(long seconds) => (seconds / 60d).ToString("0.##", CultureInfo.CurrentCulture);
    private static string Percent(double? value) => value == null ? "—" : $"{value:0.##}%";
    private static object Result(string scope, Downtime row) => new
    {
        Scope = scope,
        row.Name,
        Tracked = Minutes(row.TrackedSeconds),
        Idle = Minutes(row.IdleSeconds),
        Percent = Percent(row.IdlePercent),
        Unknown = Minutes(row.UnknownSeconds),
        LaserIdle = row.LaserSeconds == 0 ? "—" : Minutes(row.IdleLaserSeconds),
        LaserPercent = Percent(row.LaserPercent)
    };

    private MiningSummary? Recalculate()
    {
        try
        {
            var total = MiningSummary.Calculate(Current());
            string active = total.ActiveSeconds == 0 ? "No mining time" : $"Active  {Minutes(total.ActiveSeconds)} min";
            Summary.Text = $"{active}     /     Shared pause  {Minutes(total.SharedPauseSeconds)} min     /     Unknown  {Minutes(total.UnknownSeconds)} min     /     Fleet idle  {Percent(total.Fleet.IdlePercent)}";
            Results.ItemsSource = new[] { Result("Fleet", total.Fleet) }
                .Concat(total.Players.Values.Select(p => Result("Player", p)))
                .Concat(total.Pilots.Values.Select(p => Result("Pilot", p))).ToArray();
            Feedback.Text = miners.Any(m => !m.Support && string.IsNullOrWhiteSpace(m.Lasers))
                ? "Laser percentages include only known fitted counts. Enter the fitted lasers for each miner to include the full fleet."
                : "Shared pauses and unknown intervals are excluded from downtime percentages.";
            return total;
        }
        catch (InvalidDataException ex)
        {
            Summary.Text = "Check the report before saving";
            Feedback.Text = ex.Message;
            Results.ItemsSource = null;
            return null;
        }
    }

    private void RefreshTotals(object sender, RoutedEventArgs e) { Commit(); Recalculate(); }
    private void EndNow(object sender, RoutedEventArgs e) { Commit(); End.Text = Stamp(DateTimeOffset.UtcNow); Recalculate(); }
    private void AddPilot(object sender, RoutedEventArgs e)
    {
        Commit();
        if (miners.Length >= 20) { Feedback.Text = "This report supports up to 20 pilots."; return; }
        miners = [.. miners, NewMiner(miners.Length + 1)];
        foreach (var row in changes) row.Running = [.. row.Running, "?"];
        Bind();
        Roster.ScrollIntoView(miners[^1]);
    }
    private void RemovePilot(object sender, RoutedEventArgs e)
    {
        Commit();
        int index = Roster.SelectedIndex;
        if (index < 0 || miners.Length == 1) { Feedback.Text = "Select a pilot to remove. Keep at least one pilot."; return; }
        if (MessageBox.Show(this, "Remove this pilot and all their activity entries?", "Remove pilot",
            MessageBoxButton.YesNo, MessageBoxImage.Question, MessageBoxResult.No) != MessageBoxResult.Yes) return;
        miners = miners.Where((_, i) => i != index).ToArray();
        foreach (var row in changes) row.Running = row.Running.Where((_, i) => i != index).ToArray();
        Bind();
    }

    private void AddChange(object sender, RoutedEventArgs e)
    {
        Commit();
        var now = DateTimeOffset.UtcNow;
        changes = [.. changes, new MiningChange { Utc = Stamp(now), Running = changes[^1].Running.ToArray() }];
        if (string.CompareOrdinal(End.Text, Stamp(now)) <= 0) End.Text = Stamp(now.AddSeconds(1));
        Bind();
        Changes.ScrollIntoView(changes[^1]);
    }
    private void RemoveChange(object sender, RoutedEventArgs e)
    {
        Commit();
        int index = Changes.SelectedIndex;
        if (index < 0 || changes.Length == 1) { Feedback.Text = "Select a row. Keep at least one start time."; return; }
        changes = changes.Where((_, i) => i != index).ToArray();
        Bind();
    }

    private void ImportPilots(object sender, RoutedEventArgs e)
    {
        var folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), @"EVE\logs\Gamelogs");
        var dialog = new OpenFileDialog
        {
            Multiselect = true,
            Title = "Select named mining pilot game logs",
            Filter = "EVE Gamelogs|*.txt",
            InitialDirectory = Directory.Exists(folder) ? folder : ""
        };
        if (dialog.ShowDialog(this) != true || !CanReplace()) return;
        try
        {
            if (dialog.FileNames.Length > 20) throw new InvalidDataException("Select no more than 20 named logs.");
            var roster = dialog.FileNames.Select(path =>
            {
                using var file = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                using var reader = new StreamReader(file);
                var header = string.Join("\n", Enumerable.Range(0, 5).Select(_ => reader.ReadLine()));
                return new Miner { Pilot = Report.Parse(header).Listener };
            }).ToArray();
            LoadOp(Blank(roster), null);
        }
        catch (Exception ex) { MessageBox.Show(this, ex.Message, "Cannot load roster"); }
    }

    private void SaveReport(object sender, RoutedEventArgs e)
    {
        Commit();
        var total = Recalculate();
        if (total == null) return;
        var dialog = new SaveFileDialog { Filter = "Mining report|*.json", FileName = $"Mining-{changes[0].Utc[..10]}.json" };
        if (dialog.ShowDialog(this) != true) return;
        try
        {
            var op = Current();
            var first = original ?? Clone(op);
            string payload = JsonSerializer.Serialize(new MiningFile(Schema, first, op, total), Json);
            var temp = dialog.FileName + "." + Guid.NewGuid().ToString("N") + ".tmp";
            File.WriteAllText(temp, payload);
            File.Move(temp, dialog.FileName, true);
            (Owner as Board)?.ReportManualMining(total);
            original = first;
            baseline = JsonSerializer.Serialize(op);
            Feedback.Text = "Report saved locally. Reopen the JSON file to review or edit.";
        }
        catch (Exception ex) { MessageBox.Show(this, ex.Message, "Cannot save report"); }
    }

    internal static MiningFile Read(string text)
    {
        var file = JsonSerializer.Deserialize<MiningFile>(text);
        if (file?.Schema != Schema || file.Current == null || file.Original == null)
            throw new InvalidDataException("Choose an EQMCom mining report.");
        MiningSummary.Calculate(file.Original);
        return file with { Totals = MiningSummary.Calculate(file.Current) };
    }
    private void OpenReport(object sender, RoutedEventArgs e)
    {
        var dialog = new OpenFileDialog { Filter = "Mining report|*.json" };
        if (dialog.ShowDialog(this) != true || !CanReplace()) return;
        try
        {
            if (new FileInfo(dialog.FileName).Length > 32 * 1024 * 1024) throw new InvalidDataException("Report too large.");
            var file = Read(File.ReadAllText(dialog.FileName));
            LoadOp(file.Current, file.Original);
        }
        catch (Exception ex) { MessageBox.Show(this, ex.Message, "Cannot open report"); }
    }
}
