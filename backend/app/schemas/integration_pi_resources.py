from typing import Literal
from pydantic import BaseModel


class Density(BaseModel):
    value: float
    source: Literal['community', 'personal', 'shared']
    observed_on: str | None = None
    notes: str = ''


class Measured(BaseModel):
    index: float
    samples: int


class ResourceCell(BaseModel):
    density: Density | None
    measured: Measured | None


class Resource(BaseModel):
    key: str
    name: str
    type_id: int | None


class Selection(BaseModel):
    metric: Literal['density', 'measured']
    value: float | None
    unit: Literal['percent', 'yield_index']
    source: str | None
    observed_on: str | None
    samples: int | None


class ReportedSize(BaseModel):
    value: float
    basis: str
    source: str
    observed_on: str | None
    notes: str = ''


class Planet(BaseModel):
    planet_id: int
    name: str
    number: int | None
    planet_type: str
    type_id: int
    system_id: int
    system: str
    security: float | None
    constellation: str | None
    region_id: int | None
    region: str | None
    radius_km: float | None
    diameter_km: float | None
    resources: list[str]
    cells: dict[str, ResourceCell]
    reported_size: ReportedSize | None
    reported_size_km: float | None
    jumps: int | None
    provider_fetched_at: float | None
    provider_stale: bool
    personal_override: bool
    shared_override: bool
    selected: Selection | None
    rank: int | None


class Origin(BaseModel):
    system_id: int
    name: str


class Filters(BaseModel):
    q: str
    center: str
    jumps: int
    resource: str
    metric: Literal['density', 'measured']
    exact: bool
    security: Literal['high', 'low', 'null', 'no_null'] | None = None


class Provider(BaseModel):
    url: str
    observation_dates_available: bool
    fetched_at: float | None = None
    next_refresh_at: float = 0
    refreshing: bool = False
    stale: bool = True
    error: str | None = None
    summary: dict | None = None


class PiResources(BaseModel):
    schema_version: Literal['eqm.integration-pi-resources.v1']
    private: bool
    data_scope: Literal['owner_surveys', 'public_community']
    origin: Origin | None
    filters: Filters
    resource: Resource | None
    resources: list[Resource]
    planets: list[Planet]
    total: int
    count: int
    limit: int
    offset: int
    catalog_planets: int
    regions: list[str]
    known_count: int | None
    unknown_count: int | None
    provider: Provider
    note: str
