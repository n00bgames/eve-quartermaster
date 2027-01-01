using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Forms = System.Windows.Forms;

namespace EQMCom;

partial class Board : Window
{
    [STAThread]
    public static int Main(string[] args)
    {
        if (args.FirstOrDefault() == "--resource-probe") return ResourceProbe.Capture(args.Skip(1).ToArray());
        var app = new Application();
        if (args.FirstOrDefault() == "--verify-moon") return Verification.VerifyMoon(args.Skip(1).ToArray());
        if (args.FirstOrDefault() == "--verify") return Verification.Run(args.Skip(1).ToArray());
        return app.Run(new Board());
    }

    private readonly DispatcherTimer timer = new() { Interval = TimeSpan.FromMilliseconds(100) };
    private readonly Stopwatch watch = new();
    private readonly Commander speaker = new();
    private readonly Forms.NotifyIcon? tray;
    private readonly System.Drawing.Icon? trayIcon;
    internal PilotNames Names { get; private set; } = new();
    private Replay replay = new(2);
    private double elapsed;
    private double speed = 1;
    private int rendered = -1, eventCount = -1;

    public Board(bool test = false)
    {
        InitializeComponent();
        // WPF defaults to the small title-bar frame when displaying an ICO as an image.
        Badge.Source = Icon is BitmapFrame { Decoder: { } decoder }
            ? decoder.Frames.MaxBy(frame => frame.PixelWidth) : Icon;
        if (!test)
        {
            Names = PilotNames.Load();
            Names.Apply(replay);
            trayIcon = CreateTrayIcon();
            tray = new Forms.NotifyIcon
            {
                Icon = trayIcon,
                Text = "EQM Commander • Offline replay",
                Visible = true
            };
            tray.DoubleClick += (_, _) => Restore();
            tray.ContextMenuStrip = new Forms.ContextMenuStrip();
            tray.ContextMenuStrip.Items.Add("Show Commander", null, (_, _) => Restore());
            tray.ContextMenuStrip.Items.Add("Moon mining", null, (_, _) => { Restore(); OpenMoon(this, new()); });
            tray.ContextMenuStrip.Items.Add("Toggle voice mute", null, (_, _) => ToggleMute(this, new()));
            tray.ContextMenuStrip.Items.Add("Exit", null, (_, _) => Close());
            StateChanged += (_, _) => { if (WindowState == WindowState.Minimized) Hide(); };
        }
        Closing += (_, e) =>
        {
            if(dashboard?.Connected==true && secondRecorder?.SessionInProgress!=true &&
                combat?.SessionInProgress!=true && moon?.Running!=true)
            {
                e.Cancel=true;
                if(!exitingDashboard)
                {
                    exitingDashboard=true;
                    Dispatcher.InvokeAsync(async ()=>{
                        if(dashboard!=null)await dashboard.FinishBeforeExit();
                        exitingDashboard=false;
                        Close();
                    });
                }
                return;
            }
            if(secondRecorder?.SessionInProgress==true)
            {
                e.Cancel=true;
                Dispatcher.InvokeAsync(()=>{Restore();secondRecorder?.RestoreWindow();});
                return;
            }
            if(combat?.SessionInProgress==true)
            {
                e.Cancel=true;
                Dispatcher.InvokeAsync(()=>{Restore();combat?.RestoreWindow();});
                return;
            }
            if (moon?.Running != true) return;
            e.Cancel = true;
            Dispatcher.InvokeAsync(() => { Restore(); OpenMoon(this, new()); });
        };
        Closed += (_, _) =>
        {
            timer.Stop();
            tray?.Dispose();
            trayIcon?.Dispose();
            speaker.Stop();
            speaker.Dispose();
        };
        Volume.ValueChanged += (_, _) => ConfigureVoice();
        Rate.ValueChanged += (_, _) => ConfigureVoice();
        LoadOutputs();
        ConfigureVoice();
        if(!test)SetupDrawer();
        Closed+=(_,_)=>ReleaseProbe();
        timer.Tick += (_, _) => Tick();
        Loaded += (_, _) => Draw();
        Track.SizeChanged += (_, _) => UpdateProgress();
        Draw();
    }

