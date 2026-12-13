from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.node_chunks import ChunkReference
from app.schemas.node_learning import LearningPoint

SelectionKind = Literal["explanation", "translation", "summary"]


class SelectionBuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    block_ids: list[str] = Field(min_length=1, max_length=12)
    kind: SelectionKind
    target_language: Literal["en", "vi"] = "en"
    expected_source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("block_ids")
    @classmethod
    def distinct(cls, values):
        if any(not value or len(value) > 200 for value in values) or len(set(values)) != len(values):
            raise ValueError("block_ids must be distinct, non-empty ids.")
        return values

    @model_validator(mode="after")
    def effective_options(self):
        # Only translation has a language option; others must not create another paid cache variant.
        if self.kind != "translation":
            self.target_language = "vi"
        return self


class SelectionChunk(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    text: str = Field(min_length=1)
    references: list[ChunkReference] = Field(min_length=1)


class SelectionSnapshot(BaseModel):
    """Everything needed to re-check a selection result without the tree or the chunk table."""
    model_config = ConfigDict(extra="forbid", strict=True)
    version: Literal["selection-ai-v1"]
    document_id: str
    kind: SelectionKind
    target_language: Literal["en", "vi"]
    block_ids: list[str] = Field(min_length=1, max_length=12)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=300)
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    requested_model: str
    response_model: str
    response_id: str
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    chunks: list[SelectionChunk] = Field(min_length=1)
    points: list[LearningPoint] = Field(min_length=1, max_length=8)


class SelectionRead(SelectionSnapshot):
    id: str
    created_at: datetime
    is_current: bool
    cached: bool = False


class SelectionList(BaseModel):
    document_id: str
    source_fingerprint: str
    configured: bool
    min_text_chars: int
    results: list[SelectionRead]
