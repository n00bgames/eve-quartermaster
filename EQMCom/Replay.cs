using System;
using System.Collections.Generic;
using System.Linq;

namespace EQMCom;

enum Signal { Pulse, Hit, Closed, Reopened }
enum State { Monitoring, Attention, Critical, Unknown }
record Sample(int Second, int Slot, Signal Kind, int Dealt = 0, int Received = 0);
record Alert(int Second, Pilot Pilot, State State, string Reason)
{
    public string Words => $"{Pilot.SpokenName}, {Reason.ToLowerInvariant()}.";
    public bool Active => Pilot.Latest == this && State == Pilot.State;
}

sealed class Pilot(int slot, string name)
{
    public readonly int Slot = slot;
    public string Name { get; internal set; } = name;
    public string SpokenName { get; internal set; } = name;
    public bool Muted;
    public int LastSeen { get; private set; }
    public State State { get; private set; }
    public Alert? Latest { get; private set; }
    public int Hits { get; private set; }
    public long Dealt { get; private set; }
    public long Received { get; private set; }
    public int CoveredSeconds { get; private set; }
    public double? Dps => CoveredSeconds == 0 ? null : (double)Dealt / CoveredSeconds;
    private int lastHit = -100;

    public Alert? Apply(Sample sample)
    {
        int now = sample.Second;
        if (sample.Kind == Signal.Closed)
        {
            Hits = 0;
            return Change(now, State.Unknown, "Log feed lost");
        }
        if (State == State.Unknown && sample.Kind != Signal.Reopened) return null;
        if (sample.Kind != Signal.Reopened)
        {
            CoveredSeconds++;
            Dealt += sample.Dealt;
            Received += sample.Received;
        }
        LastSeen = now;
        if (sample.Kind == Signal.Hit)
        {
            Hits = now - lastHit <= 4 ? Hits + 1 : 1;
            lastHit = now;
            return Hits >= 3 ? Change(now, State.Critical, "Repeated hits")
                             : Change(now, State.Attention, "Incoming damage");
        }
        if (sample.Kind == Signal.Reopened) return Change(now, State.Monitoring, "Feed restored");
        if (Hits > 0 && now - lastHit >= 9)
        {
            Hits = 0;
            return Change(now, State.Monitoring, "Warning expired");
        }
        return null;
    }

    private Alert? Change(int now, State state, string reason)
    {
        if (State == state) return null;
        State = state;
        return Latest = new Alert(now, this, state, reason);
    }
}

sealed class Replay
{
    public const int Duration = 30;
    public int Second { get; private set; }
    public readonly Pilot[] Pilots;
    public readonly List<Alert> Timeline = new();
    internal static readonly string[] Callsigns = {
        "Kestrel Three", "Orchid Two", "Atlas One", "Vega Four", "Luna Five",
        "Echo Six", "Nova Seven", "Cobalt Eight", "Hawk Nine", "Delta Ten",
        "Falcon Eleven", "Iris Twelve", "Jade Thirteen", "Sol Fourteen", "Pike Fifteen",
        "Ruby Sixteen", "Storm Seventeen", "Titan Eighteen", "Wren Nineteen", "Zenith Twenty"
    };

    public Replay(int count)
    {
        if (count is not (2 or 3 or 20)) throw new ArgumentOutOfRangeException(nameof(count));
        Pilots = Callsigns.Take(count).Select((name, i) => new Pilot(i, name)).ToArray();
    }

    // An explicit source closure is different from an uneventful log.
    private static Signal Scenario(int slot, int t) => (slot, t) switch
    {
        (0, 3 or 5 or 6 or 7 or 8) => Signal.Hit,
        (1, 11) => Signal.Closed,
        (1, 23) => Signal.Reopened,
        (4 or 9 or 15 or 19, 8 or 9 or 10 or 11) => Signal.Hit,
        (6 or 13, 15) => Signal.Closed,
        (6 or 13, 25) => Signal.Reopened,
        _ => Signal.Pulse
    };

    public void Advance(int to)
    {
        while (Second < Math.Min(to, Duration))
        {
            Second++;
            foreach (var pilot in Pilots)
            {
                var kind = Scenario(pilot.Slot, Second);
                int damage = Second % 3 == 0 && Second <= 24 ? 1200 + pilot.Slot * 180 : 0;
                var item = pilot.Apply(new Sample(Second, pilot.Slot, kind, damage, kind == Signal.Hit ? 350 : 0));
                if (item != null) Timeline.Add(item);
            }
        }
    }
}

sealed class VoiceQueue
{
    private readonly List<Alert> pending = new();
    public void Clear() => pending.Clear();
    public void Add(Alert item)
    {
        pending.RemoveAll(a => a.Pilot == item.Pilot);
        if (!item.Pilot.Muted && item.State != State.Monitoring) pending.Add(item);
    }
    public Alert? Take(int now, bool busy)
    {
        pending.RemoveAll(a => !a.Active || a.Pilot.Muted || now - a.Second > 7);
        var next = pending.OrderByDescending(a => a.State == State.Critical).FirstOrDefault();
        if (next == null || (busy && next.State != State.Critical)) return null;
        pending.Remove(next);
        return next;
    }
}
