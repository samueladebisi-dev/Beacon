"""Run the benchmark from the command line (the same code path as the Evaluation page).

    python -m scripts.run_eval                    # the four retrieval modes, test split headline
    python -m scripts.run_eval --mode hybrid_rerank --json out.json
"""
from __future__ import annotations

import argparse
import json

from app import db as dbmod
from app.services.evaluation import start_run
from app.services.retrieval import MODES


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=MODES)
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--json")
    a = ap.parse_args()
    dbmod.init_engine()
    out = {}
    with dbmod.session_factory()() as db:
        for mode in ([a.mode] if a.mode else list(MODES)):
            run = start_run(db, f"cli-{mode}", mode, a.k, background=False)
            db.refresh(run)
            sm = run.summary
            out[mode] = sm
            t, r = sm["test_split"], sm["test_split"]["retrieval"]
            print(f"{mode:14s} test acc {t['accuracy']:.3f} | hit {r['hit_rate']:.3f} P {r['precision']:.3f} "
                  f"R {r['recall']:.3f} F1 {r['f1']:.3f} MRR {r['mrr']:.3f} nDCG {r['ndcg']:.3f} | "
                  f"faith {t['answer']['faithfulness']} | abst F1 {t['abstention']['f1']}")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
