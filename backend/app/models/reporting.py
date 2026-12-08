from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, field_validator, model_validator

from app.models.firestore import OwnedDocument

STATION_ID = "ameerpet"
STATION_NAME = "Ameerpet Metro Station"

Level = Literal["concourse", "platform", "entrance"]
Zone = Literal["ticketing", "gates", "waiting-area", "platforms", "stairs", "escalators"]

LEVEL_ZONES: dict[Level, tuple[Zone, ...]] = {
    "concourse": ("ticketing", "gates", "waiting-area", "stairs", "escalators"),
    "platform": ("waiting-area", "platforms", "stairs", "escalators"),
    "entrance": ("gates", "stairs", "escalators"),
}
ZONE_NAMES: dict[Zone, str] = {
    "ticketing": "Ticketing",
    "gates": "Gates",
    "waiting-area": "Waiting area",
    "platforms": "Platforms",
    "stairs": "Stairs",
    "escalators": "Escalators",
}

Category = Literal["electronics", "bags", "documents", "keys", "clothing", "accessories", "other"]
CATEGORY_NAMES: dict[Category, str] = {
    "electronics": "Electronics",
    "bags": "Bags and luggage",
    "documents": "Documents and cards",
    "keys": "Keys",
    "clothing": "Clothing",
    "accessories": "Accessories",
    "other": "Other",
}

Status = Literal["open", "resolved"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid")

    station_id: Literal["ameerpet"]
    level: Level
    zone: Zone

    @model_validator(mode="after")
    def validate_zone(self) -> Self:
        if self.zone not in LEVEL_ZONES[self.level]:
            raise ValueError("Choose a zone that belongs to the selected level.")
        return self


class ReportFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["lost", "found"]
    title: Title
    category: Category
    colour: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
    brand: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ""
    distinctive_features: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    occurred_at: AwareDatetime
    location: Location

    @field_validator("occurred_at")
    @classmethod
    def normalize_occurrence(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class ReportCreate(ReportFields):
    @field_validator("occurred_at")
    @classmethod
    def reject_future_occurrence(cls, value: datetime) -> datetime:
        if value > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("Choose a date and time in the past.")
        return value


class ReportSummary(BaseModel):
    id: str
    kind: Literal["lost", "found"]
    title: Title
    category: Category
    location: Location
    created_at: AwareDatetime
    status: Status
    has_photo: bool


class ReportDetail(ReportFields, ReportSummary):
    updated_at: AwareDatetime


class StoredReport(ReportDetail, OwnedDocument):
    submission_hash: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class ReportPage(BaseModel):
    items: list[ReportSummary]
    next_cursor: str | None


class ReportStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status


class Option(BaseModel):
    id: str
    label: str


class LevelOption(Option):
    zones: list[Option]


class ReportingOptions(BaseModel):
    station: Option
    levels: list[LevelOption]
    categories: list[Option]
    photo_upload_enabled: bool
    max_photo_bytes: int
