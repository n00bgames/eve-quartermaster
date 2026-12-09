from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class SurveyPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=1_000_000)
    scope: Literal["personal", "shared"] = "personal"
    observed_on: date
    notes: str = Field(default="", max_length=500)


class ClearSurvey(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["personal", "shared"] = "personal"
    revision: int = Field(ge=0)
