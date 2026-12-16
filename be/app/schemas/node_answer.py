from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.node_summary import Evidence, SummaryBuildRequest, SummaryCitation


class Turn(BaseModel):
    """An earlier question and the answer shown for it, so a follow-up ("giải thích kỹ hơn ý 2") makes sense."""
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(max_length=1000)


class AskRequest(SummaryBuildRequest):
    question: str = Field(min_length=2, max_length=500)
    history: list[Turn] = Field(default_factory=list, max_length=3)

    @field_validator("question")
    @classmethod
    def nonblank(cls, value):
        if len(value.strip()) < 2:
            raise ValueError("Hãy nhập câu hỏi.")
        return value.strip()


class AnswerPoint(BaseModel):
    """One part of the answer. Evidence when it comes from the document; none when it is general knowledge."""
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(min_length=1, max_length=1500)
    evidence: list[Evidence] = Field(max_length=4)

    @field_validator("text")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Answer point must contain text.")
        return value


class AnswerDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    points: list[AnswerPoint] = Field(min_length=1, max_length=8)


class AnswerSavedPoint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(min_length=1, max_length=1500)
    # Empty: general knowledge, not from the document.
    citations: list[SummaryCitation] = Field(max_length=4)


class AnswerRead(BaseModel):
    document_id: str
    node_id: str
    node_title: str
    # The section whose text was given as context: the asked one, or the nearest enclosing one when it has little text.
    scope_node_id: str
    scope_title: str
    question: str
    # True when at least one point is backed by a citation from the document.
    cited: bool
    points: list[AnswerSavedPoint]
    response_model: str
    input_tokens: int | None
    output_tokens: int | None
