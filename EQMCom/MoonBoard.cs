using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace EQMCom;

partial class Board
{
    private MoonWindow? moon;
    internal void WarnLaser(string pilot)
    {
        var name = Names.Characters.TryGetValue(pilot, out var alias) ? alias.Say(pilot) : pilot;
        speaker.WarnLaser(name);
    }
    private void OpenMoon(object sender, RoutedEventArgs e)
    {
        Pause();
        Draw();
        if (moon == null)
        {
            moon = new MoonWindow(this) { Owner = this };
            moon.Closed += (_, _) =>
            {
                moon = null;
                MoonCards.Visibility=Visibility.Collapsed;
                ShowMiningHeader(false);
                ReplayArea.Visibility=Visibility.Visible;
                MoonButton.Content="Moon mining";
                MoonButton.ClearValue(BackgroundProperty);
                MoonButton.ClearValue(ForegroundProperty);
                Play.IsEnabled=Speed.IsEnabled=SizeToggle.IsEnabled=true;
                RosterLabel.Text="REPLAY PILOTS";
                rendered=-1;
                Draw();
            };
            if(!DockTool(moon,"Moon mining",moon.StartDocked))moon.Show();
        }
        if(Docking){DockTool(moon,"Moon mining");return;}
        if (moon.WindowState == WindowState.Minimized) moon.WindowState = WindowState.Normal;
        moon.Activate();
    }

    internal void ShowMoonRoster(string?[] pilots, bool[] drones, MoonSnapshot? snapshot, bool running, bool failed)
    {
        MoonCards.Visibility=Visibility.Visible;
        ShowMiningHeader(true);
        ReplayArea.Visibility=Visibility.Collapsed;
        Play.IsEnabled=Speed.IsEnabled=SizeToggle.IsEnabled=false;
        RosterLabel.Text="MOON PILOTS";
        MoonButton.Content=failed?"Moon • Check":running?"Moon • Live":"Moon mining";
        MoonButton.Background=failed?Brushes.Orange:running?Brushes.Turquoise:ColorOf("#202E40");
        MoonButton.Foreground=running||failed?Brushes.Black:Brushes.White;
        Summary.Text=failed?"Check Moon mining":snapshot==null?"Not recording":$"{(running?"Live":"Stopped")}  •  {snapshot.LaserUnits+snapshot.DroneUnits:N0} units";
        MoonCards.Children.Clear();
        for(int i=0;i<6;i++)
        {
            var p=snapshot?.Pilots[i];
            var name=pilots[i];
            var panel=new StackPanel { VerticalAlignment=VerticalAlignment.Center };
            panel.Children.Add(Text(drones[i] ? "DRONE ONLY" : "LASERS",12,MutedText,true));
            panel.Children.Add(Text(name==null?"Choose pilot":Names.Label(name),17,Brushes.White,true));
            panel.Children.Add(Text(p==null?"Not recording":$"{p.Units:N0} units  ·  {MiningRate.Format(p.Rates.Total.SessionM3PerSecond)} m³/s avg",16,p==null?MutedText:Brushes.Turquoise,true));
            string last=p?.Drops.LastOrDefault() is {} d?$"Last yield  {d.At:HH:mm:ss} UTC":"Waiting for yield";
            panel.Children.Add(Text(p==null?"Start tracking in Moon mining":p.Error==null?last:"Check log",13,MutedText));
            if(p?.Lasers?.UptimePercent is double up)panel.Children.Add(Text($"Estimated uptime  {up:F1}%",13,MutedText));
            MoonCards.Children.Add(new Border {Child=panel, Padding=new Thickness(12,4,12,4),Margin=new Thickness(4),
                Background=ColorOf("#142437"),CornerRadius=new CornerRadius(7),ToolTip=name});
        }
    }
}
