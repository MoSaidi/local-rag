from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from models.manager import catalog, read_defaults


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    llm: str
    device: Literal["cpu", "gpu"]
    embedding: str
    temperature: float = Field(ge=0, le=2)
    output: int = Field(ge=16, le=4096)
    context: int = Field(ge=512, le=4096)
    prompt: str = Field(min_length=1, max_length=4000)
    timeout: int = Field(ge=10, le=600)
    top_k: int = Field(ge=1, le=30)
    similarity: float = Field(ge=0, le=1)
    relevance: float = Field(ge=0, le=1)
    budget: int = Field(ge=0, le=4000)
    chunk: int = Field(ge=50, le=480)
    overlap: int = Field(ge=0, le=200)
    batch: int = Field(ge=1, le=32)
    upload: int = Field(ge=1, le=50000000)
    formats: list[Literal["pdf", "docx", "md", "txt"]] = Field(min_length=1)

    @model_validator(mode="after")
    def compatible(self):
        if self.overlap * 2 >= self.chunk:
            raise ValueError("Overlap must be less than half the chunk size")
        if self.budget + self.output + 128 >= self.context:
            raise ValueError("Leave room for the question and instructions")
        if (
            self.llm not in catalog
            or catalog[self.llm]["dim"]
            or not catalog.get(self.embedding, {}).get("dim")
        ):
            raise ValueError("Invalid model type")
        return self


def load_defaults():
    return Settings.model_validate(read_defaults()).model_dump()
