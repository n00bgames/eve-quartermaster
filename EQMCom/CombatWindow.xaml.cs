using Microsoft.Win32;
using System;
using System.ComponentModel;
using System.IO;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;

namespace EQMCom;

public partial class CombatWindow : Window
{
    private static readonly string Folder = Path.Combine(AppContext.BaseDirectory, "Recordings");
    private readonly Board board;
    internal int DashboardSlot {get; init;}=1;
    private readonly DispatcherTimer clock = new() { Interval = TimeSpan.FromSeconds(1) };
    private string? path;
    private Report? source, shown;
    private CombatRecorder? active;
    private LiveCombat? live;
    private bool busy;
    internal bool SessionInProgress => busy || active!=null;
    internal void RestoreWindow()
    {
        if(board.DockTool(this,$"Recorder {DashboardSlot}"))return;
        if(!IsVisible) Show();
        WindowState=WindowState.Normal;
        Activate();
    }

    internal CombatWindow(Board owner)
    {
        InitializeComponent();
        Icon = owner.Icon;
        board = owner;
        Resources[typeof(Button)] = board.FindResource(typeof(Button));
        Location.Text = $"Automatic JSON saves include your pilot name and combat numbers. Folder   {Folder}";
        clock.Tick += async (_, _) => await Poll(false);
        Closing += BeforeClose;
        Closed += (_, _) => { clock.Stop(); live?.Dispose(); };
    }

    private void BeforeClose(object? sender, CancelEventArgs e)
    {
        if (active == null && !busy) return;
        e.Cancel = true;
        if(board.Docking)board.ShowHome();else Hide();
    }

    private void UpdateControls()
    {
        bool idle = !busy && active == null;
        Choose.IsEnabled = Load.IsEnabled = idle;
        Earlier.IsEnabled = Start.IsEnabled = idle && source != null;
        Code.IsEnabled = idle;
        SavedPanel.IsEnabled = idle;
        TravelControls(idle, active != null && !busy);
        Finish.IsEnabled = active != null;
        Review.IsEnabled = idle && shown != null;
        if(DashboardSlot==1) board.CombatButton.Content=active!=null ? "● Recording" : "Record combat";
        else board.HaulerButton.Content=active!=null ? "● Recorder 2" : "Recorder 2";
    }

