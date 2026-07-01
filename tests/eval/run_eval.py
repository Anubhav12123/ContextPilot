"""Retrieval quality evaluation: Recall@5 and NDCG@5 against a hand-labeled
(question, expected-source-file) dataset built from real open-source repos
(see `dataset.jsonl`). Compares three retrieval configurations so the
hybrid+reranking design decision is backed by a measured number instead of
an assumed one:

  1. dense-only     — embedding cosine similarity, no BM25, no reranking
  2. hybrid          — dense + BM25 fused with Reciprocal Rank Fusion
  3. hybrid+reranked — (1)+(2) plus cross-encoder reranking (production config)

Run with `make eval` or `python -m tests.eval.run_eval`. Clones any repo in
the dataset that isn't already present under `--repos-dir` and indexes it if
needed — the first run is slow (cloning + indexing), subsequent runs reuse
the on-disk index.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from contextpilot.pipeline import ContextPilotPipeline

DATASET_PATH = Path(__file__).parent / "dataset.jsonl"
DEFAULT_REPOS_DIR = Path("/tmp/cp_eval_repos")
K = 5


@dataclass
class EvalCase:
    repo: str
    repo_url: str
    question: str
    expected_file: str


def load_dataset() -> list[EvalCase]:
    cases = []
    for line in DATASET_PATH.read_text().splitlines():
        if not line.strip():
            continue
        data = json.loads(line)
        cases.append(EvalCase(**data))
    return cases


def ensure_repo(repo: str, repo_url: str, repos_dir: Path) -> Path:
    repo_path = repos_dir / repo
    if not (repo_path / ".git").exists():
        repos_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth", "200", repo_url, str(repo_path)], check=True)
    return repo_path


def ndcg_at_k(rank_of_relevant: int | None, k: int) -> float:
    """Single relevant document per query: NDCG@k reduces to 1/log2(rank+1)
    if the relevant doc is found within the top k, else 0 (ideal DCG is 1).
    """
    if rank_of_relevant is None or rank_of_relevant >= k:
        return 0.0
    return 1.0 / math.log2(rank_of_relevant + 2)  # rank is 0-indexed


def rank_of_file(file_paths: list[str], expected_file: str) -> int | None:
    for i, fp in enumerate(file_paths):
        if fp == expected_file or fp.endswith("/" + expected_file):
            return i
    return None


def evaluate_config(
    pipeline: ContextPilotPipeline, question: str, expected_file: str, mode: str, k: int = K
) -> tuple[float, float]:
    if mode == "dense":
        query_embedding = pipeline.engine.embedder.backend.embed_one(question)
        results = pipeline.vector_store.query(query_embedding, k=k)
    elif mode == "hybrid":
        results = pipeline.hybrid.search(question, fusion_k=k)
    elif mode == "reranked":
        results = pipeline.search(question, k=k)
    else:
        raise ValueError(mode)

    file_paths = [r.file_path for r in results]
    rank = rank_of_file(file_paths, expected_file)
    recall = 1.0 if rank is not None else 0.0
    ndcg = ndcg_at_k(rank, k)
    return recall, ndcg


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos-dir", type=Path, default=DEFAULT_REPOS_DIR)
    args = parser.parse_args()

    cases = load_dataset()
    print(f"Loaded {len(cases)} labeled (question, expected-file) pairs across "
          f"{len(set(c.repo for c in cases))} repos.\n")

    pipelines: dict[str, ContextPilotPipeline] = {}
    for repo in sorted(set(c.repo for c in cases)):
        case = next(c for c in cases if c.repo == repo)
        repo_path = ensure_repo(repo, case.repo_url, args.repos_dir)
        pipeline = ContextPilotPipeline(repo_path)
        if pipeline.store.file_count() == 0:
            print(f"Indexing {repo}...")
            pipeline.engine.full_index(progress=lambda m, repo=repo: print(f"  [{repo}] {m}"))
        pipelines[repo] = pipeline

    modes = ["dense", "hybrid", "reranked"]
    totals: dict[str, dict[str, list[float]]] = {m: {"recall": [], "ndcg": []} for m in modes}
    per_repo: dict[str, dict[str, list[float]]] = defaultdict(lambda: {m: [] for m in modes})

    print(f"\nRunning {len(cases)} queries x {len(modes)} retrieval configs...\n")
    t0 = time.time()
    rows = []
    for case in cases:
        pipeline = pipelines[case.repo]
        row = [case.repo, case.question[:60]]
        for mode in modes:
            recall, ndcg = evaluate_config(pipeline, case.question, case.expected_file, mode)
            totals[mode]["recall"].append(recall)
            totals[mode]["ndcg"].append(ndcg)
            per_repo[case.repo][mode].append(recall)
            row.append("HIT" if recall else "miss")
        rows.append(row)
    elapsed = time.time() - t0

    print(f"{'repo':<10} {'question':<62} {'dense':<6} {'hybrid':<7} {'reranked':<8}")
    for row in rows:
        print(f"{row[0]:<10} {row[1]:<62} {row[2]:<6} {row[3]:<7} {row[4]:<8}")

    print(f"\n=== Aggregate results (n={len(cases)}) ===")
    print(f"{'config':<16} {'Recall@5':<10} {'NDCG@5':<10}")
    for mode in modes:
        recall = sum(totals[mode]["recall"]) / len(cases)
        ndcg = sum(totals[mode]["ndcg"]) / len(cases)
        print(f"{mode:<16} {recall:<10.3f} {ndcg:<10.3f}")

    dense_recall = sum(totals["dense"]["recall"]) / len(cases)
    hybrid_recall = sum(totals["hybrid"]["recall"]) / len(cases)
    reranked_recall = sum(totals["reranked"]["recall"]) / len(cases)
    if dense_recall > 0:
        print(f"\nHybrid vs dense-only Recall@5 change: {(hybrid_recall - dense_recall) / dense_recall:+.1%}")
        print(f"Hybrid+reranked vs dense-only Recall@5 change: {(reranked_recall - dense_recall) / dense_recall:+.1%}")
    print(f"\nEvaluated {len(cases)} queries x {len(modes)} configs in {elapsed:.1f}s")


if __name__ == "__main__":
    main()
