"""Evaluation engine: runs the benchmark through the real answering pipeline and computes retrieval metrics
(document-level ranking quality) and answer metrics (generation quality) separately.

Nothing here is simulated: every number comes from calling Assistant.answer() on each benchmark case."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import statistics
import threading
from pathlib import Path

from sqlalchemy import select

from ..config import get_settings
from ..db import session_factory
from ..models import Document, EvalResult, EvalRun, now
from .grounding import grounding, strip_cites
from .state import get_assistant, get_engine
from .textutil import normalise

log = logging.getLogger("beacon.eval")
DEFAULT_K = 5


def doc_slug(filename: str) -> str:
    return re.sub(r"^\d+-", "", filename.rsplit(".", 1)[0])


def load_dataset(path: Path) -> tuple[list[dict], str]:
    raw = path.read_bytes()
    cases = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    return cases, hashlib.sha256(raw).hexdigest()


def _clean(t: str) -> str:
    return normalise(re.sub(r"[*`|]", "", strip_cites(t)))


# ---- metric primitives (pure functions, unit tested) ----------------------------------------------
def precision_at_k(ranked: list[str], relevant: set[str]) -> float:
    return len([d for d in ranked if d in relevant]) / len(ranked) if ranked else 0.0


def recall_at_k(ranked: list[str], relevant: set[str]) -> float:
    return len(set(ranked) & relevant) / len(relevant) if relevant else 0.0


def reciprocal_rank(ranked: list[str], relevant: set[str]) -> float:
    for i, d in enumerate(ranked, 1):
        if d in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: set[str]) -> float:
    dcg = sum(1.0 / math.log2(i + 1) for i, d in enumerate(ranked, 1) if d in relevant)
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(relevant), len(ranked) or len(relevant)) + 1))
    return dcg / ideal if ideal else 0.0


def f1(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if p + r else 0.0


def fact_coverage(text: str, facts: list[str]) -> float:
    t = _clean(text)
    return sum(_clean(f) in t for f in facts) / len(facts) if facts else 1.0


# ---- one case -------------------------------------------------------------------------------------
def evaluate_case(case: dict, assistant, slug_of: dict[str, str], mode: str, k: int) -> dict:
    res = assistant.answer(case["question"], [], mode=mode, k=k)
    retr = assistant.engine.search(case["question"], mode=mode, k=k, candidates=assistant.s.candidate_k)
    ranked_ids, seen = [], set()
    for p in retr.passages:
        if p.document_id not in seen:
            seen.add(p.document_id)
            ranked_ids.append(p.document_id)
    ranked = [slug_of.get(d, d) for d in ranked_ids]
    relevant = set(case["source_docs"])
    out: dict = {"question": case["question"], "expected_answer": case["expected_answer"],
                 "expected_docs": case["source_docs"], "expected_facts": case["expected_facts"],
                 "answer": res.answer, "answered": res.answerable, "confidence": round(res.confidence, 4),
                 "latency_ms": res.latency_ms, "retrieved": [
                     {"title": p.title, "section": p.section, "doc": slug_of.get(p.document_id, ""),
                      "score": p.scores.get("rerank"), "text": p.text} for p in retr.passages],
                 "retrieval": None, "answer_metrics": None}
    answerable = case["answerable"]
    if answerable:
        ctx_text = " ".join(p.text for p in retr.passages)
        out["retrieval"] = {
            "hit": bool(set(ranked) & relevant), "precision": precision_at_k(ranked, relevant),
            "recall": recall_at_k(ranked, relevant), "rr": reciprocal_rank(ranked, relevant),
            "ndcg": ndcg_at_k(ranked, relevant),
            "context_precision": (sum(slug_of.get(p.document_id) in relevant for p in retr.passages) / len(retr.passages)
                                  if retr.passages else 0.0),
            "fact_recall": fact_coverage(ctx_text, case["expected_facts"]),
        }
    if res.answerable:
        used = [s["passage"] for s in res.sources] or [p.text for p in retr.passages]
        g = grounding(res.answer, used)
        qv = assistant.engine.embedder.embed([case["question"], strip_cites(res.answer)])
        out["answer_metrics"] = {
            "fact_coverage": fact_coverage(res.answer, case["expected_facts"]) if answerable else None,
            "faithfulness": g["faithfulness"], "invented_numbers": g["invented_numbers"],
            "answer_relevance": round(max(0.0, float(qv[0] @ qv[1])), 4),
            "hallucination_flag": g["faithfulness"] < 1.0 or bool(g["invented_numbers"]),
        }
    # verdict
    if not answerable:
        out["correct"] = not res.answerable
        out["failure"] = None if out["correct"] else "answered_unsupported"
    else:
        cov = out["answer_metrics"]["fact_coverage"] if out["answer_metrics"] else 0.0
        out["correct"] = res.answerable and cov >= 1.0
        if out["correct"]:
            out["failure"] = None
        elif not res.answerable:
            out["failure"] = "wrongly_refused" if out["retrieval"]["hit"] else "retrieval_miss_refused"
        elif not out["retrieval"]["hit"]:
            out["failure"] = "retrieval_miss"
        elif out["retrieval"]["fact_recall"] < 1.0:
            out["failure"] = "fact_not_in_retrieved_context"
        else:
            out["failure"] = "answer_missing_fact"
    return out


# ---- aggregation ----------------------------------------------------------------------------------
def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.fmean(xs), 4) if xs else None


def summarise(results: list[dict], cases: list[dict]) -> dict:
    by_id = {c["id"]: c for c in cases}

    def block(rows: list[dict]) -> dict:
        ans = [r for r in rows if by_id[r["case_id"]]["answerable"]]
        uns = [r for r in rows if not by_id[r["case_id"]]["answerable"]]
        ret = [r["retrieval"] for r in ans]
        am = [r["answer_metrics"] for r in ans if r["answer_metrics"]]
        tp = sum(1 for r in uns if not r["answered"])
        fp = sum(1 for r in ans if not r["answered"])
        fn = sum(1 for r in uns if r["answered"])
        ap = tp / (tp + fp) if tp + fp else 0.0
        ar = tp / (tp + fn) if tp + fn else 0.0
        p, rc = _mean([x["precision"] for x in ret]), _mean([x["recall"] for x in ret])
        return {
            "cases": len(rows), "answerable_cases": len(ans), "unsupported_cases": len(uns),
            "accuracy": _mean([r["correct"] for r in rows]),
            "accuracy_answerable": _mean([r["correct"] for r in ans]),
            "retrieval": {"hit_rate": _mean([x["hit"] for x in ret]), "precision": p, "recall": rc,
                          "f1": round(f1(p or 0, rc or 0), 4), "mrr": _mean([x["rr"] for x in ret]),
                          "ndcg": _mean([x["ndcg"] for x in ret]),
                          "context_precision": _mean([x["context_precision"] for x in ret]),
                          "context_fact_recall": _mean([x["fact_recall"] for x in ret])},
            "answer": {"fact_coverage": _mean([a["fact_coverage"] for a in am]),
                       "faithfulness": _mean([a["faithfulness"] for a in am]),
                       "answer_relevance": _mean([a["answer_relevance"] for a in am]),
                       "hallucination_rate": _mean([a["hallucination_flag"] for a in am])},
            "abstention": {"precision": round(ap, 4), "recall": round(ar, 4), "f1": round(f1(ap, ar), 4),
                           "true_refusals": tp, "wrong_refusals": fp, "missed_refusals": fn},
            "latency_ms_p50": round(statistics.median([r["latency_ms"] for r in rows]), 2) if rows else None,
        }

    cats = sorted({by_id[r["case_id"]]["category"] for r in results})
    failures: dict[str, int] = {}
    for r in results:
        if r["failure"]:
            failures[r["failure"]] = failures.get(r["failure"], 0) + 1
    return {"overall": block(results),
            "test_split": block([r for r in results if by_id[r["case_id"]]["split"] == "test"]),
            "dev_split": block([r for r in results if by_id[r["case_id"]]["split"] == "dev"]),
            "by_category": {c: {"cases": len(rs), "accuracy": _mean([x["correct"] for x in rs])}
                            for c in cats for rs in [[r for r in results if by_id[r["case_id"]]["category"] == c]]},
            "failures": failures,
            "passed": sum(r["correct"] for r in results), "failed": sum(not r["correct"] for r in results)}


# ---- run ------------------------------------------------------------------------------------------
def start_run(db, name: str, mode: str = "hybrid_rerank", k: int = DEFAULT_K, dataset: str = "benchmark-v1.jsonl",
              background: bool = True) -> EvalRun:
    s = get_settings()
    path = s.datasets_dir / "benchmark" / dataset
    if not path.is_file() or path.name != dataset:
        raise FileNotFoundError(f"dataset {dataset!r} not found")
    cases, digest = load_dataset(path)
    run = EvalRun(name=name, status="running", dataset=dataset, dataset_sha256=digest,
                  config={"mode": mode, "k": k, "embedder": get_engine().embedder.describe(),
                          "provider": get_assistant().provider.name, "min_confidence": s.min_confidence,
                          "dataset_cases": len(cases)}, summary={"progress": 0, "total": len(cases)})
    db.add(run)
    db.commit()
    if background:
        threading.Thread(target=execute_run, args=(run.id,), daemon=True).start()
    else:
        execute_run(run.id)
    return run


def execute_run(run_id: str) -> None:
    s = get_settings()
    db = session_factory()()
    try:
        run = db.get(EvalRun, run_id)
        cases, _ = load_dataset(s.datasets_dir / "benchmark" / run.dataset)
        assistant = get_assistant()
        slug_of = {d.id: doc_slug(d.source_filename) for d in db.scalars(select(Document))}
        rows = []
        for i, case in enumerate(cases, 1):
            r = evaluate_case(case, assistant, slug_of, run.config["mode"], run.config["k"])
            r["case_id"] = case["id"]
            rows.append(r)
            db.add(EvalResult(run_id=run.id, case_id=case["id"], category=case["category"], split=case["split"], data=r))
            if i % 10 == 0:
                run.summary = {"progress": i, "total": len(cases)}
                db.commit()
        run.summary = summarise(rows, cases)
        run.status, run.finished_at = "done", now()
        db.commit()
    except Exception as e:  # noqa: BLE001
        log.exception("evaluation failed")
        db.rollback()
        run = db.get(EvalRun, run_id)
        run.status, run.error, run.finished_at = "failed", str(e)[:500], now()
        db.commit()
    finally:
        db.close()
