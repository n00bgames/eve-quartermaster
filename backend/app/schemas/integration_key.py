from typing import Literal, get_args
from pydantic import BaseModel, ConfigDict, Field, field_validator

Scope = Literal['intel:resolve', 'intel:read', 'intel:refresh', 'market:read', 'navigation:route', 'navigation:jump', 'navigation:keepstar', 'navigation:intel', 'scans:dscan', 'scans:local', 'sde:read', 'pi:read', 'pi:resources', 'pi:resources:public', 'skills:read']
Kind = Literal['character', 'corporation', 'alliance', 'system']


class CreateKey(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=80)
    scopes: list[Scope] = Field(min_length=1, max_length=len(get_args(Scope)))
    expires_in_days: int = Field(default=90, ge=1, le=365, strict=True)
    requests_per_minute: int = Field(default=20, ge=1, le=60, strict=True)
    heavy_per_hour: int = Field(default=6, ge=1, le=120, strict=True)

    @field_validator('name')
    @classmethod
    def clean_name(cls, value):
        value = value.strip()
        if not value or any(ord(c) < 32 for c in value):
            raise ValueError('Use a nonempty label without control characters')
        return value

    @field_validator('scopes')
    @classmethod
    def unique_scopes(cls, value):
        if len(set(value)) != len(value):
            raise ValueError('Select each scope once')
        return value


class ResolveName(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=255)
    kind: Literal['any', 'character', 'corporation', 'alliance', 'system'] = 'any'


class RefreshTarget(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Kind
    eve_id: int = Field(gt=0, le=2147483647, strict=True)
