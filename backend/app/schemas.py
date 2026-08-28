from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=200)


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    conversation_id: str | None = None
    mode: str = "hybrid_rerank"


class FeedbackIn(BaseModel):
    value: int = Field(ge=-1, le=1)


class EvalIn(BaseModel):
    name: str = Field(default="manual run", max_length=120)
    mode: str = "hybrid_rerank"
    k: int = Field(default=5, ge=1, le=10)


class SearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    mode: str = "hybrid_rerank"
    k: int = Field(default=5, ge=1, le=20)


class DocPatch(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    category: str | None = Field(default=None, max_length=80)
