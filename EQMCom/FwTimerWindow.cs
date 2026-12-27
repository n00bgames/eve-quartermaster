using System;
using System.Diagnostics;
using System.Globalization;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace EQMCom;

partial class Board
{
    private void OpenFwTimer(object sender, RoutedEventArgs e)
    {
        var at = DateTimeOffset.UtcNow;
        new FwTimerWindow(this, ClientCheck.PilotNames(), at) { Owner = this }.ShowDialog();
    }
}

internal sealed class FwTimerWindow : Window
{
    internal static string TimerLink(string pilot, DateTimeOffset at)
    {
        var name = pilot.Trim();
        if (name.Length is 0 or > 64 || name.Any(char.IsControl))
            throw new ArgumentException("Enter an EVE pilot name.");
        return "https://eqm.easyduneadmin.app/#fw-retire?pilot=" + Uri.EscapeDataString(name)
            + "&at=" + at.ToUnixTimeMilliseconds().ToString(CultureInfo.InvariantCulture);
    }

    internal FwTimerWindow(Board board, string[] pilots, DateTimeOffset at)
    {
        Title = "EQM Commander • Faction warfare";
        Width = 500;
        SizeToContent = SizeToContent.Height;
        ResizeMode = ResizeMode.NoResize;
        WindowStartupLocation = WindowStartupLocation.CenterOwner;
        Background = board.Background;
        Foreground = board.Foreground;
        FontFamily = board.FontFamily;
        FontSize = 14;
        var panel = new StackPanel { Margin = new Thickness(24) };
        Content = panel;
        var accent = new SolidColorBrush(Color.FromRgb(100, 225, 214));
        void Line(string text, double size = 14, Brush? color = null) =>
            panel.Children.Add(new TextBlock { Text = text, FontSize = size, Foreground = color ?? Foreground,
                TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 0, 0, 10) });

        Line("Faction warfare retirement", 21, accent);
        Line("Retire in EVE first. Confirm the pilot in EQM to save a 24-hour direct enlistment timer in your browser.");
        Line("Pilot · select a running client or type a name", 13);
        var names = pilots.Where(n => !string.IsNullOrWhiteSpace(n)).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        var picker = new ComboBox { IsEditable = true, ItemsSource = names, SelectedIndex = names.Length == 1 ? 0 : -1,
            Foreground = Brushes.Black, Padding = new Thickness(8), Margin = new Thickness(0, 0, 0, 16) };
        panel.Children.Add(picker);
        Line("Retired   " + at.UtcDateTime.ToString("yyyy-MM-dd  HH:mm:ss 'UTC'", CultureInfo.InvariantCulture));
        Line("Ends       " + at.UtcDateTime.AddDays(1).ToString("yyyy-MM-dd  HH:mm:ss 'UTC'", CultureInfo.InvariantCulture), 14, accent);
        var error = new TextBlock { Foreground = Brushes.SandyBrown, TextWrapping = TextWrapping.Wrap };
        panel.Children.Add(error);
        var actions = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right,
            Margin = new Thickness(0, 10, 0, 0) };
        panel.Children.Add(actions);
        var style = (Style)board.FindResource(typeof(Button));
        actions.Children.Add(new Button { Content = "Cancel", Style = style, IsCancel = true });
        var start = new Button { Content = "Open timer in EQM", Style = style, Background = accent, Foreground = Brushes.Black,
            Margin = new Thickness(10, 0, 0, 0), IsDefault = true };
        actions.Children.Add(start);
        start.Click += (_, _) =>
        {
            try
            {
                if (DateTimeOffset.UtcNow - at > TimeSpan.FromMinutes(10))
                {
                    error.Text = "This time is stale. Enter the actual retirement time under Characters in EQM.";
                    return;
                }
                Process.Start(new ProcessStartInfo(TimerLink(picker.Text, at)) { UseShellExecute = true });
                DialogResult = true;
            }
            catch (ArgumentException ex) { error.Text = ex.Message; }
            catch (Exception ex) when (ex is System.ComponentModel.Win32Exception or InvalidOperationException)
            { error.Text = "Could not open your default browser. Enter the UTC time under Characters in EQM."; }
        };
        Loaded += (_, _) => picker.Focus();
    }
}
