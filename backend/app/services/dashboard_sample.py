"""The wire format intentionally has no raw logs, file paths or desktop identifiers."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Data(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


Count = Annotated[int, Field(ge=0, le=10**15)]
Metric = Annotated[float, Field(ge=0, lt=10**12)]
Label = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")]


class Client(Data):
    Slot: int = Field(gt=0, le=1000000)
    State: Literal["Focused", "Background", "Minimized", "Unknown"]
    Resident: Metric
    Private: Metric
    Cpu: Metric | None
    Video: Metric | None
    Shared: Metric | None
    Faults: Metric | None
    PrivateResident: Metric | None


class Resource(Data):
    Schema: Literal["eqmcom.resources.v1"]
    Utc: str = Field(max_length=48)
    Ram: Metric
    Available: Metric
    Commit: Metric
    Limit: Metric
    Video: Metric | None
    Shared: Metric | None
    PagesIn: Metric | None
    PagesOut: Metric | None
    Commander: Metric
    Clients: list[Client] = Field(max_length=128)

    @model_validator(mode="after")
    def valid(self):
        if (not datetime.fromisoformat(self.Utc).tzinfo or not self.Ram or not self.Limit or
                self.Available > self.Ram or len({c.Slot for c in self.Clients}) != len(self.Clients)):
            raise ValueError("Invalid resource snapshot")
        return self


class Laser(Data):
    UpSeconds: Count
    DownSeconds: Count
    AllOffSeconds: Count
    CycleSeconds: int = Field(ge=1, le=600)
    Learned: bool
    UptimePercent: float | None = Field(ge=0, le=100)


class MiningRate(Data):
    VolumeM3: Metric | None
    ActiveSeconds: Count
    SessionSeconds: Count
    ActiveM3PerSecond: Metric | None
    SessionM3PerSecond: Metric | None

    @model_validator(mode="after")
    def validate_rates(self):
        for seconds, speed in ((self.ActiveSeconds, self.ActiveM3PerSecond),
                               (self.SessionSeconds, self.SessionM3PerSecond)):
            if self.VolumeM3 is None or seconds == 0:
                if speed is not None:
                    raise ValueError("Missing volume or duration")
            elif speed is None or abs(speed - self.VolumeM3 / seconds) > 0.000001:
                raise ValueError("Inconsistent mining rate")
        return self


class MiningRates(Data):
    Total: MiningRate
    ByOre: dict[Label, MiningRate] = Field(max_length=128)


class Miner(Data):
    Pilot: Label
    Role: Literal["Drones", "Lasers"]
    Units: Count
    BonusUnits: Count
    Cycles: Count | None
    Recent: int | None = Field(ge=0, le=2)
    Lasers: Laser | None
    Ores: dict[Label, Count] = Field(max_length=128)
    Warning: bool
    Rates: MiningRates | None = None

    @model_validator(mode="after")
    def valid(self):
        if (self.Role == "Drones") != (self.Lasers is None) or sum(self.Ores.values()) != self.Units:
            raise ValueError("Invalid pilot summary")
        if self.Rates is not None:
            if self.Rates.ByOre.keys() != self.Ores.keys() or any(
                r.SessionSeconds != self.Rates.Total.SessionSeconds for r in self.Rates.ByOre.values()
            ):
                raise ValueError("Inconsistent ore breakdown")
        return self


class Mining(Data):
    Running: bool
    ActiveSeconds: Count
    Pilots: list[Miner] = Field(min_length=1, max_length=12)
    Rates: MiningRates | None = None

    @model_validator(mode="after")
    def valid_ores(self):
        if self.Rates and self.Rates.ByOre.keys() != {ore for pilot in self.Pilots for ore in pilot.Ores}:
            raise ValueError("Inconsistent fleet ore breakdown")
        return self


class Travel(Data):
    Completed: Count
    Trips: Count
    Jumps: Count
    TotalSeconds: Count | None
    Last: Literal["Undock", "Jump", "Dock"] | None
    Origin: Label | None
    Destination: Label | None
    Elapsed: Count | None
    Gap: bool


class Recorder(Data):
    Slot: Literal[1, 2]
    Pilot: Label
    State: Literal["Recording", "Stopped", "Interrupted"]
    Dealt: Count
    Taken: Count
    OutgoingHits: Count
    IncomingHits: Count
    LargestOutgoing: Count | None
    LargestIncoming: Count | None
    Unclassified: Count
    CombatSeconds: Count | None
    Hauling: Travel | None


class Counter(Data):
    Label: Label
    Context: Label | None
    Value: Count | None


class Timing(Data):
    Pilot: Label
    TrackedSeconds: Count
    IdleSeconds: Count
    UnknownSeconds: Count
    LaserSeconds: Count
    IdleLaserSeconds: Count

    @model_validator(mode="after")
    def valid(self):
        if self.IdleSeconds > self.TrackedSeconds or self.IdleLaserSeconds > self.LaserSeconds:
            raise ValueError("Idle time exceeds recorded time")
        return self


class ManualReport(Data):
    ActiveSeconds: Count
    SharedPauseSeconds: Count
    UnknownSeconds: Count
    ExcludedSeconds: Count
    Pilots: list[Timing] = Field(max_length=20)


class Snapshot(Data):
    Sequence: int = Field(ge=1, le=10**9)
    Finished: bool
    Resource: Resource | None
    Mining: Mining | None
    Manual: ManualReport | None = None
    Recorders: list[Recorder] = Field(max_length=2)
    Counters: list[Counter] = Field(max_length=8)

    @field_validator("Recorders")
    @classmethod
    def distinct(cls, rows):
        if len({r.Slot for r in rows}) != len(rows):
            raise ValueError("Duplicate recorder slot")
        return rows
