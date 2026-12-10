from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.node_summary import Evidence, SavedPoint, SummaryBuildRequest, SummarySnapshot

LearningKind = Literal["translation", "multiple_choice", "essay", "explanation", "flashcards"]


class LearningBuildRequest(SummaryBuildRequest):
    kind: LearningKind
    target_language: Literal["en", "vi"] = "en"
    item_count: int = Field(default=3, ge=1, le=8, strict=True)

    @model_validator(mode="after")
    def effective_options(self):
        # Irrelevant options must not create another paid cache variant.
        if self.kind != "translation":
            self.target_language = "vi"
        if self.kind in {"translation", "explanation"}:
            self.item_count = 1
        return self


class LearningItem(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    prompt: str = Field(min_length=1, max_length=1600)
    answer: str = Field(min_length=1, max_length=6000)
    options: list[str] = Field(max_length=4)
    correct_option: int | None = Field(ge=0, le=3)

    @field_validator("prompt", "answer")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Nội dung không được để trống.")
        return value


class LearningEvidence(Evidence):
    # A source fragment may be a single mathematical symbol or short heading.
    quote: str = Field(min_length=1, max_length=400)


class LearningItemDraft(LearningItem):
    evidence: list[LearningEvidence] = Field(min_length=1, max_length=4)

    @property
    def text(self):
        return self.answer


class LearningDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    items: list[LearningItemDraft] = Field(min_length=1, max_length=8)

    @property
    def points(self):
        return self.items


class GroundedText(BaseModel):
    """Provider-only schema; flattened into the existing LearningDraft before save."""
    model_config = ConfigDict(extra="forbid", strict=True)
    prompt: str = Field(min_length=1, max_length=1600)
    source_limits: list[Literal[
        "scope_only", "no_formula", "unclear_formula", "undefined_symbols",
        "missing_units", "missing_assumptions", "missing_derivation", "unspecified_relationship",
    ]] = Field(min_length=1, max_length=8)
    evidence: list[LearningEvidence] = Field(min_length=1, max_length=4)

    @field_validator("*", mode="before")
    @classmethod
    def reject_blank_text(cls, value):
        if isinstance(value, str) and not value.strip():
            raise ValueError("Nội dung không được để trống.")
        return value


class EssayItemDraft(GroundedText):
    suggested_answer: str = Field(min_length=1, max_length=2400)
    grading_criteria: list[str] = Field(min_length=1, max_length=8)

    @field_validator("grading_criteria")
    @classmethod
    def valid_criteria(cls, values):
        if any(not value.strip() or len(value) > 600 for value in values):
            raise ValueError("Tiêu chí chấm phải cụ thể và không để trống.")
        return values


class ExplanationItemDraft(GroundedText):
    source_explanation: str = Field(min_length=1, max_length=2400)
    formula_and_symbols: str = Field(min_length=1, max_length=2400)


class EssayDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    items: list[EssayItemDraft] = Field(min_length=1, max_length=8)


class ExplanationDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    items: list[ExplanationItemDraft] = Field(min_length=1, max_length=1)


class LearningPoint(SavedPoint):
    text: str = Field(min_length=1, max_length=6000)


class LearningSnapshot(SummarySnapshot):
    version: Literal["node-learning-v1"]
    kind: LearningKind
    target_language: Literal["en", "vi"]
    item_count: int = Field(ge=1, le=8, strict=True)
    items: list[LearningItem] = Field(min_length=1, max_length=8)
    points: list[LearningPoint] = Field(min_length=1, max_length=8)


class LearningRead(LearningSnapshot):
    id: str
    created_at: str
    is_current: bool
    # Source currency is independent of prompt/model policy currency.
    is_policy_current: bool = True


class NodeLearning(BaseModel):
    document_id: str
    node_id: str
    source_fingerprint: str
    tree_fingerprint: str
    configured: bool
    features: list[LearningRead]
