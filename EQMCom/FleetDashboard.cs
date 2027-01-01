using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;

namespace EQMCom;


// Project summaries explicitly. Never serialize a recorder, log, roster file or window.
internal static class FleetSample
{
    internal static object Recorder(int slot, CombatRecorder.Recording recording, DateTimeOffset now)
    {
        var p = recording.Pilot;
        var h = recording.Hauling;
        var trip = h?.Trips.LastOrDefault();
        var last = trip?.Events.LastOrDefault();
        var jump = trip?.Events.LastOrDefault(e => e.Kind=="Jump");
        long? elapsed = trip?.Seconds;
        if (last != null && last.Kind != "Dock" && trip!.Events[0].Kind == "Undock")
            elapsed = Math.Max(0,(long)((recording.State=="Recording" ? now : recording.SavedUtc)-trip.Events[0].At).TotalSeconds);
        return new {
            Slot=slot, Pilot=p.Listener, recording.State, p.Dealt, p.Taken, p.OutgoingHits, p.IncomingHits,
            p.LargestOutgoing, p.LargestIncoming, p.Unclassified, p.CombatSeconds,
            Hauling=h==null ? null : new {
                h.Completed, Trips=h.Trips.Length,h.Jumps,h.TotalSeconds, Last=last?.Kind,
                Origin=jump?.From, Destination=jump?.To ?? trip?.Events.FirstOrDefault()?.To,
                Elapsed=elapsed, Gap=trip?.Events.Any(e=>e.Gap) ?? false
            }
        };
    }

    internal static object Mining(MoonSnapshot report, bool running, DateTimeOffset now) => new {
        Running=running, report.ActiveSeconds, report.Rates,
        Pilots=report.Pilots.Select(p=>new {
            p.Pilot,p.Role,p.Units,p.BonusUnits,p.Ores,p.Rates,p.Lasers,
            Cycles=p.Lasers==null ? (int?)null : p.Drops.Count(d=>!d.Bonus),
            Recent=!running || p.Lasers==null || p.Error!=null ? (int?)null :
                Math.Min(2,p.Drops.Count(d=>!d.Bonus && d.At<=now && d.At>now.AddSeconds(-p.Lasers.CycleSeconds-2))),
            Warning=p.Error!=null || p.UnparsedRows>0
        }).ToArray()
    };
}

partial class Board
{
    private CombatWindow? secondRecorder;
    private bool exitingDashboard;
    private FleetLinkWindow? dashboard;
    private readonly Dictionary<int, CombatRecorder.Recording> recordings = new();
    private MoonSnapshot? miningReport;
    private object? savedMining;
    private bool miningLive;

    internal void ReportRecording(int slot, CombatRecorder.Recording recording) => recordings[slot]=recording;
    internal bool AlreadyRecording(int slot,string name) => recordings.Any(p=>p.Key!=slot &&
        p.Value.State=="Recording" && p.Value.Pilot.Listener.Equals(name,StringComparison.OrdinalIgnoreCase));
    internal void ReportMining(MoonSnapshot report, bool running) { miningReport=report; miningLive=running; }
    internal void ReportManualMining(MiningSummary summary)
    {
        if(dashboard?.Paired!=true)return;
        savedMining=new {
            summary.ActiveSeconds,summary.SharedPauseSeconds,summary.UnknownSeconds,summary.ExcludedSeconds,
            Pilots=summary.Pilots.Values.Select(p=>new {
                Pilot=new string(p.Name.Where(c=>!char.IsControl(c)).Take(80).ToArray()),
                p.TrackedSeconds,p.IdleSeconds,p.UnknownSeconds,p.LaserSeconds,p.IdleLaserSeconds
            }).Where(p=>p.Pilot.Length>0).ToArray()
        };
    }

    internal void BeginDashboard()
    {
        // Do not re-send completed sessions from before the account was paired.
        if (!miningLive) miningReport=null;
        savedMining=null;
        foreach(var key in recordings.Where(e=>e.Value.State!="Recording").Select(e=>e.Key).ToArray())
            recordings.Remove(key);
    }

