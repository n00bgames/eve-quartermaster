using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using Microsoft.Win32;

namespace EQMCom;

internal sealed class PilotNamesWindow : Window
{
    private sealed record Row(string Key, bool Simulated, TextBox Display, TextBox Say);
    private readonly List<Row> rows = [];
    private readonly StackPanel characters = new();
    private readonly TextBlock message = new() { TextWrapping = TextWrapping.Wrap, Foreground = Brushes.Gold };
    private readonly Commander speaker;
    public PilotNames? Saved { get; private set; }

    internal PilotNamesWindow(Board board, Commander commander)
    {
        speaker = commander;
        Title = "EQM Commander  •  Pilot names";
        Icon = board.Icon;
        Background = board.Background;
        Foreground = Brushes.White;
        FontSize = 14;
        Width = 896;
        Height = 680;
        MinWidth = 760;
        MinHeight = 460;
        WindowStartupLocation = WindowStartupLocation.CenterOwner;
        Resources[typeof(Button)] = board.FindResource(typeof(Button));
        var root = new DockPanel { Margin = new Thickness(24) };
        Content = root;
        var top = new StackPanel();
        DockPanel.SetDock(top, Dock.Top);
        root.Children.Add(top);
        top.Children.Add(new TextBlock { Text = "Pilot names", FontSize = 24, FontWeight = FontWeights.SemiBold });
        top.Children.Add(Hint("Set a display name and optional pronunciation. Clear both fields to restore the original name."));
        var header = Columns();
        header.Margin = new Thickness(0, 12, 20, 2);
        AddCell(header, 0, Hint("Original name"));
        AddCell(header, 1, Hint("Display name"));
        AddCell(header, 2, Hint("Pronunciation"));
        top.Children.Add(header);

        var bottom = new DockPanel { Margin = new Thickness(0, 16, 0, 0) };
        DockPanel.SetDock(bottom, Dock.Bottom);
        root.Children.Add(bottom);
        var save = new Button { Content = "Save names", Background = Brushes.Turquoise, Foreground = Brushes.Black };
        save.Click += Save;
        DockPanel.SetDock(save, Dock.Right);
        bottom.Children.Add(save);
        var cancel = new Button { Content = "Cancel", Margin = new Thickness(0,0,8,0), IsCancel = true };
        DockPanel.SetDock(cancel, Dock.Right);
        bottom.Children.Add(cancel);
        bottom.Children.Add(message);
        message.Text = "Saved on this PC only. Pairing always uses the original EVE name.";
        message.Foreground = Brushes.LightSteelBlue;

        var list = new StackPanel();
        var scroll = new ScrollViewer { Content = list, VerticalScrollBarVisibility = ScrollBarVisibility.Visible };
        root.Children.Add(scroll);
        var add = new Button { Content = "Add from Gamelog", FontSize = 13, Padding = new Thickness(10,5,10,5) };
        var head = new DockPanel { Margin = new Thickness(0,6,8,4) };
        DockPanel.SetDock(add, Dock.Right);
        head.Children.Add(add);
        head.Children.Add(Section("EVE pilots"));
        list.Children.Add(head);
        list.Children.Add(Hint("Choose a pilot’s game log to set a local alias in combat recordings and reviews. Live combat stays silent."));
        list.Children.Add(characters);
        foreach (var (key, value) in board.Names.Characters)
            AddRow(characters, key, false, value);
        add.Click += (_, _) => {
            var pick = new OpenFileDialog {
                Title = "Select named pilot Gamelogs", Multiselect = true, Filter = "EVE game logs|*.txt",
                InitialDirectory = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), @"EVE\logs\Gamelogs")
            };
            if (pick.ShowDialog(this) != true) return;
            try
            {
                var names = pick.FileNames.Select(f => CombatRecorder.Identify(f).Listener).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
                foreach (string name in names)
                    if (!rows.Any(r => !r.Simulated && r.Key.Equals(name, StringComparison.OrdinalIgnoreCase)))
                        AddRow(characters, name, false, null);
                scroll.ScrollToTop();
            }
            catch (Exception ex) { Error(ex.Message); }
        };
        list.Children.Add(Section("Replay pilots"));
        list.Children.Add(Hint("Names apply to replay cards, the timeline and spoken alerts. Leave pronunciation blank to say the display name."));
        foreach (string key in Replay.Callsigns) AddRow(list, key, true, board.Names.ReplayNames.GetValueOrDefault(key));
        Closed += (_, _) => speaker.Stop();
    }

    private static TextBlock Hint(string text) => new() { Text = text, Foreground = Brushes.LightSteelBlue, TextWrapping = TextWrapping.Wrap,
        Margin = new Thickness(0, 5, 10, 5), FontSize = 13 };
    private static TextBlock Section(string text) => new() { Text = text, FontWeight = FontWeights.SemiBold, FontSize = 16,
        Foreground = Brushes.Turquoise, Margin = new Thickness(0, 10, 0, 3) };
    private static Grid Columns()
    {
        var grid = new Grid { Margin = new Thickness(0,4,6,4) };
        for (int i = 0; i < 3; i++) grid.ColumnDefinitions.Add(new ColumnDefinition());
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(86) });
        return grid;
    }
    private static void AddCell(Grid grid, int column, FrameworkElement control)
    {
        Grid.SetColumn(control, column);
        grid.Children.Add(control);
    }
    private static TextBox Input(string? initial, string hint) => new() {
        Text = initial ?? "", MaxLength = 40, ToolTip = hint, VerticalContentAlignment = VerticalAlignment.Center,
        Padding = new Thickness(8,6,8,6), Margin = new Thickness(0,0,10,0), CaretBrush = Brushes.White,
        Background = new SolidColorBrush(Color.FromRgb(27,42,59)), Foreground = Brushes.White,
        BorderThickness = new Thickness(0)
    };

    private void AddRow(StackPanel target, string key, bool simulated, Callsign? value)
    {
        var grid = Columns();
        var display = Input(value?.Display, $"Display name for {key}");
        var say = Input(value?.Pronunciation, $"Say this instead of the display name for {key}");
        rows.Add(new Row(key, simulated, display, say));
        AddCell(grid, 0, new TextBlock { Text = key, ToolTip = key, TextTrimming = TextTrimming.CharacterEllipsis,
            Margin = new Thickness(0,0,10,0), VerticalAlignment = VerticalAlignment.Center });
        AddCell(grid, 1, display);
        AddCell(grid, 2, say);
        var preview = new Button { Content = "Preview", Padding = new Thickness(8,6,8,6) };
        preview.Click += (_, _) => {
            try
            {
                if (!speaker.Available || speaker.Muted || !speaker.Routed)
                    throw new InvalidDataException("Unmute Commander and select an available voice output on the board.");
                var entry = PilotNames.Validate(display.Text, say.Text);
                if (!simulated && entry.Display == "" && entry.Pronunciation == "")
                    throw new InvalidDataException("Enter a callsign or pronunciation to preview.");
                speaker.Preview(entry.Say(key));
            }
            catch (InvalidDataException ex) { Error(ex.Message); }
        };
        AddCell(grid, 3, preview);
        target.Children.Add(grid);
    }
    private void Error(string text)
    {
        message.Text = text;
        message.Foreground = Brushes.Gold;
    }
    private void Save(object sender, RoutedEventArgs e)
    {
        var pending = new PilotNames();
        try
        {
            var unique = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var row in rows)
            {
                pending.Set(row.Key, row.Simulated, row.Display.Text, row.Say.Text);
                string label = row.Display.Text.Trim();
                if (row.Simulated && !unique.Add(label.Length > 0 ? label : row.Key))
                    throw new InvalidDataException($"Choose a unique replay callsign for {row.Key}.");
            }
            pending.Save();
            Saved = pending;
            DialogResult = true;
        }
        catch (Exception ex) { Error(ex.Message); }
    }
}
