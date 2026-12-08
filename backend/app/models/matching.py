from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.firestore import DocumentId, Match
from app.models.reporting import Category, Level

Attribute = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Attributes = Annotated[list[Attribute], Field(max_length=10)]


class ItemAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Attribute | None
    subtype: Attribute | None
    main_colour: Attribute | None
    secondary_colours: Attributes
    brand: Attribute | None
    visible_text: Attributes
    shape: Attribute | None
    material: Attribute | None
    approximate_size: Attribute | None
    distinctive_features: Attributes
    accessories: Attributes
    markings: Attributes
    uncertainty: Attributes
    missing_information: Attributes


class ReportAnalysis(BaseModel):
    attributes: ItemAnalysis
    image_used: bool


class MatchRanking(BaseModel):
    score: Annotated[float, Field(ge=0, le=1)]
    matching_attributes: list[str]
    conflicting_attributes: list[str]
    explanation: str
    confidence: Literal["low", "medium", "high"]
    visual_comparison: bool


class StoredMatch(Match, MatchRanking):
    candidate_report_id: DocumentId


class CandidatePreview(BaseModel):
    kind: Literal["lost", "found"]
    category: Category
    station_id: Literal["ameerpet"]
    level: Level
    owned: bool


class MatchView(MatchRanking):
    id: DocumentId
    report_id: DocumentId
    candidate_report_id: DocumentId
    report_title: str
    candidate: CandidatePreview


class MatchAnalysisResult(BaseModel):
    analysis: ReportAnalysis
    matches: list[MatchView]