    internal static System.Drawing.Icon CreateTrayIcon()
    {
        using var stream = Application.GetResourceStream(new Uri("pack://application:,,,/EQMCom.ico")).Stream;
        using var icon = new System.Drawing.Icon(stream, Forms.SystemInformation.SmallIconSize);
        return (System.Drawing.Icon)icon.Clone();
    }

    private void EditPilotNames(object sender, RoutedEventArgs e)
    {
        Pause();
        Draw();
        var editor = new PilotNamesWindow(this, speaker) { Owner = this };
        if (editor.ShowDialog() == true)
        {
            Names = editor.Saved!;
            Names.Apply(replay);
            rendered = eventCount = -1;
            Draw();
            moon?.RefreshBoard();
        }
    }

    private void Restore()
    {
        Show();
        WindowState = WindowState.Normal;
        Activate();
    }

    private void ShowMiningHeader(bool mining)
    {
        Title = mining ? "EQM Commander  •  Moon mining" : "EQM Commander  •  Offline replay";
        BoardMode.Text = mining ? "Moon mining  /  Selected game logs" : "Simulated pilots  /  No client connected";
    }

    private void OpenMining(object sender, RoutedEventArgs e)
    {
        Pause();
        Draw();
        var editor = new MiningWindow(this) { Owner = this };
        editor.ShowDialog();
    }

    private void OpenCombat(object sender, RoutedEventArgs e)
    {
        Pause();
        Draw();
        if(combat==null)
        {
            combat=new CombatWindow(this){Owner=this};
            combat.Closed+=(_,_)=>{combat=null;CombatButton.Content="Record combat";};
        }
        combat.RestoreWindow();
    }
    private CombatWindow? combat;

