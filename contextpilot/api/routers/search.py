from __future__ import annotations

from fastapi import APIRouter, HTTPException

from contextpilot.api.dependencies import get_pipeline
from contextpilot.api.schemas import SearchRequest, SimilarRequest
from contextpilot.exceptions import IndexNotFoundError
from contextpilot.types import SearchResult

router = APIRouter(tags=["search"])


@router.post("/search", response_model=list[SearchResult])
def search(body: SearchRequest) -> list[SearchResult]:
    pipeline = get_pipeline(body.repo)
    try:
        return pipeline.search(body.query, k=body.k)
    except IndexNotFoundError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post("/similar", response_model=list[SearchResult])
def similar(body: SimilarRequest) -> list[SearchResult]:
    pipeline = get_pipeline(body.repo)
    try:
        return pipeline.find_similar(body.snippet, k=body.k)
    except IndexNotFoundError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
