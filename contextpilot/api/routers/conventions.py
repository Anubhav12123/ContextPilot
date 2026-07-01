from __future__ import annotations

from fastapi import APIRouter

from contextpilot.api.dependencies import get_pipeline
from contextpilot.api.schemas import ConventionsCheckRequest
from contextpilot.types import Convention, ConventionViolation

router = APIRouter(tags=["conventions"])


@router.get("/conventions", response_model=list[Convention])
def list_conventions(repo: str = ".", language: str | None = None) -> list[Convention]:
    pipeline = get_pipeline(repo)
    return pipeline.store.get_conventions(language=language)


@router.post("/conventions/check", response_model=list[ConventionViolation])
def check_conventions(body: ConventionsCheckRequest) -> list[ConventionViolation]:
    pipeline = get_pipeline(body.repo)
    return pipeline.check_conventions(body.code, body.language)
