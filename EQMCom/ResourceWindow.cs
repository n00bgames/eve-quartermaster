using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Media;
using System.Windows.Threading;

namespace EQMCom;

partial class Board
{
    private ResourceWindow? resourceWindow;
    private void ShowResources(object sender, RoutedEventArgs e)
    {
        if (resourceWindow == null)
        {
            resourceWindow = new ResourceWindow(this) { Owner = this };
            resourceWindow.Closed += (_,_) => resourceWindow = null;
            if(!DockTool(resourceWindow,"Resources",resourceWindow.StartDocked))resourceWindow.Show();
        }
        if(Docking){DockTool(resourceWindow,"Resources");return;}
        if (resourceWindow.WindowState == WindowState.Minimized) resourceWindow.WindowState = WindowState.Normal;
        resourceWindow.Activate();
    }
}

internal sealed class ResourceWindow : Window
{
    private readonly Board owner;
    private readonly DispatcherTimer timer = new() { Interval = TimeSpan.FromSeconds(2) };
    private readonly Queue<ResourceFrame> history = new();
    private readonly TextBlock[] values = new TextBlock[4];
    private readonly StackPanel table = new();
    private readonly TextBlock timing = Label("",13), detail = Label("",14), status = Label("",13);
    private readonly Button record = new() {Content="Record session"};
    private static readonly string folder = Path.Combine(AppContext.BaseDirectory,"Recordings","Resources");
    private StreamWriter? writer;
    private string saved = "";
    private bool busy, closed;

    private static TextBlock Label(string text, int size, Brush? color=null) => new()
    {
        Text=text, FontSize=size, Foreground=color ?? Brushes.LightSteelBlue, TextWrapping=TextWrapping.Wrap,
        VerticalAlignment=VerticalAlignment.Center, Margin=new Thickness(6,4,6,4)
    };

