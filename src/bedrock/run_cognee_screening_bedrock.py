#!/usr/bin/env python3
"""Cognee common-corpus screening with the extractor served by Amazon Bedrock (NEW tier, 2026-12-09).

Fresh store per event, one subprocess per event, as in src/common-corpus/run_cognee_approachii_fresh.py.
The event logic is `run_event` and `summarize` of src/common-corpus/run_cognee_approachii.py, imported
unchanged (that file is never executed as a script: its own main and hardcoded paths are not used).
Cognee 1.5.2's built-in "bedrock" provider (litellm) is selected after import. Output goes to
src/bedrock/results/ only.

What differs from the frozen run, by construction: extractor served by Bedrock through litellm with
Cognee's default structured-output mode for Bedrock; token counts per event from litellm; a spending
stop at MAX_USD checked between events. Unchanged: Cognee 1.5.2, Kuzu, LanceDB, local nomic-embed-text
through Ollama, temperature 0, A_first only.

Env: BEDROCK_MODEL, PRICE_IN, PRICE_OUT, MAX_USD (required); REPEAT (1); CASE_LIMIT; AWS_REGION (us-east-2).
"""
from __future__ import annotations
import asyncio, json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CC = HERE.parent / "common-corpus"
CORPUS = CC / "corpus-v4-matched.json"
MODEL = os.environ["BEDROCK_MODEL"]
PRICE_IN = float(os.environ["PRICE_IN"])
PRICE_OUT = float(os.environ["PRICE_OUT"])
MAX_USD = float(os.environ["MAX_USD"])
REPEAT = int(os.getenv("REPEAT", "1"))
CASE_LIMIT = int(os.getenv("CASE_LIMIT", "0")) or None
os.environ.setdefault("AWS_REGION", "us-east-2")
os.environ.setdefault("AWS_REGION_NAME", os.environ["AWS_REGION"])
TAG = MODEL.replace(":", "").replace(".", "").replace("/", "")
STATE = HERE / "state" / f"cognee-{TAG}-r{REPEAT}"
RESULT = HERE / "results" / f"cognee_screening-{TAG}-r{REPEAT}.json"
REVS = ("revoke_A", "revoke_B")


def usd(tin, tout):
    return (tin * PRICE_IN + tout * PRICE_OUT) / 1e6


def worker(case_id: str, revocation: str) -> None:
    sys.path.insert(0, str(CC))
    import run_cognee_approachii as h  # sets the frozen env defaults, then imports cognee
    import cognee, litellm
    from litellm.integrations.custom_logger import CustomLogger

    use = {"calls": 0, "tokens_in": 0, "tokens_out": 0}

    class Count(CustomLogger):
        def _add(self, resp):
            u = getattr(resp, "usage", None)
            if u is not None and getattr(resp, "choices", None) is not None:
                use["calls"] += 1
                use["tokens_in"] += getattr(u, "prompt_tokens", 0) or 0
                use["tokens_out"] += getattr(u, "completion_tokens", 0) or 0

        def log_success_event(self, kwargs, response_obj, start_time, end_time):
            self._add(response_obj)

        async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
            self._add(response_obj)

    litellm.callbacks = [Count()]
    st = STATE / f"{case_id}-{revocation}"
    if st.exists():  # a store left by an earlier attempt already holds both documents, which breaks
        import shutil  # the per-source id bookkeeping of run_event (found 2026-12-10)
        shutil.rmtree(st)
    st.mkdir(parents=True, exist_ok=True)
    cognee.config.set_llm_config({"llm_provider": "bedrock", "llm_model": MODEL,
                                  "llm_endpoint": "", "llm_api_key": ""})
    cognee.config.set_graph_database_provider("kuzu"); cognee.config.set_vector_db_provider("lancedb")
    cognee.config.data_root_directory(str(st / "data")); cognee.config.system_root_directory(str(st / "system"))
    case = next(c for c in json.loads(CORPUS.read_text()) if c["id"] == case_id)
    try:
        row = asyncio.run(h.run_event(case, revocation, "A_first"))
    except Exception as exc:
        row = {"case": case_id, "revocation": revocation, "order": "A_first", "ingest_ok": False,
               "execution_error": {"type": type(exc).__name__, "message": str(exc)[:600]}}
    row["fresh_store_per_event"] = True
    row["usage"] = use
    print("@@ROW@@" + json.dumps(row, default=str), flush=True)


