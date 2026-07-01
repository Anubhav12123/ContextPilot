"""Request/response bodies for the REST API. Response bodies mostly reuse
the shared Pydantic models in `contextpilot.types` directly; this module
only holds the request shapes those types don't already cover.
"""

from __future__ import annotations

from pydantic import BaseModel


class IndexRequest(BaseModel):
    repo: str = "."
    full: bool = True


class SearchRequest(BaseModel):
    repo: str = "."
    query: str
    k: int = 5


class AskRequest(BaseModel):
    repo: str = "."
    question: str
    k: int | None = None


class ConventionsCheckRequest(BaseModel):
    repo: str = "."
    code: str
    language: str


class SimilarRequest(BaseModel):
    repo: str = "."
    snippet: str
    k: int = 5
