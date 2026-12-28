using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using Microsoft.Win32;

namespace EQMCom;

// Speak pilot names as plain text in fixed templates.
sealed class Commander : IDisposable
{
    private dynamic? voice;
    private readonly VoiceQueue queue = new();
    private Alert? current;
    public bool Available => voice != null;
    public readonly List<string> Names = new();
    private readonly List<object> tokens = new();
    public int Selected { get; private set; }
    public bool Muted { get; private set; }
    public bool Routed { get; private set; } = true;
    public sealed record Output(string Id, string Name, object? Token)
    {
        public override string ToString() => Name;
    }
    public List<Output> Outputs()
    {
        var list = new List<Output> { new("", "Windows default", null) };
        if (!Available) return list;
        try
        {
            dynamic outputs = voice!.GetAudioOutputs();
            for (int i = 0; i < outputs.Count; i++)
            {
                dynamic device = outputs.Item(i);
                list.Add(new Output(device.Id, device.GetDescription(), device));
            }
        }
        catch (COMException) { }
        return list;
    }

    public bool SetOutput(Output? device)
    {
        Stop();
        Routed = false;
        if (!Available || device == null) return false;
        try
        {
            if (device.Token == null) voice!.AudioOutput = null;
            else voice!.AudioOutput = (dynamic)device.Token;
            Routed = device.Token == null || (string)voice.AudioOutput.Id == device.Id;
        }
        catch (COMException) { }
        return Routed;
    }

    public Commander()
    {
        Try(() =>
        {
            voice = Activator.CreateInstance(Type.GetTypeFromProgID("SAPI.SpVoice", true)!)!;
            const string keys = @"SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens";
            using var oneCore = Registry.LocalMachine.OpenSubKey(keys);
            foreach (string key in oneCore?.GetSubKeyNames() ?? [])
            {
                if (!key.Contains("enAU", StringComparison.OrdinalIgnoreCase)) continue;
                try
                {
                    dynamic token = Activator.CreateInstance(Type.GetTypeFromProgID("SAPI.SpObjectToken", true)!)!;
                    token.SetId($@"HKEY_LOCAL_MACHINE\{keys}\{key}", "", false);
                    string description = token.GetDescription();
                    if (token.GetAttribute("Gender") != "Female") continue;
                    voice.Voice = token;
                    tokens.Add(token);
                    Names.Add(description.Split(" - ")[0].Replace("Microsoft ", "") + " (AU)");
                }
                catch (COMException) { /* A language pack may still be installing. */ }
            }
            dynamic voices = voice.GetVoices();
            for (int i = 0; i < voices.Count; i++)
            {
                dynamic token = voices.Item(i);
                string description = token.GetDescription();
                tokens.Add(token);
                Names.Add(description.Split(" - ")[0].Replace("Microsoft ", "").Replace(" Desktop", ""));
            }
            if (Names.Count == 0) { Dispose(); return; }
            int preferred = Names.FindIndex(n => n.Contains("Catherine") || n.EndsWith("(AU)"));
            if (preferred < 0) preferred = Names.FindIndex(n => n.Contains("Zira"));
            Selected = Math.Max(0, preferred);
            voice.Voice = (dynamic)tokens[Selected];
        });
    }

    public void Configure(int index, int rate, int volume)
    {
        if (!Available || index < 0) return;
        Try(() =>
        {
            if (Selected != index)
            {
                voice!.Voice = (dynamic)tokens[index];
                Selected = index;
            }
            voice!.Rate = rate;
            voice.Volume = volume;
        });
    }

    public void Stop()
    {
        current = null;
        queue.Clear();
        if (Available) Try(() => voice!.Speak("", 3));
    }
    public void Silence(bool muted)
    {
        Muted = muted;
        if (muted) Stop();
    }
    public void MutePilot(Pilot pilot)
    {
        pilot.Muted = !pilot.Muted;
        if (current?.Pilot == pilot && pilot.Muted) CancelPhrase();
    }

    private void CancelPhrase()
    {
        current = null;
        if (Available) Try(() => voice!.Speak("", 3));
    }
    internal void WarnLaser(string name)
    {
        if (Available && Routed && !Muted && Finished())
            Try(() => voice!.Speak($"{name}, check your lasers.", 17));
    }
    public void Preview(string callsign)
    {
        if (Available && Routed && !Muted && (current == null || Finished()))
            Try(() => voice!.Speak($"Commander ready. {callsign}, repeated hits.", 19));
    }
    public void Repeat(Alert item)
    {
        if (!Available || !Routed || Muted || !item.Active || item.Pilot.Muted) return;
        if (current?.State == State.Critical && item.State != State.Critical && !Finished()) return;
        current = item;
        Try(() => voice!.Speak(item.Words, 19));
    }
    private bool Finished()
    {
        bool done = false;
        Try(() => done = voice!.WaitUntilDone(0));
        return done;
    }
    internal int TestToMemory(Alert? item)
    {
        if (!Available) return 0;
        dynamic memory = Activator.CreateInstance(Type.GetTypeFromProgID("SAPI.SpMemoryStream", true)!)!;
        voice!.AudioOutputStream = memory;
        if (item == null) WarnLaser("Test Miner");
        else { Enqueue(item); Pump(item.Second); }
        if (!Available || !voice!.WaitUntilDone(10000)) return 0;
        return memory.GetData().Length;
    }
    public void Enqueue(Alert item)
    {
        if (Available && Routed && !Muted) queue.Add(item);
    }
    public void Pump(int now)
    {
        if (!Available || !Routed || Muted) return;
        Try(() =>
        {
            if (current != null && !current.Active) CancelPhrase();
            if (!Available) return;
            if ((bool)voice!.WaitUntilDone(0)) current = null;
            if (current?.State == State.Critical) return;
            var next = queue.Take(now, current != null);
            if (next == null) return;
            current = next;
            voice.Speak(next.Words, 19); // asynchronous, purge interrupted speech, plain text only
        });
    }

    private void Try(Action work)
    {
        try { work(); }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"Windows speech: {ex.GetType().Name} {ex.HResult:X8} {ex.Message}");
            Dispose();
        }
    }
    public void Dispose()
    {
        if (voice == null) return;
        try { Marshal.FinalReleaseComObject((object)voice); }
        catch (COMException) { }
        voice = null;
    }
}