    internal object DashboardSample(int sequence, bool finished, ResourceFrame? resource)
    {
        var now=DateTimeOffset.UtcNow;
        return new {
            Sequence=sequence, Finished=finished, Resource=resource, Manual=savedMining,
            Mining=miningReport==null ? null : FleetSample.Mining(miningReport,miningLive,now),
            Recorders=recordings.OrderBy(e=>e.Key).Select(e=>FleetSample.Recorder(e.Key,e.Value,now)).ToArray(),
            Counters=Array.Empty<object>()
        };
    }

    internal CombatWindow SecondRecorder()
    {
        if (secondRecorder!=null) return secondRecorder;
        secondRecorder=new CombatWindow(this) { Owner=this, DashboardSlot=2, Title="Commander  •  Recorder 2" };
        secondRecorder.Mode.SelectedIndex=1;
        secondRecorder.Closed+=(_,_)=>{secondRecorder=null;HaulerButton.Content="Recorder 2";};
        return secondRecorder;
    }

    private void OpenHauler(object sender, RoutedEventArgs e) => SecondRecorder().RestoreWindow();

    private void OpenDashboard(object sender, RoutedEventArgs e)
    {
        if (dashboard==null)
        {
            dashboard=new FleetLinkWindow(this) { Owner=this };
            dashboard.Closed+=(_,_)=>dashboard=null;
        }
        if(DockTool(dashboard,"Dashboard"))return;
        dashboard.Show();
        dashboard.WindowState=WindowState.Normal;
        dashboard.Activate();
    }

    internal void DashboardStatus(string text, bool live)
    {
        FleetButton.Content=text;
        FleetButton.Foreground=live ? Brushes.Turquoise : Brushes.White;
    }
}

internal sealed class FleetLinkWindow : Window
{
    private readonly Board board;
    private readonly DispatcherTimer timer=new() {Interval=TimeSpan.FromSeconds(5)};
    private readonly PasswordBox code=new() {Padding=new Thickness(9),MaxLength=64,FontSize=15};
    private readonly TextBlock status=new() {TextWrapping=TextWrapping.Wrap,Foreground=Brushes.Turquoise,Margin=new Thickness(0,12,0,0)};
    private readonly Button connect=new() {Content="Connect",Margin=new Thickness(0,16,8,0)};
    private readonly HttpClient http;
    private bool pending, closed, disconnecting;
    private string? token;
    private int sequence;
    private DateTimeOffset expires;
    private Task? upload;
    internal bool Connected => token!=null || pending;
    internal bool Paired => token!=null;
    internal async Task FinishBeforeExit()
    {
        while(pending)await Task.Delay(40);
        if(token!=null)await Toggle();
    }