    private static readonly string AudioFile = Path.Combine(AppContext.BaseDirectory, "voice-output.txt");
    private bool changingDevices;
    private string? requestedDevice;
    private void RefreshOutputs(object sender, RoutedEventArgs e) => LoadOutputs();
    private void LoadOutputs()
    {
        changingDevices = true;
        try
        {
            if (requestedDevice == null && File.Exists(AudioFile))
                requestedDevice = File.ReadAllText(AudioFile).Trim();
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        requestedDevice ??= "";
        var list = speaker.Outputs();
        var selected = list.Find(d => d.Id == requestedDevice);
        if (selected == null) list.Add(new Commander.Output(requestedDevice, "Saved output unavailable • select a device", null));
        AudioDevices.ItemsSource = list;
        AudioDevices.SelectedItem = selected ?? list[^1];
        speaker.SetOutput(selected);
        changingDevices = false;
        DrawAudio();
    }
    private void OutputChanged(object sender, SelectionChangedEventArgs e)
    {
        if (changingDevices || AudioDevices.SelectedItem is not Commander.Output output) return;
        if (output.Token == null && output.Id != "") { speaker.SetOutput(null); DrawAudio(); return; }
        if (speaker.SetOutput(output))
        {
            requestedDevice = output.Id;
            try { File.WriteAllText(AudioFile, output.Id); }
            catch (Exception ex) { MessageBox.Show(this, ex.Message, "Output selected for this session only"); }
        }
        DrawAudio();
    }

    private void Tick()
    {
        double time = elapsed + watch.Elapsed.TotalSeconds * speed;
        int previous = replay.Timeline.Count;
        replay.Advance((int)time);
        foreach (var item in replay.Timeline.Skip(previous)) speaker.Enqueue(item);
        speaker.Pump(replay.Second);
        if (replay.Second >= Replay.Duration) Pause();
        Draw();
    }

    private void Pause()
    {
        elapsed += watch.Elapsed.TotalSeconds * speed;
        watch.Reset();
        timer.Stop();
        speaker.Stop();
    }

    private void TogglePlay(object sender, RoutedEventArgs e)
    {
        if (watch.IsRunning) Pause();
        else
        {
            if (replay.Second == Replay.Duration) Restart(replay.Pilots.Length);
            watch.Start();
            timer.Start();
        }
        Draw();
    }

    private void Restart(int count)
    {
        Pause();
        var old = replay;
        replay = new Replay(count);
        Names.Apply(replay);
        foreach (var pilot in replay.Pilots.Take(old.Pilots.Length)) pilot.Muted = old.Pilots[pilot.Slot].Muted;
        elapsed = 0;
        rendered = -1;
        Draw();
    }

    private void Reset(object sender, RoutedEventArgs e) => Restart(replay.Pilots.Length);
    private void ChangeSize(object sender, RoutedEventArgs e) => Restart(replay.Pilots.Length switch { 2 => 3, 3 => 20, _ => 2 });
    private void ChangeSpeed(object sender, RoutedEventArgs e)
    {
        if (watch.IsRunning)
        {
            elapsed += watch.Elapsed.TotalSeconds * speed;
            watch.Restart();
        }
        speed = speed switch { 1 => 2, 2 => 4, 4 => 0.5, _ => 1 };
        Speed.Content = $"{speed}×";
    }

    private void ToggleMute(object sender, RoutedEventArgs e)
    {
        speaker.Silence(!speaker.Muted);
        DrawAudio();
    }
    private void ConfigureVoice()
    {
        speaker.Configure(speaker.Selected, (int)Rate.Value, (int)Volume.Value);
        DrawAudio();
    }
    private void CycleVoice(object sender, RoutedEventArgs e)
    {
        if (speaker.Available) speaker.Configure((speaker.Selected + 1) % speaker.Names.Count, (int)Rate.Value, (int)Volume.Value);
        DrawAudio();
    }
    private void PreviewVoice(object sender, RoutedEventArgs e)
    {
        speaker.Preview(replay.Pilots[0].SpokenName);
        DrawAudio();
    }
    private Alert? LastActive => replay.Timeline.LastOrDefault(a => a.Active && a.State != State.Monitoring && !a.Pilot.Muted);
    private void RepeatActive(object sender, RoutedEventArgs e)
    {
        if (LastActive is Alert item) speaker.Repeat(item);
        DrawAudio();
    }
    private void DrawAudio()
    {
        Mute.Content = speaker.Muted ? "Unmute" : "Mute voice";
        Mute.IsEnabled = Voice.IsEnabled = speaker.Available;
        Voice.Content = speaker.Available ? speaker.Names[speaker.Selected] : "Unavailable";
        Preview.IsEnabled = speaker.Available && speaker.Routed && !speaker.Muted && !watch.IsRunning;
        Repeat.IsEnabled = speaker.Available && speaker.Routed && !speaker.Muted && LastActive != null;
        AudioStatus.Text = !speaker.Available ? "Visual only" : !speaker.Routed ? "Choose output" : speaker.Muted || Volume.Value < 1 ? "Silent" : "Windows audio";
    }

    internal static Brush ColorOf(string hex) => (Brush)new BrushConverter().ConvertFromString(hex)!;
    private static readonly Brush MutedText = ColorOf("#9AAFC6");
    private static readonly Brush[] ColorsByState = { ColorOf("#64E1BB"), ColorOf("#FFC064"), ColorOf("#FF788A"), ColorOf("#ADBBCD") };
    private static readonly Brush[] Backgrounds = { ColorOf("#122432"), ColorOf("#30281F"), ColorOf("#321F2C"), ColorOf("#202837") };
    private static TextBlock Text(string value, double size, Brush brush, bool bold = false) => new()
    {
        Text = value,
        FontSize = size,
        Foreground = brush,
        VerticalAlignment = VerticalAlignment.Center,
        FontWeight = bold ? FontWeights.SemiBold : FontWeights.Normal,
        TextTrimming = TextTrimming.CharacterEllipsis
    };
    private static string Time(int sec) => $"00:{sec:00}";
    private static string Description(Pilot pilot) => pilot.State switch
    {
        State.Critical => "Repeated hits",
        State.Attention => "Incoming damage",
        State.Unknown => "Log feed lost",
        _ => "Monitoring"
    };

    private Border Card(Pilot pilot, bool small)
    {
        var color = ColorsByState[(int)pilot.State];
        var panel = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
        var top = new DockPanel();
        var sound = new Button
        {
            Content = pilot.Muted ? "Muted" : "Voice",
            FontSize = 12,
            Foreground = pilot.Muted ? ColorsByState[1] : MutedText,
            Padding = new Thickness(7, 3, 7, 3),
            ToolTip = $"Toggle voice for {pilot.Name}"
        };
        sound.Click += (_, _) => { speaker.MutePilot(pilot); rendered = -1; Draw(); };
        DockPanel.SetDock(sound, Dock.Right);
        top.Children.Add(sound);
        top.Children.Add(Text(pilot.Name, small ? 14 : 21, Brushes.White, true));
        panel.Children.Add(top);
        var status = Text("●  " + Description(pilot), small ? 13 : 16, color, true);
        status.Margin = new Thickness(0, small ? 2 : 16, 0, small ? 0 : 10);
        panel.Children.Add(status);
        string detail = $"Feed {pilot.Slot + 1:00}    /    Last update {Time(pilot.LastSeen)}";
        var dps = pilot.Dps?.ToString("N1") ?? "—";
        if (replay.Pilots.Length == 2)
        {
            var stats = Text($"{dps} DPS     /     {pilot.Dealt:N0} dealt     /     {pilot.Received:N0} taken", 16, Brushes.White, true);
            stats.ToolTip = $"Simulated damage dealt divided by {pilot.CoveredSeconds} covered seconds. Feed gaps excluded.";
            stats.Margin = new Thickness(0, 2, 0, 10);
            panel.Children.Add(stats);
            detail += $"    /    {pilot.CoveredSeconds}s covered";
        }
        else detail += $"    /    {dps} DPS";
        if (!small) panel.Children.Add(Text(detail, 13, MutedText));
        return new Border
        {
            Background = Backgrounds[(int)pilot.State],
            BorderBrush = color,
            BorderThickness = new Thickness(3, 0, 0, 0),
            CornerRadius = new CornerRadius(6),
            Margin = new Thickness(5, 3, 5, 3),
            Padding = new Thickness(small ? 10 : 18, 0, small ? 8 : 16, 0),
            Child = panel,
            ToolTip = small ? detail : null
        };
    }

    private void DrawTimeline()
    {
        eventCount = replay.Timeline.Count;
        Events.Children.Clear();
        if (replay.Timeline.Count == 0)
        {
            var empty = Text("No events yet. The first simulated hit arrives at 00:03.", 14, MutedText);
            empty.Margin = new Thickness(4, 12, 0, 0);
            Events.Children.Add(empty);
        }
        foreach (var item in replay.Timeline.AsEnumerable().Reverse())
        {
            var line = new StackPanel { Orientation = Orientation.Horizontal, Margin = new Thickness(4, 6, 0, 6) };
            var stamp = Text(Time(item.Second), 14, MutedText);
            stamp.Width = 86;
            stamp.FontFamily = new FontFamily("Consolas");
            line.Children.Add(stamp);
            var name = Text(item.Pilot.Name, 14, Brushes.White, true);
            name.Width = 184;
            line.Children.Add(name);
            line.Children.Add(Text("●  " + item.Reason, 14, ColorsByState[(int)item.State]));
            Events.Children.Add(line);
        }
        History.ScrollToTop();
    }

    private void UpdateProgress() => Progress.Width = Track.ActualWidth * replay.Second / Replay.Duration;
    private void Draw()
    {
        Play.Content = watch.IsRunning ? "Pause" : replay.Second == Replay.Duration ? "Play again" : replay.Second == 0 ? "Start replay" : "Resume";
        DrawAudio();
        if (rendered == replay.Second) return;
        rendered = replay.Second;
        Clock.Text = $"{Time(replay.Second)} / {Time(Replay.Duration)}";
        UpdateProgress();
        bool small = replay.Pilots.Length == 20;
        SizeToggle.Content = replay.Pilots.Length switch { 2 => "Load 3 pilots", 3 => "Load 20 pilots", _ => "Load 2 pilots" };
        Cards.Columns = small ? 4 : replay.Pilots.Length;
        CardRow.Height = new GridLength(small ? 306 : replay.Pilots.Length == 2 ? 180 : 156);
        Cards.Children.Clear();
        foreach (var pilot in replay.Pilots) Cards.Children.Add(Card(pilot, small));
        Summary.Text = string.Join("    /    ", Enum.GetValues<State>().Select(state =>
            $"{replay.Pilots.Count(p => p.State == state)} {state.ToString().ToLowerInvariant()}"));
        if (eventCount != replay.Timeline.Count) DrawTimeline();
    }

    internal void ShowSample(int count, int time)
    {
        Restart(count);
        replay.Advance(time);
        Draw();
        DrawTimeline();
    }
}