def driver() -> None:
    sys.path.insert(0, str(CC))
    corpus = json.loads(CORPUS.read_text())
    if CASE_LIMIT:
        corpus = corpus[:CASE_LIMIT]
    STATE.mkdir(parents=True, exist_ok=True); RESULT.parent.mkdir(parents=True, exist_ok=True)
    rows, tin, tout, calls, stopped = [], 0, 0, 0, None
    for case in corpus:
        for revocation in REVS:
            if usd(tin, tout) >= MAX_USD:
                stopped = f"estimated spend ${usd(tin, tout):.4f} reached MAX_USD ${MAX_USD}"
                break
            p = subprocess.run([sys.executable, __file__, "--worker", case["id"], revocation],
                               capture_output=True, text=True, cwd=str(HERE), timeout=1800)
            line = next((ln for ln in p.stdout.splitlines() if ln.startswith("@@ROW@@")), None)
            if line:
                row = json.loads(line[len("@@ROW@@"):])
            else:
                tail = (p.stderr or p.stdout).strip().splitlines()[-6:]
                row = {"case": case["id"], "revocation": revocation, "order": "A_first", "ingest_ok": False,
                       "execution_error": {"type": "WorkerFailure", "rc": p.returncode,
                                           "message": " | ".join(tail)[:900]},
                       "usage": {"calls": 0, "tokens_in": 0, "tokens_out": 0, "unknown": True}}
            u = row["usage"]; calls += u["calls"]; tin += u["tokens_in"]; tout += u["tokens_out"]
            rows.append(row)
            meta = {"model": MODEL, "region": os.environ["AWS_REGION"], "repeat": REPEAT,
                    "serving": "bedrock via cognee BedrockAdapter (litellm)",
                    "price_usd_per_M": {"in": PRICE_IN, "out": PRICE_OUT}, "max_usd": MAX_USD,
                    "totals": {"calls": calls, "tokens_in": tin, "tokens_out": tout,
                               "usd_estimate": round(usd(tin, tout), 4)}}
            RESULT.write_text(json.dumps({"meta": meta, "summary": _summarize(rows, len(corpus)),
                                          "events": rows}, indent=2) + "\n")
            v = row.get("verdict", {})
            print(f"[{case['id']}/{revocation}] green={v.get('green')} blue={v.get('blue')} amber={v.get('amber')} "
                  f"joint={v.get('joint')} ok={row.get('ingest_ok')} usage={u} usd={usd(tin, tout):.4f}"
                  + (f" ERR={row['execution_error']}" if "execution_error" in row else ""), flush=True)
        if stopped:
            break
    print("\n=== TOTALS ===", json.dumps({"calls": calls, "tokens_in": tin, "tokens_out": tout,
                                          "usd_estimate": round(usd(tin, tout), 4), "stopped": stopped}))
    print("wrote", RESULT)


def _summarize(rows, n_cases):
    """Same counting as the frozen summarize (valid = ingest_ok with a verdict), without importing cognee here."""
    valid = [r for r in rows if r.get("ingest_ok") and "verdict" in r]
    per = {}
    for rev in REVS:
        vr = [r for r in valid if r["revocation"] == rev]
        per[rev] = {k: {"n": len(vr), **{o: sum(r["verdict"][k] == o for r in vr)
                                         for o in ("leak", "correct_drop", "correct_keep", "over_redaction")}}
                    for k in ("blue", "amber", "green", "joint")}
    return {"probe": "cognee, original corpus texts, both revocations, fresh store per event",
            "model": MODEL, "n_cases_target": n_cases, "n_events_valid": len(valid), "per_revocation": per}


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--worker":
        worker(sys.argv[2], sys.argv[3])
    else:
        driver()
