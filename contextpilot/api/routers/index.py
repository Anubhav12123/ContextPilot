from __future__ import annotations

from fastapi import APIRouter

from contextpilot.api.dependencies import get_pipeline
from contextpilot.api.schemas import IndexRequest
from contextpilot.types import IndexStats

router = APIRouter(tags=["index"])


@router.post("/index", response_model=IndexStats)
def trigger_index(body: IndexRequest) -> IndexStats:
    pipeline = get_pipeline(body.repo)
    return pipeline.engine.full_index()


@router.get("/index/status", response_model=IndexStats)
def index_status(repo: str = ".") -> IndexStats:
    pipeline = get_pipeline(repo)
    return pipeline.stats()