    internal FleetLinkWindow(Board owner,HttpMessageHandler? handler=null)
    {
        board=owner;
        http=new HttpClient(handler ?? new HttpClientHandler {AllowAutoRedirect=false,UseCookies=false})
        { BaseAddress=new Uri("https://eqm.easyduneadmin.app/api/commander/dashboard/"), Timeout=TimeSpan.FromSeconds(8) };
        Title="EQM Commander   •   Live dashboard";
        Icon=owner.Icon;
        Background=owner.Background; Foreground=Brushes.White; FontFamily=owner.FontFamily;
        Width=530; Height=430; MinWidth=420; MinHeight=320;
        WindowStartupLocation=WindowStartupLocation.CenterOwner;
        Resources[typeof(Button)]=owner.FindResource(typeof(Button));
        var stack=new StackPanel {Margin=new Thickness(24)};
        Content=new ScrollViewer {Content=stack,VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
        void Line(string text,int size=14) => stack.Children.Add(new TextBlock {Text=text,FontSize=size,TextWrapping=TextWrapping.Wrap,Margin=new Thickness(0,0,0,12)});
        Line("Live dashboard",23);
        Line("In EQM, choose EQMCom → Dashboard → Pair PC. Paste the one-time code here. Connect only to your own account.");
        Line("EQM saves resource samples, pilot names, Moon mining, saved mining totals, damage and trip summaries every five seconds for up to 12 hours. Raw game logs stay on this PC.");
        Line("Run Moon mining, Record combat and Recorder 2 together. Recorder 2 starts in hauling mode. Minimize Commander to keep reporting.");
        stack.Children.Add(code);
        var actions=new StackPanel {Orientation=Orientation.Horizontal};
        actions.Children.Add(connect);
        var hide=new Button {Content="Hide",Margin=connect.Margin};
        hide.Click+=(_,_)=>HidePanel();
        actions.Children.Add(hide);
        stack.Children.Add(actions);
        stack.Children.Add(status);
        status.Text="Disconnected  •  Local recording available";
        connect.Click+=async (_,_)=>await Toggle();
        timer.Tick+=(_,_)=>{if(upload?.IsCompleted!=false && token!=null)upload=Send(false);};
        Closing+=(_,e)=>{if (pending || token!=null){e.Cancel=true;HidePanel();}};
        Closed+=(_,_)=>{closed=true;timer.Stop();http.Dispose();};
    }
    private void HidePanel(){if(board.Docking)board.ShowHome();else Hide();}

    private async Task<HttpResponseMessage> Post(string route,string bearer,object? body=null)
    {
        using var request=new HttpRequestMessage(HttpMethod.Post,route);
        request.Headers.Authorization=new AuthenticationHeaderValue("Bearer",bearer);
        if(body!=null)request.Content=JsonContent.Create(body,options:new JsonSerializerOptions());
        return await http.SendAsync(request);
    }

    private void End(string message)
    {
        timer.Stop();token=null;
        board.DashboardStatus("Dashboard",false);
        status.Text=message;connect.Content="Connect";code.IsEnabled=true;
    }

    private async Task Toggle()
    {
        if(pending)return;
        pending=true;connect.IsEnabled=false;
        try
        {
            if(token!=null)
            {
                disconnecting=true;timer.Stop();
                if(upload!=null)await upload;
                if(token!=null)await Send(true);
                return;
            }
            string secret=code.Password.Trim();code.Clear();
            if(!Regex.IsMatch(secret,@"^eqmb_[A-Za-z0-9_-]{43}$"))
            {status.Text="Use a fresh dashboard code from EQMCom → Dashboard.";return;}
            status.Text="Connecting…";
            using var response=await Post("exchange",secret);
            response.EnsureSuccessStatusCode();
            var result=await response.Content.ReadFromJsonAsync<JsonElement>();
            string? credential=result.GetProperty("token").GetString();
            if(!Regex.IsMatch(credential??"", @"^eqmf_[1-9]\d*_[A-Za-z0-9_-]{43}$"))throw new JsonException();
            if(closed)return;
            expires=DateTimeOffset.FromUnixTimeSeconds(result.GetProperty("expires").GetInt64());
            board.BeginDashboard();
            sequence=0;token=credential;code.IsEnabled=false;connect.Content="Disconnect";
            status.Text="Connected  •  Sampling resources…";
            timer.Start();upload=Send(false);
        }
        catch(Exception){End("Could not connect. Check EQM and generate a new dashboard code.");}
        finally{pending=disconnecting=false;connect.IsEnabled=true;}
    }

    private async Task Send(bool finished)
    {
        try
        {
            ResourceFrame? resource=null;
            try{resource=await board.ReadResources();}catch(Exception){/* Other monitors can still report. */}
            if(closed || token==null)return;
            using var response=await Post("sample",token,board.DashboardSample(++sequence,finished,resource));
            if(closed)return;
            if((int)response.StatusCode is 401 or 403 or 404)
            {End("Link ended. Pair again in EQM.");return;}
            response.EnsureSuccessStatusCode();
            var reply=await response.Content.ReadFromJsonAsync<JsonElement>();
            if(reply.GetProperty("ack").GetInt32()!=sequence)throw new JsonException();
            if(finished){End("Disconnected  •  History saved in EQM");return;}
            board.DashboardStatus(resource==null?"EQM • Check":"EQM • Live",true);
            status.Text=$"Sent {DateTimeOffset.UtcNow:HH:mm:ss} UTC  •  Link expires {expires:MMM d HH:mm} UTC"+
                (resource==null?"  •  Resource sample unavailable":"");
        }
        catch(Exception)
        {
            if(closed)return;
            if(finished)End("Stopped locally. Final update unconfirmed. Disconnect in EQM.");
            else if(!disconnecting){board.DashboardStatus("EQM • Retry",false);status.Text="Update failed. Local recording continues. Retrying…";}
        }
    }
}
