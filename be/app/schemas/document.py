from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentJobRead(BaseModel):
    id: str
    document_id: str
    job_type: str
    status: str
    current_step: str | None
    options: dict | None = None
    attempts: list[dict] | None = None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentRead(BaseModel):
    id: str
    user_id: str | None
    filename: str
    file_type: str
    storage_url: str
    status: str
    profile: dict | None
    router_decision: dict | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentUploadResponse(BaseModel):
    document: DocumentRead
    job: DocumentJobRead


class DocumentStatusResponse(BaseModel):
    document_id: str
    status: str
    profile: dict | None
    router_decision: dict | None
    latest_job: DocumentJobRead | None


class OCROutputRead(BaseModel):
    id: str
    document_id: str
    engine: str
    raw_output: dict | None
    markdown_output: str | None
    average_confidence: float | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PageRead(BaseModel):
    id: str
    document_id: str
    page_number: int
    width: float | None
    height: float | None
    rotation: int | None = None
    image_url: str | None
    raw_text: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BlockRead(BaseModel):
    id: str
    document_id: str
    page_id: str | None
    page_number: int
    block_type: str
    text: str | None
    corrected_text: str | None
    bbox: list | None
    reading_order: int | None
    confidence: float | None
    correction_confidence: float | None
    needs_review: bool
    is_handwritten: bool | None = None
    quality_score: float | None = Field(default=None, ge=0, le=1)
    coordinate_system: str | None = None
    heading_level: int | None = None
    source_engine: str | None
    raw_json: dict | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentPreviewPage(BaseModel):
    page_number: int
    width: float | None
    height: float | None
    raw_text: str | None
    rotation: int | None = None
    image_url: str | None = None


class SpanRead(BaseModel):
    id: str
    document_id: str
    block_id: str
    parse_run_id: str | None
    page_number: int
    reading_order: int
    span_type: str
    text: str | None
    bbox: list | None
    coordinate_system: str | None
    confidence: float | None

    model_config = ConfigDict(from_attributes=True)


class DocumentPreviewSpan(BaseModel):
    reading_order: int
    span_type: str
    text: str | None
    bbox: list | None
    coordinate_system: str | None


class DocumentPreviewBlock(BaseModel):
    id: str
    parse_run_id: str | None = None
    source_fingerprint: str | None = None
    correction_revision: int = 0
    corrected_text: str | None = None
    corrected_block_type: str | None = None
    heading_level: int | None = None
    is_handwritten: bool | None = None
    needs_review: bool = False
    review_reasons: list[str] = Field(default_factory=list)
    quality_score: float | None = None
    spans: list[DocumentPreviewSpan] = Field(default_factory=list)
    page_number: int
    block_type: str
    text: str | None
    bbox: list | None
    reading_order: int | None
    confidence: float | None
    source_engine: str | None
    coordinate_system: str | None


class DocumentPreviewResponse(BaseModel):
    document: DocumentRead
    pages: list[DocumentPreviewPage]
    blocks: list[DocumentPreviewBlock]
    source_engine: str | None
    parse_run_id: str | None = None


class BlockCorrectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    block_id: str = Field(min_length=1, max_length=256)
    parse_run_id: str | None
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_revision: int = Field(ge=0, strict=True)
    corrected_text: str | None = Field(max_length=100_000)
    corrected_block_type: str | None

    @field_validator("corrected_block_type")
    @classmethod
    def canonical_type(cls, value):
        from app.services.block_types import CANONICAL_TYPES
        if value is not None and value not in CANONICAL_TYPES:
            raise ValueError("Unknown canonical block type.")
        return value