    private void ChooseLog(object sender, RoutedEventArgs e)
    {
        var dialog = new OpenFileDialog
        {
            Title = "Choose one current pilot Gamelog",
            Filter = "EVE Gamelogs|*.txt",
            InitialDirectory = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), @"EVE\logs\Gamelogs")
        };
        if (dialog.ShowDialog(board.Docking ? board : this) != true) return;
        try
        {
            source = CombatRecorder.Identify(dialog.FileName);
            Code.Clear();
            StorageNotice.Visibility = Visibility.Collapsed;
            ShowLink(links.Read(source.Listener));
            path = dialog.FileName;
            Earlier.IsChecked = false;
            ShowStats(source);
            ShowTravel(null);
            TravelLabel(false);
            shown = null;
            Status.Text = "Ready";
            Details.Text = "Check the pilot and UTC login time. Start before combat or include earlier rows.";
            Location.Text = $"Private local saves   {Folder}";
            UpdateControls();
        }
        catch (Exception ex) { MessageBox.Show(board.Docking ? board : this, ex.Message, "Cannot read this Gamelog"); }
    }

    private async void StartRecording(object sender, RoutedEventArgs e)
    {
        if (path == null || source == null || busy || active != null) return;
        busy = true;
        bool include = Earlier.IsChecked == true;
        UpdateControls();
        Status.Text = "Opening log…";
        try
        {
            var code = Code.Password.Trim();
            Code.Clear();
            live?.Dispose();
            live = null;
            LinkStatus.Text = "No separate Journey link";
            if (code.Length > 0 || (Reuse.IsChecked == true && savedPair != null))
            {
                live = new LiveCombat();
                Status.Text = "Pairing…";
                if (!await ConnectRecorder(live, code, source.Listener))
                {
                    LinkStatus.Text = live.Status;
                    Status.Text = "Not recording";
                    return;
                }
                LinkStatus.Text = live.Status;
            }
            if(board.AlreadyRecording(DashboardSlot,source.Listener))
                throw new InvalidOperationException("This pilot is already active in the other recorder.");
            bool hauling = Mode.SelectedIndex == 1;
            active = await Task.Run(() => new CombatRecorder(path, source, include, Folder, hauling));
            board.ReportRecording(DashboardSlot,active.LastSaved!);
            ShowStats(active.LastSaved!.Pilot);
            ShowTravel(active.LastSaved.Hauling);
            TravelLabel(live?.SaveHauling == true);
            live?.Offer(active.LastSaved.Pilot);
            Status.Text = "●  Recording";
            Details.Text = "Recording one file. Waiting for complete combat rows.";
            Location.Text = $"Autosave   {active.Output}";
            clock.Start();
        }
        catch (Exception ex) { live?.Dispose(); live = null; LinkStatus.Text = "No separate Journey link"; Status.Text = "Could not start"; Details.Text = ex.Message; }
        finally { busy = false; UpdateControls(); }
    }

    private async void StopRecording(object sender, RoutedEventArgs e)
    {
        Finish.IsEnabled = false;
        clock.Stop();
        while (busy) await Task.Delay(40);
        await Poll(true);
    }

    private async Task Poll(bool stop, HaulEvent? marker = null)
    {
        if (active == null || busy) return;
        busy = true;
        var recorder = active;
        try
        {
            var result = await Task.Run(() => recorder.Poll(stop, marker));
            board.ReportRecording(DashboardSlot,result);
            if (result.Hauling != displayedTravel) ShowTravel(result.Hauling);
            if (shown != result.Pilot) ShowStats(result.Pilot);
            if (live != null)
            {
                if (stop)
                {
                    Status.Text = "Saved · finishing EQM";
                    await live.Finish(result);
                }
                else live.Offer(result.Pilot);
                LinkStatus.Text = live.Status;
            }
            Status.Text = stop ? "Saved" : $"●  Recording   {DateTimeOffset.UtcNow:HH:mm:ss} UTC";
            Details.Text = $"Last save {result.SavedUtc:HH:mm:ss} UTC. " +
                (recorder.Partial ? (stop ? "Incomplete final line excluded." : "Waiting for the rest of a line.") :
                 result.Pilot.Damage.Length == 0 ? "No recognized damage yet." : "Complete combat rows saved.");
            if (stop) active = null;
        }
        catch (Exception ex)
        {
            clock.Stop();
            active = null;
            live?.Dispose();
            live = null;
            LinkStatus.Text = "Updates stopped";
            Status.Text = "Recording interrupted";
            Details.Text = ex.Message;
            try { await Task.Run(recorder.SaveInterrupted); }
            catch (Exception saveError) { Details.Text += $" Last save failed. {saveError.Message}"; }
            if(recorder.LastSaved is {} checkpoint)board.ReportRecording(DashboardSlot,checkpoint with {State="Interrupted"});
            ShowStats(recorder.Snapshot());
            ShowTravel(recorder.LastSaved?.Hauling);
        }
        finally { busy = false; UpdateControls(); }
    }

    internal void ShowStats(Report report)
    {
        shown = report;
        PilotName.Text = board.Names.Label(report.Listener);
        Session.Text = $"Log started   {report.Start:yyyy-MM-dd HH:mm:ss} UTC";
        Dealt.Text = report.Dealt.ToString("N0");
        Taken.Text = report.Taken.ToString("N0");
        Dps.Text = report.Dps?.ToString("N1") ?? "—";
        Span.Text = report.CombatSeconds == null ? "—" : $"{report.CombatSeconds:N0}s";
        Hits.Text = $"Hits dealt   {report.OutgoingHits:N0}      /      Hits taken   {report.IncomingHits:N0}      /      Other combat lines   {report.Unclassified:N0}";
        Largest.Text = $"Largest outgoing   {report.LargestOutgoing?.ToString("N0") ?? "—"}      /      Largest incoming   {report.LargestIncoming?.ToString("N0") ?? "—"}";
    }

    private void LoadSaved(object sender, RoutedEventArgs e)
    {
        var dialog = new OpenFileDialog
        {
            Title = "Open a solo combat recording",
            Filter = "Combat recording|*.json",
            InitialDirectory = Directory.Exists(Folder) ? Folder : AppContext.BaseDirectory
        };
        if (dialog.ShowDialog(board.Docking ? board : this) != true) return;
        try
        {
            var result = CombatRecorder.ReadRecording(dialog.FileName);
            Code.Clear();
            StorageNotice.Visibility = Visibility.Collapsed;
            ShowLink(null);
            LinkStatus.Text = "Offline review";
            path = null;
            source = null;
            Earlier.IsChecked = result.IncludesEarlierRows;
            Mode.SelectedIndex = result.Hauling == null ? 0 : 1;
            ShowTravel(result.Hauling);
            TravelLabel(false);
            ShowStats(result.Pilot);
            Status.Text = "Saved snapshot";
            Details.Text = $"Saved {result.SavedUtc:yyyy-MM-dd HH:mm:ss} UTC. " +
                (result.State == "Stopped" ? "Recording finished." : "Partial session. This is the last saved checkpoint.");
            Location.Text = dialog.FileName;
            UpdateControls();
        }
        catch (Exception ex) { MessageBox.Show(board.Docking ? board : this, ex.Message, "Cannot open recording"); }
    }

    private void ShowReview(object sender, RoutedEventArgs e)
    {
        if (shown == null) return;
        var review = board.CreateReview([shown], test: true);
        review.Owner = board.Docking ? board : this;
        review.ShowDialog();
    }
}
