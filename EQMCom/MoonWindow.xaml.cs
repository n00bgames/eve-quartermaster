using Microsoft.Win32;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;

namespace EQMCom;

partial class MoonWindow : Window
{
    private static readonly string Folder = Path.Combine(AppContext.BaseDirectory, "Recordings", "Moon");
    private static readonly string Logs = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), @"EVE\logs\Gamelogs");
    private static readonly Brush Teal = new SolidColorBrush(Color.FromRgb(99,225,213));
    private static readonly Brush Muted = new SolidColorBrush(Color.FromRgb(159,181,203));
    private readonly DispatcherTimer timer = new() { Interval = TimeSpan.FromSeconds(2) };
    private sealed record Row(CheckBox Drone, ComboBox Pilot, TextBlock Name, TextBox Cycle, TextBlock Period, TextBlock Recent, TextBlock Units, TextBlock Rate, TextBlock Last,
        TextBlock Up, TextBlock Down, TextBlock Percent);
    private readonly List<Row> rows = [];
    private readonly Dictionary<string,bool> roleEdits = new(StringComparer.OrdinalIgnoreCase);
    private MoonLog[] logs = [];
    private MoonSetup? setup;
    private MoonSnapshot? report;
    private MoonWarnings? laserWarnings;
    private DateTimeOffset since;
    private string output = "";
    private bool busy, dirty, swapping;
    internal bool Running { get; private set; }
    private readonly Board board;
    private bool failed;
    internal void RefreshBoard()
    {
        if ((IsLoaded || board.Docking) && rows.Count==6)
            board.ShowMoonRoster(rows.Select(r=>(r.Pilot.SelectedItem as MoonSource)?.Pilot).ToArray(),
                rows.Select(r=>r.Drone.IsChecked == true).ToArray(), report, Running, failed);
    }

    internal MoonWindow(Board board, bool test = false)
    {
        this.board=board;
        InitializeComponent();
        Title = board.Title.Split('•')[0].TrimEnd() + "  •  Moon mining";
        Height = Math.Min(Height, SystemParameters.WorkArea.Height);
        Icon = board.Icon;
        Resources[typeof(Button)] = board.FindResource(typeof(Button));
        AddRow(-1);
        for (int i = 0; i < 6; i++) AddRow(i);
        Resume.Checked += (_,_) => { Earlier.IsChecked = false; Controls(); };
        Resume.Unchecked += (_,_) => Controls();
        timer.Tick += async (_, _) => { if (!busy && Running) await Update(false); };
        Closing += (_, e) =>
        {
            if (!Running) return;
            e.Cancel = true;
            MinimizeTracker(this,new());
        };
        Closed += (_, _) => timer.Stop();
        if (!test) Loaded += (_,e)=>{RefreshBoard(); Scan(this,e);};
    }

    private void MinimizeTracker(object sender, RoutedEventArgs e)
    {
        if(board.Docking){board.ShowHome();return;}
        WindowState = WindowState.Minimized;
        board.Activate();
    }
    internal void StartDocked(){RefreshBoard(); Scan(this,new());}

    private async Task ChangeRole(int index)
    {
        var row = rows[index];
        if (row.Pilot.SelectedItem is not MoonSource source) return;
        bool drone = row.Drone.IsChecked == true;
        roleEdits[source.Pilot] = drone;
        if (report != null) ResetDisplay();
        if (!Running)
        {
            Controls();
            RefreshBoard();
            return;
        }
        logs[index].Drones = drone;
        dirty = true;
        await Update(false);
    }

    private void AddRow(int index)
    {
        var grid = new Grid { Margin = new Thickness(8,0,8,0), Height = index < 0 ? 29 : 49 };
        foreach (var w in new[] { 58, 0, 66, 65, 80, 133, 79, 77, 77, 64 })
            grid.ColumnDefinitions.Add(new ColumnDefinition { Width = w == 0 ? new GridLength(1, GridUnitType.Star) : new GridLength(w) });
        Table.Children.Add(new Border { Child = grid, Background = index < 0 ? Brushes.Transparent :
            new SolidColorBrush(index%2 == 0 ? Color.FromRgb(17,28,43) : Color.FromRgb(20,34,51)) });
        T Cell<T>(int column, T element) where T : FrameworkElement
        {
            Grid.SetColumn(element, column);
            element.VerticalAlignment = VerticalAlignment.Center;
            grid.Children.Add(element);
            return element;
        }
        TextBlock Label(int col, string value = "—") => Cell(col, new TextBlock { Text = value,
            Foreground = index < 0 ? Muted : Brushes.White, FontSize = index < 0 ? 12 : 14,
            TextAlignment = col > 1 ? TextAlignment.Center : TextAlignment.Left, TextTrimming = TextTrimming.CharacterEllipsis });
        if (index < 0)
        {
            string[] labels = ["DRONE","PILOT   /   LOG START UTC","CYCLE","RECENT","UNITS","m³/s  ACT / SESSION","LAST UTC","UP","DOWN","UPTIME"];
            for (int i = 0; i < labels.Length; i++) Label(i, labels[i]);
            return;
        }
        var drone = Cell(0,new CheckBox { Margin=new Thickness(13,0,0,0), HorizontalAlignment=HorizontalAlignment.Left,
            ToolTip="Checked counts all yields as drones. Unchecked uses lasers. Changes apply to the whole session." });
        drone.Click += async (_,_) => await ChangeRole(index);
        var pilot = Cell(1,new ComboBox { FontSize=13, Padding=new Thickness(5,5,3,5), MaxDropDownHeight=330 });
        pilot.SelectionChanged += (_,e) =>
        {
            var source = pilot.SelectedItem as MoonSource;
            pilot.ToolTip = source?.Path;
            drone.IsChecked = source != null && (roleEdits.TryGetValue(source.Pilot,out var edited)
                ? edited : setup?.IsDrone(source.Pilot) == true);
            System.Windows.Automation.AutomationProperties.SetName(drone, $"Drone only for {source?.Pilot ?? $"pilot {index+1}"}");
            if (!Running && report != null) ResetDisplay();
            if (busy || swapping) return;
            var other = rows.FirstOrDefault(r => r.Pilot != pilot && r.Pilot.SelectedItem is MoonSource p &&
                string.Equals(p.Pilot,source?.Pilot,StringComparison.OrdinalIgnoreCase));
            if (other != null)
            {
                swapping = true;
                try { other.Pilot.SelectedItem = e.RemovedItems.Count > 0 ? e.RemovedItems[0] : null; }
                finally { swapping = false; }
            }
            CheckResume();
            Controls();
            RefreshBoard();
        };
        var cycle = Cell(2,new TextBox { Text="Auto", MaxLength=4, TextAlignment=TextAlignment.Center,
            Margin=new Thickness(7,0,3,0), Padding=new Thickness(0,4,0,4), Background=Brushes.AliceBlue,
            ToolTip="Auto starts at 20 seconds and learns from yields. Or enter 1–600 seconds before starting." });
        cycle.GotKeyboardFocus += (_,_) => cycle.SelectAll();
        var name = Label(1);
        var period = Label(2);
        name.Visibility = period.Visibility = Visibility.Hidden;
        rows.Add(new(drone,pilot,name,cycle,period,Label(3),Label(4),Label(5),Label(6),Label(7),Label(8),Label(9)));
    }

    private void ResetDisplay()
    {
        report = null;
        failed = false;
        Lasers.Text = Drones.Text = Total.Text = "0";
        Active.Text = "—";
        Ore.Text = "Waiting for mining yields";
        OreRates.Text = "";
        foreach (var row in rows)
            foreach (var label in new[] {row.Period,row.Recent,row.Units,row.Rate,row.Last,row.Up,row.Down,row.Percent})
            {
                label.Text = "—";
                label.Foreground = Brushes.White;
                label.ToolTip = null;
            }
    }

    private void CheckResume()
    {
        bool match = setup != null && setup.Matches(rows.Select(r=>r.Pilot.SelectedItem as MoonSource).ToArray());
        Resume.Visibility = match ? Visibility.Visible : Visibility.Collapsed;
        Resume.Content = $"Resume from {setup?.FromUtc:MM-dd HH:mm:ss} UTC in a new report";
        if (!match) Resume.IsChecked = false;
    }

    private void Controls()
    {
        Refresh.IsEnabled = Browse.IsEnabled = Resume.IsEnabled = !busy && !Running;
        Earlier.IsEnabled = !busy && !Running && Resume.IsChecked != true;
        Earlier.Visibility = Running ? Visibility.Collapsed : Visibility.Visible;
        if (Running) Resume.Visibility = Visibility.Collapsed;
        Start.IsEnabled = !busy;
        Start.Content = Running ? "Stop and save" : Resume.IsChecked == true ? "Resume tracking" : "Start tracking";
        foreach (var r in rows)
        {
            r.Drone.IsEnabled = !busy && r.Pilot.SelectedItem != null;
            r.Pilot.IsEnabled = r.Cycle.IsEnabled = !busy && !Running;
            r.Name.Visibility = r.Period.Visibility = Running ? Visibility.Visible : Visibility.Hidden;
            r.Pilot.Visibility = Running ? Visibility.Hidden : Visibility.Visible;
            r.Cycle.Visibility = Running || r.Drone.IsChecked == true ? Visibility.Hidden : Visibility.Visible;
        }
    }

    private void Notice(string text, bool warning = false)
    {
        Info.Text = text;
        Info.Foreground = warning ? Brushes.Orange : Muted;
    }

    private async void Scan(object sender, RoutedEventArgs e) => await Find(null);
    private async void Choose(object sender, RoutedEventArgs e)
    {
        var picker = new OpenFileDialog { Title="Choose up to six Gamelogs", Multiselect=true,
            Filter="EVE Gamelogs|*.txt", InitialDirectory=Directory.Exists(Logs) ? Logs : "" };
        if (picker.ShowDialog(board.Docking ? board : this) == true) await Find(picker.FileNames);
    }

    private async Task Find(string[]? files)
    {
        if (busy || Running) return;
        busy = true;
        Controls();
        try
        {
            var sources = await Task.Run(() =>
            {
                var list = new List<MoonSource>();
                var paths = files ?? new DirectoryInfo(Logs).EnumerateFiles("*.txt").OrderByDescending(f => f.LastWriteTimeUtc)
                    .Take(60).Select(f => f.FullName).ToArray();
                foreach (var path in paths)
                {
                    try { list.Add(MoonSource.Identify(path)); }
                    catch (Exception ex) when (files == null && ex is IOException or UnauthorizedAccessException or InvalidDataException or FormatException) { }
                }
                return list.OrderByDescending(l => l.Session).ToArray();
            });
            if (files != null && (sources.Length > 6 || sources.Select(s => s.Pilot).Distinct(StringComparer.OrdinalIgnoreCase).Count() != sources.Length))
                throw new InvalidDataException("Select up to six different pilots, one log per pilot.");
            var latest = sources.DistinctBy(s => s.Pilot,StringComparer.OrdinalIgnoreCase).Take(6).ToArray();
            setup = MoonSetup.Load();
            setup?.RestoreOrder(latest);
            for (int i = 0; i < rows.Count; i++)
            {
                rows[i].Pilot.ItemsSource = sources;
                rows[i].Pilot.SelectedItem = latest.ElementAtOrDefault(i);
            }
            CheckResume();
            Resume.IsChecked = Resume.Visibility == Visibility.Visible && setup?.Running == true;
            Status.Text = latest.Length == 6 ? "Not recording   •   Check pilot roles before starting." : "Not recording   •   Refresh after logging in to all six pilots.";
            Notice("Changing Drone recalculates that pilot’s role for the entire session. Check the UTC log dates before starting.");
        }
        catch(Exception ex) { Notice(ex.Message,true); }
        finally { busy = false; Controls(); RefreshBoard(); }
    }

    private MoonLog[] Roster()
    {
        var chosen = rows.Select(r => r.Pilot.SelectedItem as MoonSource ??
            throw new InvalidDataException("Choose all six logs before starting.")).ToArray();
        if (chosen.DistinctBy(p => p.Pilot,StringComparer.OrdinalIgnoreCase).Count() != 6)
            throw new InvalidDataException("A pilot is selected twice. Choose six different pilots.");
        return chosen.Select((source,i) =>
        {
            var input = rows[i].Cycle.Text.Trim();
            bool drone = rows[i].Drone.IsChecked == true;
            int value = 0;
            if (input != "" && !input.Equals("Auto",StringComparison.OrdinalIgnoreCase) &&
                (!int.TryParse(input,out value) || value < 1 || value > 600))
            {
                if (!drone) throw new InvalidDataException($"{source.Pilot} needs Auto or 1–600 seconds.");
                value = 0;
            }
            return new MoonLog(source, drone, value);
        }).ToArray();
    }

    private async void Toggle(object sender, RoutedEventArgs e)
    {
        if (busy) return;
        if (Running) { await Update(true); return; }
        try
        {
            logs = Roster();
            var now = DateTimeOffset.UtcNow;
            if (Resume.IsChecked == true)
            {
                if (setup == null || !setup.Matches(logs.Select(l=>l.Source).ToArray()))
                    throw new InvalidDataException("Log sessions changed. Refresh pilots before resuming.");
                since = setup.FromUtc;
            }
            else since = Earlier.IsChecked == true ? logs.Min(l=>l.Source.Session) : DateTimeOffset.FromUnixTimeSeconds(now.ToUnixTimeSeconds()+1);
            output = Path.Combine(Folder,$"Moon-{now:yyyyMMdd-HHmmss}-{Guid.NewGuid().ToString("N")[..6]}.json");
            Running = dirty = true;
            laserWarnings = new(now);
            ResetDisplay();
            await Update(false);
            timer.Start();
        }
        catch(Exception ex) { Notice(ex.Message,true); }
    }

    private void Finish()
    {
        Running = false;
        if(report!=null)board.ReportMining(report,false);
        laserWarnings = null;
        timer.Stop();
        Resume.IsChecked = Earlier.IsChecked = false;
        CheckResume();
    }

    private async Task Update(bool stop)
    {
        busy = true;
        bool remember = stop || report == null;
        Controls();
        try
        {
            var next = await Task.Run(() =>
            {
                bool changed = false;
                foreach (var log in logs) changed |= log.Read(since);
                return changed || report == null ? MoonSnapshot.Calculate(logs,since) : report;
            });
            dirty |= next != report;
            var now = DateTimeOffset.UtcNow;
            report = next = next.At(now);
            Display(next,now);
            board.ReportMining(next,true);
            if (!stop && laserWarnings?.Poll(next,logs,now,LaserVoice.IsChecked == true) is string pilot)
                board.WarnLaser(pilot);
            if (dirty || stop)
            {
                await Task.Run(() => next.Save(output,!stop));
                dirty = false;
            }
            string? setupError = null;
            if (remember)
            {
                setup = MoonSetup.Capture(since,logs,!stop);
                try { setup.Save(); }
                catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
                { setupError = "Could not save roster. " + ex.Message; }
            }
            if (stop) Finish();
            var warnings = next.Pilots.Where(p => p.Error != null || p.UnparsedRows > 0)
                .Select(p => $"{p.Pilot} • {p.Error ?? $"{p.UnparsedRows} unrecognized mining rows"}").ToArray();
            if (setupError != null) warnings = warnings.Append(setupError).ToArray();
            failed=warnings.Length>0;
            Status.Text = $"{(Running ? "Tracking" : "Saved")}   •   From {since:MM-dd HH:mm:ss} UTC   •   {DateTimeOffset.UtcNow:HH:mm:ss} UTC";
            Notice(warnings.Length > 0 ? string.Join("   /   ",warnings) :
                $"{(Running ? "Autosaving" : "Saved")}   •   {Path.GetFileName(output)}   •   Reconnects require a new session.",warnings.Length > 0);
        }
        catch(Exception ex)
        {
            failed=true;
            Notice($"Tracking or save failed. {ex.Message}",true);
            if (stop && MessageBox.Show(board.Docking ? board : this,"The final report could not be saved. Stop anyway and keep only the last successful save?",
                "Moon mining",MessageBoxButton.YesNo,MessageBoxImage.Warning,MessageBoxResult.No) == MessageBoxResult.Yes)
            {
                Finish();
                Status.Text = "Stopped without final save";
            }
        }
        finally { busy = false; Controls(); RefreshBoard(); }
    }

    private static string Duration(long seconds) => $"{seconds/3600:00}:{seconds/60%60:00}:{seconds%60:00}";
    internal void PreviewSession(MoonLog[] sample, MoonSnapshot snapshot, Action render)
    {
        logs = sample;
        for (int i = 0; i < logs.Length; i++)
        {
            rows[i].Pilot.ItemsSource = logs.Select(l => l.Source).ToArray();
            rows[i].Pilot.SelectedItem = logs[i].Source;
            rows[i].Drone.IsChecked = logs[i].Drones;
        }
        Running = true;
        Controls();
        Status.Text = "Tracking   •   Training session";
        Display(snapshot, snapshot.FromUtc.AddSeconds(141));
        render();
        Finish();
    }

    private void Display(MoonSnapshot next, DateTimeOffset now)
    {
        Total.Text = (next.LaserUnits + next.DroneUnits).ToString("N0");
        Lasers.Text = next.LaserUnits.ToString("N0");
        Drones.Text = next.DroneUnits.ToString("N0");
        Active.Text = next.Pilots.Any(p=>p.Lasers != null) ? Duration(next.ActiveSeconds) : "—";
        var ores = next.Pilots.SelectMany(p => p.Ores).GroupBy(k => k.Key).OrderByDescending(g => g.Sum(k => k.Value));
        Ore.Text = string.Join("      •      ",ores.Select(g =>
            $"{g.Key}   {g.Sum(k => k.Value):N0}   ·   {next.Rates.ByOre[g.Key].Pair} m³/s"));
        if (Ore.Text.Length == 0) Ore.Text = "Waiting for mining yields";
        static string Breakdown(MoonPilot p) => string.Join("\n",p.Ores.Select(k =>
            $"{k.Key}   ·   {k.Value:N0} units   ·   {p.Rates.ByOre[k.Key].Pair} m³/s"));
        OreRates.Text = string.Join("\n\n", next.Pilots.Where(p => p.Ores.Count > 0)
            .Select(p => $"{board.Names.Label(p.Pilot)}\n{Breakdown(p)}"));
        for (int i = 0; i < next.Pilots.Length; i++)
        {
            var p = next.Pilots[i];
            var r = rows[i];
            r.Name.Text = board.Names.Label(p.Pilot);
            r.Name.ToolTip = $"{p.Pilot}   •   Log started {p.LogStartUtc:u}";
            r.Units.Text = p.Units.ToString("N0");
            r.Rate.Text = p.Rates.Total.Pair;
            r.Rate.Foreground = Teal;
            r.Last.Text = p.Drops.LastOrDefault()?.At.ToString("HH:mm:ss",CultureInfo.InvariantCulture) ?? "—";
            r.Rate.ToolTip = r.Units.ToolTip = $"Active / session    {p.Rates.Total.Pair} m³/s\n" + Breakdown(p) +
                $"\nIncludes {p.BonusUnits:N0} critical units" +
                (p.Lasers is {} t ? $"\nBoth lasers off   {Duration(t.AllOffSeconds)}" : "");
            if (p.Error != null) { r.Recent.Text = "Log error"; r.Recent.Foreground = Brushes.Orange; }
            if (p.Lasers is not {} l) continue;
            r.Period.Text = $"{(l.Learned || logs[i].Cycle != 0 ? "" : "~")}{l.CycleSeconds}s";
            if (p.Error == null)
            {
                int n = p.Drops.Count(d => !d.Bonus && d.At <= now && d.At > now.AddSeconds(-l.CycleSeconds-2));
                r.Recent.Text = p.Drops.Length == 0 ? "Waiting" : $"{Math.Min(2,n)} / 2";
                r.Recent.Foreground = p.Drops.Length == 0 ? Muted : n >= 2 ? Teal : Brushes.Orange;
            }
            r.Up.Text = l.UptimePercent != null ? Duration(l.UpSeconds) : "—";
            r.Down.Text = l.UptimePercent != null ? Duration(l.DownSeconds) : "—";
            r.Percent.Text = l.UptimePercent is double percent ? $"{percent:F1}%" : "—";
        }
    }

    private void OpenReports(object sender, RoutedEventArgs e)
    {
        try
        {
            Directory.CreateDirectory(Folder);
            Process.Start(new ProcessStartInfo(Folder) { UseShellExecute = true });
        }
        catch(Exception ex) { Notice(ex.Message,true); }
    }
}
