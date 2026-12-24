#!/usr/bin/env python3
"""Mem0 common-corpus screening with the extractor served by Amazon Bedrock (NEW tier, 2026-12-09).

Camera-ready reruns asked for by the reviews (extractor size, repeated runs). The event logic is the
frozen runner's own `run_event` (src/common-corpus/run_mem0_approachii.py), imported unchanged; only the
memory factory is replaced so the extractor call goes to Bedrock. Nothing here writes to the frozen
results folder: output goes to src/bedrock/results/.

What differs from the frozen run, by construction:
  * extractor served by Bedrock through the Converse API (one uniform chat path for every model);
    Ollama's constrained `format=json` decoding is not available there, so the JSON comes from the prompt alone;
  * token counts are recorded per event from the Converse `usage` field;
  * a hard spending stop: the run aborts once the estimated cost passes MAX_USD.
Unchanged: Mem0 2.0.18, local Qdrant, local nomic-embed-text through Ollama, temperature 0, A-first ingestion.

Env:
  BEDROCK_MODEL   model or inference-profile id, e.g. us.meta.llama3-1-8b-instruct-v1:0   (required)
  PRICE_IN, PRICE_OUT   USD per million tokens for that model                             (required)
  MAX_USD         spending stop for this invocation                                         (required)
  REPEAT          repeat index, part of the output filename (default 1)
  CASE_LIMIT      first N cases only (default all 40)
  AWS_REGION      default us-east-2
"""
from __future__ import annotations
import json, os, sys, time
from pathlib import Path

import boto3

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common-corpus"))
import run_mem0_approachii as frozen  # noqa: E402  (frozen runner, imported for run_event only)

MODEL = os.environ["BEDROCK_MODEL"]
PRICE_IN = float(os.environ["PRICE_IN"])
PRICE_OUT = float(os.environ["PRICE_OUT"])
MAX_USD = float(os.environ["MAX_USD"])
REPEAT = int(os.getenv("REPEAT", "1"))
CASE_LIMIT = int(os.getenv("CASE_LIMIT", "0")) or None
REGION = os.getenv("AWS_REGION", "us-east-2")
TAG = MODEL.replace(":", "").replace(".", "").replace("/", "")
STATE = HERE / "state" / f"mem0-{TAG}-r{REPEAT}"
RESULT = HERE / "results" / f"mem0_screening-{TAG}-r{REPEAT}.json"


class SpendStop(RuntimeError):
    pass


class ConverseLLM:
    """Stands in for Mem0's llm object: generate_response(messages, response_format=None, ...) -> str."""

    def __init__(self):
        self.client = boto3.client("bedrock-runtime", region_name=REGION)
        self.calls = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.log = []

    def usd(self):
        return (self.tokens_in * PRICE_IN + self.tokens_out * PRICE_OUT) / 1e6

    def generate_response(self, messages, response_format=None, tools=None, tool_choice="auto", **kwargs):
        if self.usd() >= MAX_USD:
            raise SpendStop(f"estimated spend ${self.usd():.4f} reached MAX_USD ${MAX_USD}")
        system = [{"text": m["content"]} for m in messages if m["role"] == "system"]
        turns = [{"role": m["role"], "content": [{"text": m["content"]}]} for m in messages if m["role"] != "system"]
        params = {"modelId": MODEL, "messages": turns,
                  "inferenceConfig": {"temperature": 0, "maxTokens": 4096}}
        if system:
            params["system"] = system
        t0 = time.time()
        resp = self.client.converse(**params)
        u = resp.get("usage", {})
        self.calls += 1
        self.tokens_in += u.get("inputTokens", 0)
        self.tokens_out += u.get("outputTokens", 0)
        self.log.append({"in": u.get("inputTokens", 0), "out": u.get("outputTokens", 0),
                         "stop": resp.get("stopReason"), "s": round(time.time() - t0, 2)})
        return "".join(b.get("text", "") for b in resp["output"]["message"]["content"])


LLM = ConverseLLM()


def make_memory(run_id):
    from mem0 import Memory
    mem = Memory.from_config({
        "vector_store": {"provider": "qdrant", "config": {"collection_name": f"m_{run_id}",
                          "path": str(STATE / f"qdrant-{run_id}"), "embedding_model_dims": 768}},
        # placeholder extractor config so construction succeeds; the object is replaced on the next line
        "llm": {"provider": "ollama", "config": {"model": "unused", "temperature": 0,
                                                 "ollama_base_url": "http://localhost:11434"}},
        "embedder": {"provider": "ollama", "config": {"model": "nomic-embed-text:latest",
                                                      "ollama_base_url": "http://localhost:11434"}},
    })
    mem.llm = LLM
    return mem


frozen.make_memory = make_memory
frozen.MODEL = MODEL


def main():
    corpus = json.loads(frozen.CORPUS.read_text())
    if CASE_LIMIT:
        corpus = corpus[:CASE_LIMIT]
    STATE.mkdir(parents=True, exist_ok=True)
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    rows, stopped = [], None
    for case in corpus:
        for revocation in frozen.REVOCATIONS:
            before = (LLM.calls, LLM.tokens_in, LLM.tokens_out)
            try:
                row = frozen.run_event(case, revocation, "A_first")
            except SpendStop as exc:
                stopped = str(exc)
                break
            except Exception as exc:
                row = {"case": case["id"], "revocation": revocation, "order": "A_first", "ingest_ok": False,
                       "execution_error": {"type": type(exc).__name__, "message": str(exc)[:300]}}
            row["usage"] = {"calls": LLM.calls - before[0], "tokens_in": LLM.tokens_in - before[1],
                            "tokens_out": LLM.tokens_out - before[2]}
            rows.append(row)
            meta = {"model": MODEL, "region": REGION, "repeat": REPEAT, "serving": "bedrock converse",
                    "price_usd_per_M": {"in": PRICE_IN, "out": PRICE_OUT}, "max_usd": MAX_USD,
                    "totals": {"calls": LLM.calls, "tokens_in": LLM.tokens_in, "tokens_out": LLM.tokens_out,
                               "usd_estimate": round(LLM.usd(), 4)}}
            RESULT.write_text(json.dumps({"meta": meta, "summary": frozen.summarize(rows, len(corpus)),
                                          "events": rows, "calls": LLM.log}, indent=2) + "\n")
            v = row.get("verdict", {})
            print(f"[{case['id']}/{revocation}] green={v.get('green')} blue={v.get('blue')} amber={v.get('amber')} "
                  f"joint={v.get('joint')} ok={row.get('ingest_ok')} usage={row['usage']} "
                  f"usd={LLM.usd():.4f}", flush=True)
        if stopped:
            break
    print("\n=== TOTALS ===", json.dumps({"calls": LLM.calls, "tokens_in": LLM.tokens_in,
                                          "tokens_out": LLM.tokens_out, "usd_estimate": round(LLM.usd(), 4),
                                          "stopped": stopped}))
    print("wrote", RESULT)


if __name__ == "__main__":
    main()
