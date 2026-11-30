from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

EngineName = Literal["mineru", "paddleocr", "chandra", "vintern"]


class ProcessingOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    engine: Literal["auto", "mineru", "paddleocr", "chandra", "vintern"] = "auto"
    content_hint: Literal["auto", "printed", "handwritten", "mixed"] = "auto"
    fallback_engine: EngineName | None = None

    @model_validator(mode="after")
    def distinct_fallback(self):
        if self.fallback_engine == self.engine:
            raise ValueError("Fallback engine must differ from primary engine.")
        return self
