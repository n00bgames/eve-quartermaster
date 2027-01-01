using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace EQMCom;

partial class Board
{
    // Keep each controller alive, but host its controls in the same presentation
    // source. Collapsed panels still receive log events and dispatcher timers.
    private readonly Dictionary<Window,(FrameworkElement Page,Button Tab)> panels=new();
    private Grid? deck;
    private WrapPanel? tabs;
    private FrameworkElement? homePage;
    private Button? homeTab,closeTab;
    private Window? selectedTool;
    internal bool Docking => deck!=null;
    internal bool Selected(Window window) => selectedTool==window && IsVisible && WindowState!=WindowState.Minimized;

    private Button ToolButton(string text,Action action)
    {
        var button=new Button {Content=text,Padding=new Thickness(10,6,10,6),FontSize=13,Margin=new Thickness(0,2,5,2)};
        button.Click+=(_,_)=>action();
        return button;
    }

    internal void SetupDrawer()
    {
        if(deck!=null)return;
        homePage=(FrameworkElement)Content;
        Content=null;
        var root=new DockPanel();
        var top=new DockPanel {Background=ColorOf("#111E2D"),LastChildFill=true};
        DockPanel.SetDock(top,Dock.Top);
        root.Children.Add(top);
        var choices=new StackPanel {Background=ColorOf("#142437"),Width=224,VerticalAlignment=VerticalAlignment.Top,
            HorizontalAlignment=HorizontalAlignment.Left,Visibility=Visibility.Collapsed};
        var drawer=new Border {Background=new SolidColorBrush(Color.FromArgb(80,0,0,0)),Child=choices,Visibility=Visibility.Collapsed};
        var menu=ToolButton("☰  Tools",()=>drawer.Visibility=choices.Visibility=drawer.IsVisible?Visibility.Collapsed:Visibility.Visible);
        menu.Margin=new Thickness(12,6,8,6);
        top.Children.Add(menu);
        closeTab=ToolButton("Close panel",()=>selectedTool?.Close());
        closeTab.Margin=new Thickness(6,6,12,6);
        DockPanel.SetDock(closeTab,Dock.Right);
        top.Children.Add(closeTab);
        tabs=new WrapPanel {VerticalAlignment=VerticalAlignment.Center};
        homeTab=ToolButton("Board",ShowHome);
        tabs.Children.Add(homeTab);
        top.Children.Add(tabs);
        deck=new Grid {ClipToBounds=true};
        root.Children.Add(deck);
        deck.Children.Add(homePage);
        deck.Children.Add(drawer);
        Panel.SetZIndex(drawer,5);
        drawer.MouseLeftButtonDown+=(_,_)=>drawer.Visibility=Visibility.Collapsed;
        void Add(string title, Action open)
        {
            var button=ToolButton(title,()=>{drawer.Visibility=Visibility.Collapsed;open();});
            button.Margin=new Thickness(8,4,8,4);
            button.HorizontalContentAlignment=HorizontalAlignment.Left;
            button.Padding=new Thickness(14,10,14,10);
            choices.Children.Add(button);
        }
        Add("Combat  /  Recorder 1",()=>OpenCombat(this,new()));
        Add("Hauling  /  Recorder 2",()=>OpenHauler(this,new()));
        Add("Moon mining",()=>OpenMoon(this,new()));
        Add("Client resources",()=>ShowResources(this,new()));
        Add("EQM dashboard",()=>OpenDashboard(this,new()));
        PreviewKeyDown+=(_,e)=>{
            if(e.Key==System.Windows.Input.Key.Escape && drawer.IsVisible)
            {drawer.Visibility=Visibility.Collapsed;e.Handled=true;}
        };
        Content=root;
        ShowHome();
    }

    internal void ShowHome() => SelectTool(null);
    private void SelectTool(Window? window)
    {
        if(deck==null)return;
        selectedTool=window;
        void Highlight(Button button,bool active)
        {
            if(active){button.Background=Brushes.Turquoise;button.Foreground=Brushes.Black;}
            else{button.ClearValue(BackgroundProperty);button.ClearValue(ForegroundProperty);}
        }
        homePage!.Visibility=window==null?Visibility.Visible:Visibility.Collapsed;
        Highlight(homeTab!,window==null);
        closeTab!.Visibility=window==null?Visibility.Collapsed:Visibility.Visible;
        foreach(var (key,item) in panels)
        {
            item.Page.Visibility=window==key?Visibility.Visible:Visibility.Collapsed;
            Highlight(item.Tab,key==window);
        }
    }

    internal bool DockTool(Window window,string name,Action? onFirst=null,bool scroll=false)
    {
        if(deck==null)return false;
        if(panels.ContainsKey(window)){SelectTool(window);return true;}
        var child=(FrameworkElement)window.Content;
        window.Content=null;
        var host=new ContentControl {
            Content=child, FontFamily=window.FontFamily, FontSize=window.FontSize,
            Foreground=window.Foreground, Background=window.Background, Resources=window.Resources,
            HorizontalContentAlignment=HorizontalAlignment.Stretch, VerticalContentAlignment=VerticalAlignment.Stretch
        };
        FrameworkElement page=host;
        if(scroll){
            host.MinHeight=window.MinHeight;
            page=new ScrollViewer {Content=host, VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
        }
        var tab=ToolButton(name,()=>SelectTool(window));
        tabs!.Children.Add(tab);
        panels.Add(window,(page,tab));
        deck.Children.Add(page);
        window.Closed+=(_,_)=>{
            if(selectedTool==window)ShowHome();
            panels.Remove(window);
            tabs.Children.Remove(tab);
            deck.Children.Remove(page);
        };
        SelectTool(window);
        onFirst?.Invoke();
        return true;
    }

    // The visible resource panel and the dashboard share one probe and slot map.
    private ResourceProbe? sharedProbe;
    private Task<ResourceFrame>? reading;
    private long sampledAt;
    internal Task<ResourceFrame> ReadResources()
    {
        if(reading!=null && (!reading.IsCompleted ||
            (reading.IsCompletedSuccessfully && Environment.TickCount64-sampledAt<1500)))return reading;
        sharedProbe??=new ResourceProbe();
        sampledAt=Environment.TickCount64;
        return reading=Task.Run(sharedProbe.Sample);
    }
    private void ReleaseProbe()
    {
        if(sharedProbe is not {} probe)return;
        if(reading?.IsCompleted==false) _=reading.ContinueWith(_=>probe.Dispose());
        else probe.Dispose();
    }
}