    internal ResourceWindow(Board board, bool preview=false)
    {
        owner=board;
        Title="EQM Commander   •   Client resources";
        Icon=board.Icon;
        Background=board.Background;
        Foreground=Brushes.White;
        WindowStartupLocation=WindowStartupLocation.CenterOwner;
        Width=1060; MinWidth=880; Height=740; MinHeight=480;
        FontFamily=board.FontFamily;
        Resources[typeof(Button)] = board.FindResource(typeof(Button));
        var root=new StackPanel {Margin=new Thickness(20)};
        Content=new ScrollViewer {Content=root, VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
        var top=new DockPanel();
        var open=new Button { Content="Open reports",Margin=new Thickness(10,0,0,0) };
        open.Click+=(_,_)=>{
            try { Directory.CreateDirectory(folder); Process.Start(new ProcessStartInfo(folder){ UseShellExecute=true }); }
            catch(Exception e) { status.Text=e.Message; }
        };
        record.Background=Brushes.Turquoise;
        record.Foreground=Brushes.Black;
        record.Click+=(_,_)=>Toggle();
        foreach (var b in new[]{open,record}) {DockPanel.SetDock(b,Dock.Right);top.Children.Add(b);}
        top.Children.Add(Label("Client resources",24,Brushes.White));
        root.Children.Add(top);
        root.Children.Add(timing);
        var cards = new UniformGrid { Columns=4,Margin=new Thickness(0,12,0,14) };
        string[] titles=["RAM AVAILABLE","SYSTEM COMMIT","DEDICATED GPU","EVE WORKING SET"];
        for(int i=0;i<titles.Length;i++)
        {
            var column=new StackPanel();
            column.Children.Add(Label(titles[i],12));
            values[i]=Label("—",20,i==0?Brushes.Turquoise:Brushes.White);
            column.Children.Add(values[i]);
            cards.Children.Add(new Border {Child=column,CornerRadius=new CornerRadius(7),Padding=new Thickness(8),
                Margin=new Thickness(4,0,4,0),Background=Board.ColorOf("#142437")});
        }
        root.Children.Add(cards);
        root.Children.Add(table);
        root.Children.Add(new Border { Child=detail, Background=Board.ColorOf("#142437"), Padding=new Thickness(9),
            CornerRadius=new CornerRadius(6),Margin=new Thickness(4,14,4,8)});
        root.Children.Add(Label("Focus averages use the last 15 minutes. Minimized windows are separate. CPU is a share of the whole PC. Faults include soft faults.",13));
        root.Children.Add(Label("Record session also writes local JSONL. Dashboard samples automatically while connected, even with this panel closed.",13));
        root.Children.Add(status);
        if (preview) return;
        timer.Tick+=async (_,_)=>await Sample();
        Loaded+=async (_,_)=>{timer.Start();await Sample();};
        Closed+=(_,_)=>{
            closed=true;timer.Stop();
            try { writer?.Dispose(); } catch(IOException) { }
        };
    }

    private void Toggle()
    {
        try
        {
            if(writer != null)
            {
                var done=writer;
                writer=null;
                record.Content="Record session";
                done.Dispose();
                status.Text="Saved   •   "+saved;
                return;
            }
            Directory.CreateDirectory(folder);
            saved=$"Resources-{DateTime.UtcNow:yyyyMMdd-HHmmss}-{Guid.NewGuid().ToString("N")[..6]}.jsonl";
            writer=new StreamWriter(new FileStream(Path.Combine(folder,saved),FileMode.CreateNew,FileAccess.Write,FileShare.Read)){AutoFlush=true};
            if(history.Count>0) writer.WriteLine(history.Last().Line());
            record.Content="Stop recording";
            status.Text="Recording   •   "+saved;
            return;
        }
        catch(Exception e)
        {
            try { writer?.Dispose(); } catch(IOException) { }
            writer=null;
            record.Content="Record session";
            status.Text=e.Message;
        }
    }

    internal async void StartDocked(){timer.Start();await Sample();}
    private async Task Sample()
    {
        if(busy || closed || (writer==null && owner.Docking && !owner.Selected(this)))return;
        busy=true;
        try
        {
            var f=await owner.ReadResources();
            if(closed)return;
            ShowFrame(f);
            writer?.WriteLine(f.Line());
        }
        catch(Exception e)
        {
            timing.Text="Sample interrupted";
            if (writer!=null) Toggle();
            status.Text=e.Message;
        }
        finally {busy=false;}
    }

    internal static void Verify(Board board, Action<Window,string,Size> render)
    {
        var view=new ResourceWindow(board,true);
        var when=DateTimeOffset.UnixEpoch.AddHours(12);
        for(int n=0;n<30;n++)
        {
            var clients=Enumerable.Range(1,6).Select(i=>new ResourceClient(i,i==n/5+1?"Focused":"Background",
                1920+i*26+(i==n/5+1?80:0),3980+i*44,i==n/5+1?4.3:1.2,580+14*i,26,3,1900)).ToArray();
            var frame=new ResourceFrame(when.AddSeconds(n*2),98304,43420,85040,163840,9860,340,12,0,152,clients);
            if(JsonSerializer.Deserialize<ResourceFrame>(frame.Line())?.Clients.Length!=6)throw new InvalidDataException("Resource report");
            view.ShowFrame(frame);
        }
        render(view,"resources",new Size(1044,700));
        view.Close();
    }

    private void Row(string[] fields, bool header=false, bool focused=false)
    {
        var grid=new Grid { Height=header?32:37, Background=focused?Board.ColorOf("#164046"):
            table.Children.Count%2==1?Board.ColorOf("#111C2B"):Brushes.Transparent };
        for(int i=0;i<fields.Length;i++)
        {
            grid.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(i==1?1.45:1,GridUnitType.Star)});
            var cell=Label(fields[i],header?12:14,header?Brushes.LightSteelBlue:focused?Brushes.Turquoise:Brushes.White);
            cell.TextWrapping=TextWrapping.NoWrap;
            cell.TextAlignment=i>1?TextAlignment.Right:TextAlignment.Left;
            Grid.SetColumn(cell,i);grid.Children.Add(cell);
        }
        table.Children.Add(grid);
    }

    internal void ShowFrame(ResourceFrame f)
    {
        history.Enqueue(f);
        while(history.Count>450 || f.Utc-history.Peek().Utc>TimeSpan.FromMinutes(15))history.Dequeue();
        static string Gi(double? n) => n.HasValue?$"{n/1024:F1}":"—";
        static string Num(double? n) => n?.ToString("N0")??"—";
        timing.Text=$"{f.Clients.Length} clients   /   {f.Utc:HH:mm:ss} UTC   /   2 second samples   /   Commander {f.Commander:N0} MiB";
        values[0].Text=$"{Gi(f.Available)} / {Gi(f.Ram)} GiB";
        values[1].Text=$"{Gi(f.Commit)} / {Gi(f.Limit)} GiB";
        values[2].Text=f.Video==null?"Unavailable":Gi(f.Video)+" GiB";
        values[3].Text=Gi(f.Clients.Sum(c=>c.Resident))+" GiB";
        table.Children.Clear();
        Row(["CLIENT","WINDOW","CPU %","RAM MiB","PRIVATE¹","GPU MiB","FAULTS/s","FOCUS²","BKGD²"],true);
        foreach(var c in f.Clients)
        {
            var samples=history.SelectMany(x=>x.Clients).Where(x=>x.Slot==c.Slot).ToArray();
            string Mean(string state)=>Num(samples.Where(x=>x.State==state).Average(x=>(double?)x.Resident));
            Row([$"#{c.Slot:00}",c.State,c.Cpu?.ToString("F2")??"—",Num(c.Resident),Num(c.Private),Num(c.Video),
                Num(c.Faults),Mean("Focused"),Mean("Background")],focused:c.State=="Focused");
        }
        if(f.Clients.Length==0)table.Children.Add(Label("Waiting for EVE clients…",15));
        detail.Text=$"System pages/s    {Num(f.PagesIn)} in   /   {Num(f.PagesOut)} out       •       Shared GPU    {Num(f.Shared)} MiB       •       EVE private commit    {Gi(f.Clients.Sum(c=>c.Private))} GiB\n"+
            "¹ Private committed memory in MiB.    ² Mean working set in MiB for this client while focused or in the background.";
    }
}
