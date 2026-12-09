from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.document import DocumentPreviewBlock


class TreeBuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_source_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    discard_manual_edits: bool = Field(default=False, strict=True)


class TreeNodeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_tree_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    title: str = Field(min_length=1, max_length=512)
    parent_id: str | None = Field(min_length=1, max_length=64)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value):
        value = " ".join(value.split())
        if not value:
            raise ValueError("Node title cannot be empty.")
        return value


class TreeNodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    parent_id: str | None
    node_type: str
    title: str
    content: str | None
    page_start: int | None
    page_end: int | None
    block_ids: list[str]
    level: int
    order_index: int
    heading_level: int | None
    heading_basis: str | None


class DocumentTreeRead(BaseModel):
    document_id: str
    status: Literal["not_built", "ready", "stale"]
    builder_version: str
    source_output_id: str | None
    source_fingerprint: str
    built_source_fingerprint: str | None = None
    tree_fingerprint: str | None = None
    tree_revision: int = 0
    has_manual_edits: bool = False
    root_id: str | None = None
    block_count: int
    heading_count: int = 0
    nodes: list[TreeNodeRead] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TreeNodeDetail(BaseModel):
    node: TreeNodeRead
    source_fingerprint: str
    source_output_id: str | None
    tree_fingerprint: str
    source_block_ids: list[str]
    source_blocks: list[DocumentPreviewBlock]
