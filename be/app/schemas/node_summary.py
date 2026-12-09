from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.node_chunks import ChunkReference, NodeChunkBuildRequest


class SummaryBuildRequest(NodeChunkBuildRequest):
    expected_chunk_set_id: str = Field(min_length=1, max_length=64)


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    chunk_id: str = Field(min_length=1, max_length=64)
    block_id: str = Field(min_length=1, max_length=512)
    quote: str = Field(min_length=4, max_length=400)


class SummaryPoint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(min_length=1, max_length=1200)
    evidence: list[Evidence] = Field(min_length=1, max_length=4)

    @field_validator("text")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Summary point must contain text.")
        return value


class SummaryDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    points: list[SummaryPoint] = Field(min_length=1, max_length=8)


class SummaryCitation(ChunkReference):
    chunk_id: str
    quote: str
    quote_block_start: int = Field(ge=0)
    quote_block_end: int = Field(ge=1)


class SavedPoint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(min_length=1, max_length=1200)
    citations: list[SummaryCitation] = Field(min_length=1, max_length=4)


class SummarySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: Literal["node-summary-v1"]
    document_id: str
    node_id: str
    node_title: str
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    tree_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    chunk_set_id: str
    source_chunk_ids: list[str] = Field(min_length=1)
    max_chars: int = Field(ge=256, le=8000)
    policy_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    requested_model: str
    response_model: str
    response_id: str
    input_tokens: int | None = Field(ge=0)
    output_tokens: int | None = Field(ge=0)
    points: list[SavedPoint] = Field(min_length=1, max_length=8)


class SummaryRead(SummarySnapshot):
    id: str
    created_at: datetime
    is_current: bool


class NodeSummaries(BaseModel):
    document_id: str
    node_id: str
    source_fingerprint: str
    tree_fingerprint: str
    configured: bool
    status: Literal["not_built", "ready", "stale", "empty"]
    summaries: list[SummaryRead]
