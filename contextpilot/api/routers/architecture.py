from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from contextpilot.api.dependencies import get_pipeline
from contextpilot.types import ArchitectureEntry, GitCommit

router = APIRouter(tags=["architecture"])


class ArchitectureResponse(BaseModel):
    documentation: list[ArchitectureEntry]
    commits: list[GitCommit]


@router.get("/architecture/{file_or_module:path}", response_model=ArchitectureResponse)
def get_architecture(file_or_module: str, repo: str = ".") -> ArchitectureResponse:
    pipeline = get_pipeline(repo)
    docs, commits = pipeline.router.architecture_retriever.retrieve(file_or_module)
    return ArchitectureResponse(documentation=docs, commits=commits)
