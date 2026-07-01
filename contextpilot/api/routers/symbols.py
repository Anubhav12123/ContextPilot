from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from contextpilot.api.dependencies import get_pipeline
from contextpilot.retrieval.symbol_retriever import SymbolRetriever
from contextpilot.types import GitCommit, SearchResult, Symbol

router = APIRouter(tags=["symbols"])


class SymbolContextResponse(BaseModel):
    symbol: Symbol
    implementation: SearchResult | None
    call_sites: list[SearchResult]
    change_history: list[GitCommit]


@router.get("/symbols/{name}", response_model=list[SymbolContextResponse])
def get_symbol(name: str, repo: str = ".") -> list[SymbolContextResponse]:
    pipeline = get_pipeline(repo)
    retriever = SymbolRetriever(pipeline.store, pipeline.vector_store)
    contexts = retriever.retrieve(name)
    return [
        SymbolContextResponse(
            symbol=ctx.symbol,
            implementation=ctx.implementation,
            call_sites=ctx.call_sites,
            change_history=ctx.change_history,
        )
        for ctx in contexts
    ]
