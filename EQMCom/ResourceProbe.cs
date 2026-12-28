using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Threading;

namespace EQMCom;

internal record ResourceClient(int Slot, string State, double Resident, double Private, double? Cpu,
    double? Video, double? Shared, double? Faults, double? PrivateResident);

internal record ResourceFrame(DateTimeOffset Utc, double Ram, double Available, double Commit, double Limit,
    double? Video, double? Shared, double? PagesIn, double? PagesOut, double Commander, ResourceClient[] Clients)
{
    public string Schema => "eqmcom.resources.v1";
    internal string Line() => JsonSerializer.Serialize(this);
}

// Query Windows accounting only. Reports contain session-local numbers, never window titles or PIDs.
internal sealed class ResourceProbe : IDisposable
{
    [DllImport("user32.dll")] private static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr handle, out int id);
    [DllImport("user32.dll")] private static extern bool IsIconic(IntPtr handle);
    [DllImport("psapi.dll")] private static extern bool GetPerformanceInfo(out Performance info, int size);
    [StructLayout(LayoutKind.Sequential)]
    private struct Performance
    {
        public uint Size;
        public nuint Commit, Limit, Peak, Total, Available, Cache, Kernel, Paged, Nonpaged, PageSize;
        public uint Handles, Processes, Threads;
    }

    private readonly Dictionary<(int, long), int> slots = new();
    private readonly Dictionary<int,(double Time, double Cpu, long? Faults)> last = new();
    private readonly Stopwatch clock = Stopwatch.StartNew();
    private PerformanceCounter? input, output;
    private bool paging = true;
    private static double MiB(double bytes) => Math.Round(bytes / 1048576, 2);
    private static InstanceDataCollectionCollection? Read(string category)
    {
        try { return new PerformanceCounterCategory(category).ReadCategory(); }
        catch (Exception e) when (e is UnauthorizedAccessException or InvalidOperationException or System.ComponentModel.Win32Exception) { return null; }
    }
    private static double? Sum(InstanceDataCollectionCollection? data, string name, string prefix="")
    {
        if (data == null || !data.Contains(name)) return null;
        var values = data[name].Values.Cast<InstanceData>().Where(x=>x.InstanceName.StartsWith(prefix,StringComparison.OrdinalIgnoreCase))
            .Select(x=>x.RawValue).ToArray();
        return values.Length == 0 ? null : MiB(values.Sum());
    }

    internal ResourceFrame Sample()
    {
        if (!GetPerformanceInfo(out var info,Marshal.SizeOf<Performance>())) throw new IOException("Windows memory accounting unavailable.");
        double Memory(nuint pages) => MiB((double)pages * info.PageSize);
        var utc = DateTimeOffset.UtcNow;
        GetWindowThreadProcessId(GetForegroundWindow(),out int focused);
        var adapter = Read("GPU Adapter Memory");
        var gpu = Read("GPU Process Memory");
        var perf = Read("Process");
        double? pagesIn = null, pagesOut = null;
        if (paging)
        {
            try
            {
                bool warm = input != null;
                input ??= new("Memory","Pages Input/sec",true);
                output ??= new("Memory","Pages Output/sec",true);
                var a = input.NextValue();
                var b = output.NextValue();
                if (warm) { pagesIn = Math.Round(a,1); pagesOut = Math.Round(b,1); }
            }
            catch (Exception e) when (e is UnauthorizedAccessException or InvalidOperationException or System.ComponentModel.Win32Exception) { paging=false; }
        }
        double commander = 0;
        var clients = new List<ResourceClient>();
        var commanderName = typeof(ResourceClient).Assembly.GetName().Name!;
        foreach (var process in Process.GetProcessesByName("exefile")
            .Concat(Process.GetProcessesByName(commanderName)).OrderBy(p=>p.Id))
        {
            using (process)
            try
            {
                if (!process.ProcessName.Equals("exefile",StringComparison.OrdinalIgnoreCase))
                {
                    commander += MiB(process.WorkingSet64);
                    continue;
                }
                int pid = process.Id;
                var key = (pid,process.StartTime.Ticks);
                if (!slots.TryGetValue(key,out int slot)) slots[key] = slot = slots.Count+1;
                var window = process.MainWindowHandle;
                var state = pid == focused ? "Focused" : window == IntPtr.Zero ? "Unknown" :
                    IsIconic(window) ? "Minimized" : "Background";
                string? instance = perf?["ID Process"]?.Values.Cast<InstanceData>().FirstOrDefault(d=>d.RawValue == pid)?.InstanceName;
                long? Counter(string name) => instance == null ? null : perf?[name]?[instance]?.RawValue;
                long? faults = Counter("Page Faults/sec");
                long? privateResident = Counter("Working Set - Private");
                double now = clock.Elapsed.TotalSeconds, cpuTime = process.TotalProcessorTime.TotalSeconds;
                double? cpu = null, rate = null;
                if (last.TryGetValue(slot,out var prev) && now > prev.Time)
                {
                    cpu = Math.Round(100*(cpuTime-prev.Cpu)/(now-prev.Time)/Environment.ProcessorCount,2);
                    if (faults >= prev.Faults) rate = Math.Round((faults.Value-prev.Faults!.Value)/(now-prev.Time),1);
                }
                last[slot] = (now,cpuTime,faults);
                clients.Add(new(slot,state,MiB(process.WorkingSet64),MiB(process.PrivateMemorySize64),cpu,
                    Sum(gpu,"Dedicated Usage",$"pid_{pid}_"), Sum(gpu,"Shared Usage",$"pid_{pid}_"),rate,
                    privateResident.HasValue ? MiB(privateResident.Value) : null));
            }
            catch (Exception e) when (e is InvalidOperationException or System.ComponentModel.Win32Exception) { /* exited during sample */ }
        }
        return new(utc, Memory(info.Total), Memory(info.Available),Memory(info.Commit),Memory(info.Limit),
            Sum(adapter,"Dedicated Usage"),Sum(adapter,"Shared Usage"),pagesIn,pagesOut,Math.Round(commander,2),
            clients.OrderBy(c=>c.Slot).ToArray());
    }

    internal static int Capture(string[] args)
    {
        if (args.Length != 2 || !int.TryParse(args[1],out int seconds) || seconds < 2 || seconds > 86400) return 2;
        try
        {
            using var probe = new ResourceProbe();
            using var file = new StreamWriter(new FileStream(args[0],FileMode.CreateNew,FileAccess.Write,FileShare.Read)) {AutoFlush=true};
            var elapsed = Stopwatch.StartNew();
            for (int t=0; t<seconds; t+=2)
            {
                if (File.Exists(args[0]+".stop")) break;
                file.WriteLine(probe.Sample().Line());
                int delay = t*1000+2000-(int)elapsed.ElapsedMilliseconds;
                if (delay > 0) Thread.Sleep(delay);
                else t = (int)elapsed.Elapsed.TotalSeconds;
            }
            return 0;
        }
        catch(Exception e) {Console.Error.WriteLine(e.Message); return 1;}
    }
    public void Dispose() { input?.Dispose(); output?.Dispose(); }
}
