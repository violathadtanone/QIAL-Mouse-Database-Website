from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=64)
    history: list[ChatTurn] = Field(default_factory=list, max_length=8)


class ImageRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    image_id: str
    animal_id: str | None = None
    img_source: str
    thumbnail_l: str | None = None
    thumbnail_f: str | None = None
    thumbnail_r: str | None = None
    image_type: str
    label: str
    vivo_status: str
    file_type: str
    label_image: str | None = None
    precomputed: bool
    study_id: str | None = None


class AnimalCard(BaseModel):
    animal_id: str
    genotype: str | None = None
    sex: str | None = None
    diet: str | None = None
    lifestyle: str | None = None
    studies: list[dict[str, Any]] = Field(default_factory=list)
    measurement_counts: dict[str, int] = Field(default_factory=dict)
    mri_status: Literal[
        "selected_collection",
        "outside_selected_collection",
        "not_recorded",
        "preview_metadata_unavailable",
    ] = "not_recorded"
    selected_mri: list[ImageRecord] = Field(default_factory=list)
    related_images: list[ImageRecord] = Field(default_factory=list)
    source_id: str


class TableResult(BaseModel):
    table: str
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int | None = None
    truncated: bool = False
    note: str | None = None


class SourceReference(BaseModel):
    kind: Literal["neo4j", "supabase", "analysis_artifact", "document"]
    source_id: str
    label: str


class ChatResponse(BaseModel):
    answer: str
    conversation_id: str
    active_filters: dict[str, Any] = Field(default_factory=dict)
    animal_cards: list[AnimalCard] = Field(default_factory=list)
    table_results: list[TableResult] = Field(default_factory=list)
    sources: list[SourceReference] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
