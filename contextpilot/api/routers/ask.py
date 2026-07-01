from __future__ import annotations

from fastapi import APIRouter, HTTPException

from contextpilot.api.dependencies import get_pipeline
from contextpilot.api.schemas import AskRequest
from contextpilot.exceptions import IndexNotFoundError
from contextpilot.types import AskAnswer

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskAnswer)
def ask(body: AskRequest) -> AskAnswer:
    pipeline = get_pipeline(body.repo)
    try:
        return pipeline.ask(body.question, k=body.k)
    except IndexNotFoundError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
