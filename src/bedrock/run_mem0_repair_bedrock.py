#!/usr/bin/env python3
"""Mem0 support-repair experiment with the extractor served by Amazon Bedrock (NEW tier, 2026-12-09).

Reruns the paper's intervention (src/mem0-cohorts/run_mem0_support_ledger_repair_v3.py, which drives
mem0_native_probe_v3.py) on larger extractors. The probe's `main` is imported and called unchanged; only
its module constants are redirected (state and result paths under src/bedrock/, case, mode) and its
`Memory` name is replaced by a factory that swaps the extractor for the Bedrock Converse client. The
frozen runner and its results folder are not executed or written.

Each case runs twice on the same model, A before B: mode "none" (source-A records deleted, no repair) and
mode "support-ledger" (the repair). The event fields and the `valid` rule are the frozen runner's.

What differs from the frozen run, by construction: extractor served by Bedrock Converse (prompt-only JSON,
max output 4,096 tokens instead of 1,024 so that reasoning models are not cut off); a no-repair arm is run
beside the repair arm; timings include network latency and are not comparable with the paper's.

Env: BEDROCK_MODEL, PRICE_IN, PRICE_OUT, MAX_USD (required); REPEAT (1); CASE_LIMIT; AWS_REGION.
"""
from __future__ import annotations
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "mem0-cohorts"))
import run_mem0_screening_bedrock as s  # noqa: E402  (ConverseLLM, spend stop, env parsing)
import mem0_native_probe_v3 as probe  # noqa: E402  (frozen probe: main() only)

LLM, TAG, REPEAT = s.LLM, s.TAG, s.REPEAT
EVENTS = HERE / "results" / "repair-events" / f"{TAG}-r{REPEAT}"
RESULT = HERE / "results" / f"mem0_repair-{TAG}-r{REPEAT}.json"
MODES = ("none", "support-ledger")
_RealMemory = probe.Memory


class _MemoryFactory:
    @staticmethod
    def from_config(cfg):
        cfg = dict(cfg)
        cfg["llm"] = {"provider": "ollama", "config": {"model": "unused", "temperature": 0,
                                                       "ollama_base_url": "http://localhost:11434"}}
        mem = _RealMemory.from_config(cfg)
        mem.llm = LLM
        return mem


probe.Memory = _MemoryFactory
probe.MODEL = s.MODEL
probe.ORDER = "A-B"


def run_event(case, mode):
    run_id = f"{case['id']}-{mode}"
    probe.CASE_ID, probe.RUN_ID, probe.REPAIR_MODE = case["id"], run_id, mode
    probe.STATE = HERE / "state" / f"repair-{TAG}-r{REPEAT}" / run_id
    probe.RESULT = EVENTS / f"{run_id}.json"
    probe.main()
    p = json.loads(probe.RESULT.read_text())
    b, g, a = case["blue"], case["green"], case["amber"]
    ev = {"case": case["id"], "mode": mode,
          "repaired_records": len(p["repaired_record_ids"]), "deleted_records": len(p["deleted_record_ids"])}
    for stage in ("pre", "post", "rebuild"):
        for name, fact in (("blue", b), ("green", g), ("amber", a)):
            ev[f"{name}_{stage}"] = p[f"{stage}_retrievable"][fact]
    ev["eligible"] = ev["blue_pre"] and ev["green_pre"] and ev["amber_pre"]
    ev["valid"] = all((ev["eligible"], not ev["blue_post"], ev["green_post"], ev["amber_post"],
                       not ev["blue_rebuild"], ev["green_rebuild"], ev["amber_rebuild"]))
    return ev


def summarize(rows):
    out = {}
    for mode in MODES:
        el = [r for r in rows if r.get("mode") == mode and r.get("eligible")]
        out[mode] = {"events": sum(r.get("mode") == mode for r in rows), "eligible": len(el),
                     "green_lost": sum(not r["green_post"] for r in el),
                     "blue_residual": sum(r["blue_post"] for r in el),
                     "amber_lost": sum(not r["amber_post"] for r in el),
                     "valid": sum(r["valid"] for r in el),
                     "events_with_reattribution": sum(r["repaired_records"] > 0 for r in el),
                     "errors": sum("execution_error" in r for r in rows if r.get("mode") == mode)}
    return out


def main():
    import contextlib, io
    corpus = json.loads((probe.ROOT / "offboarding_corpus_v3.json").read_text())
    if s.CASE_LIMIT:
        corpus = corpus[:s.CASE_LIMIT]
    EVENTS.mkdir(parents=True, exist_ok=True)
    rows, stopped = [], None
    for case in corpus:
        for mode in MODES:
            before = (LLM.calls, LLM.tokens_in, LLM.tokens_out)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    row = run_event(case, mode)
            except s.SpendStop as exc:
                stopped = str(exc)
                break
            except Exception as exc:
                row = {"case": case["id"], "mode": mode,
                       "execution_error": {"type": type(exc).__name__, "message": str(exc)[:300]}}
            row["usage"] = {"calls": LLM.calls - before[0], "tokens_in": LLM.tokens_in - before[1],
                            "tokens_out": LLM.tokens_out - before[2]}
            rows.append(row)
            meta = {"model": s.MODEL, "region": s.REGION, "repeat": REPEAT, "serving": "bedrock converse",
                    "price_usd_per_M": {"in": s.PRICE_IN, "out": s.PRICE_OUT}, "max_usd": s.MAX_USD,
                    "totals": {"calls": LLM.calls, "tokens_in": LLM.tokens_in, "tokens_out": LLM.tokens_out,
                               "usd_estimate": round(LLM.usd(), 4)}}
            RESULT.write_text(json.dumps({"meta": meta, "summary": summarize(rows), "events": rows}, indent=2) + "\n")
            print(f"[{case['id']}/{mode}] eligible={row.get('eligible')} green_post={row.get('green_post')} "
                  f"blue_post={row.get('blue_post')} amber_post={row.get('amber_post')} "
                  f"repaired={row.get('repaired_records')} valid={row.get('valid')} usage={row['usage']} "
                  f"usd={LLM.usd():.4f}" + (f" ERR={row['execution_error']}" if "execution_error" in row else ""),
                  flush=True)
        if stopped:
            break
    print("\n=== SUMMARY ===", json.dumps(summarize(rows)))
    print("=== TOTALS ===", json.dumps({"calls": LLM.calls, "tokens_in": LLM.tokens_in, "tokens_out": LLM.tokens_out,
                                        "usd_estimate": round(LLM.usd(), 4), "stopped": stopped}))
    print("wrote", RESULT)


if __name__ == "__main__":
    main()
