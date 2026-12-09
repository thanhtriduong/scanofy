from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NodeChunkBuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_tree_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    max_chars: int = Field(default=2400, ge=256, le=8000, strict=True)


class ChunkReference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    block_id: str
    page_number: int = Field(ge=1)
    block_type: str
    block_start: int = Field(ge=0)
    block_end: int = Field(ge=1)
    chunk_start: int = Field(ge=0)
    chunk_end: int = Field(ge=1)
    source_text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_fingerprint: str | None
    correction_revision: int = Field(ge=0)
    bbox: list[float] | None
    coordinate_system: str | None


class ChunkMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: Literal["node-chunks-v1"]
    document_id: str
    node_id: str
    node_title: str
    section_id: str
    section_title: str
    source_output_id: str | None
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    tree_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    max_chars: int = Field(ge=256, le=8000)
    offset_unit: Literal["unicode_codepoints"]
    set_id: str
    ordinal: int = Field(ge=0)
    set_size: int = Field(ge=1)
    input_block_count: int = Field(ge=1)
    included_block_count: int = Field(ge=1)
    empty_block_count: int = Field(ge=0)
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    references: list[ChunkReference] = Field(min_length=1)


class NodeChunkRead(BaseModel):
    id: str
    document_id: str
    node_id: str
    current_node_id: str | None
    node_title: str
    section_id: str
    section_title: str
    set_id: str
    ordinal: int
    text: str
    char_count: int
    page_start: int
    page_end: int
    block_ids: list[str]
    source_output_id: str | None
    source_fingerprint: str
    tree_fingerprint: str
    chunker_version: str
    max_chars: int
    offset_unit: Literal["unicode_codepoints"]
    references: list[ChunkReference]
    is_current: bool


class NodeChunkSetRead(BaseModel):
    document_id: str
    node_id: str
    source_output_id: str | None
    source_fingerprint: str
    tree_fingerprint: str
    chunker_version: str
    max_chars: int
    set_id: str
    status: Literal["not_built", "ready", "stale", "empty"]
    input_block_count: int
    included_block_count: int
    empty_block_count: int
    chunks: list[NodeChunkRead]
