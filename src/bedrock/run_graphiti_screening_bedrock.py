#!/usr/bin/env python3
"""Graphiti common-corpus screening with the extractor served by Amazon Bedrock (NEW tier, 2026-12-09).

The event logic is the frozen runner's own `run_event` and `summarize`
(src/common-corpus/run_zep_approachii.py), imported unchanged. Graphiti 0.29.3 has no Bedrock client, so
its OpenAI-compatible client is given a stand-in connection object that forwards each chat call to the
Bedrock Converse API. Output goes to src/bedrock/results/ only.

What differs from the frozen run, by construction:
  * extractor served by Bedrock Converse; the frozen run used Ollama with `json_schema` constrained
    decoding, which Converse does not give here, so the client runs in Graphiti's own `json_object`
    mode (Graphiti writes the schema into the prompt itself);
  * token counts per event, and a spending stop at MAX_USD.
Unchanged: graphiti-core 0.29.3, embedded FalkorDB, local nomic-embed-text through Ollama, temperature 0,
max_tokens 4096, max_coroutines 1. The reranker client is constructed as in the frozen run and is never
called by run_event (no search call).

Env: BEDROCK_MODEL, PRICE_IN, PRICE_OUT, MAX_USD (required); REPEAT (1); CASE_LIMIT; ORDER_LIMIT (1 = A_first
only, 0 = both orders as in the frozen run); AWS_REGION (us-east-2).
"""
from __future__ import annotations
import asyncio, json, os, shutil, sys, time
from pathlib import Path
from types import SimpleNamespace

import boto3

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common-corpus"))
import run_zep_approachii as z  # noqa: E402  (frozen runner: run_event and summarize only)

MODEL = os.environ["BEDROCK_MODEL"]
PRICE_IN = float(os.environ["PRICE_IN"])
PRICE_OUT = float(os.environ["PRICE_OUT"])
MAX_USD = float(os.environ["MAX_USD"])
REPEAT = int(os.getenv("REPEAT", "1"))
CASE_LIMIT = int(os.getenv("CASE_LIMIT", "0")) or None
ORDER_LIMIT = int(os.getenv("ORDER_LIMIT", "1")) or None
REGION = os.getenv("AWS_REGION", "us-east-2")
# STRUCT: how the output schema is enforced. "output" = Converse outputConfig json_schema (default),
# "tool" = forced tool call carrying the schema, "prompt" = schema in the prompt only (no enforcement).
STRUCT = os.getenv("STRUCT", "output")
TAG = MODEL.replace(":", "").replace(".", "").replace("/", "")
STATE = HERE / "state" / f"graphiti-{TAG}-{STRUCT}-r{REPEAT}"
RESULT = HERE / "results" / f"graphiti_screening-{TAG}-{STRUCT}-r{REPEAT}.json"
z.MODEL = MODEL


class SpendStop(RuntimeError):
    pass


class ConverseChat:
    """Looks like AsyncOpenAI to OpenAIGenericClient: `await client.chat.completions.create(...)`."""

    def __init__(self):
        self.bedrock = boto3.client("bedrock-runtime", region_name=REGION)
        self.calls = self.tokens_in = self.tokens_out = 0
        self.log = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def usd(self):
        return (self.tokens_in * PRICE_IN + self.tokens_out * PRICE_OUT) / 1e6

    async def create(self, model=None, messages=None, temperature=0, max_tokens=4096, response_format=None, **_):
        if self.usd() >= MAX_USD:
            raise SpendStop(f"estimated spend ${self.usd():.4f} reached MAX_USD ${MAX_USD}")
        system = [{"text": m["content"]} for m in messages if m["role"] == "system"]
        turns = [{"role": m["role"], "content": [{"text": m["content"]}]} for m in messages if m["role"] != "system"]
        params = {"modelId": MODEL, "messages": turns,
                  "inferenceConfig": {"temperature": temperature or 0, "maxTokens": min(max_tokens, 4096)}}
        if system:
            params["system"] = system
        js = (response_format or {}).get("json_schema") if (response_format or {}).get("type") == "json_schema" else None
        if js and STRUCT == "output":
            params["outputConfig"] = {"textFormat": {"type": "json_schema", "structure": {"jsonSchema": {
                "name": js.get("name", "response"), "schema": json.dumps(js["schema"])}}}}
        elif js and STRUCT == "tool":
            name = js.get("name", "response")
            params["toolConfig"] = {"tools": [{"toolSpec": {"name": name, "description": "Return the answer in this structure.",
                                                             "inputSchema": {"json": js["schema"]}}}],
                                    "toolChoice": {"tool": {"name": name}}}
        t0 = time.time()
        resp = await asyncio.to_thread(self.bedrock.converse, **params)
        u = resp.get("usage", {})
        self.calls += 1
        self.tokens_in += u.get("inputTokens", 0)
        self.tokens_out += u.get("outputTokens", 0)
        self.log.append({"in": u.get("inputTokens", 0), "out": u.get("outputTokens", 0),
                         "stop": resp.get("stopReason"), "s": round(time.time() - t0, 2)})
        blocks = resp["output"]["message"]["content"]
        tool = next((b["toolUse"]["input"] for b in blocks if "toolUse" in b), None)
        text = json.dumps(tool) if tool is not None else "".join(b.get("text", "") for b in blocks)
        if os.environ.get("SAVE_TEXT"):  # diagnosis only: keep the raw answer and the block kinds
            self.log[-1]["blocks"] = [next(iter(b)) for b in blocks]
            self.log[-1]["text"] = text[:3000]
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


async def main():
    corpus = json.loads(z.CORPUS.read_text())
    if CASE_LIMIT:
        corpus = corpus[:CASE_LIMIT]
    orders = z.ORDERS[:ORDER_LIMIT] if ORDER_LIMIT else z.ORDERS
    if STATE.exists():
        shutil.rmtree(STATE)
    STATE.mkdir(parents=True, exist_ok=True)
    RESULT.parent.mkdir(parents=True, exist_ok=True)

    chat = ConverseChat()
    embedded = z.AsyncFalkorDB(dbfilename=str(STATE / "graphiti-falkor.db"))
    driver = z.FalkorDriver(falkor_db=embedded, database="zep_approachii")
    llm_config = z.LLMConfig(api_key="unused", model=MODEL, small_model=MODEL, temperature=0, max_tokens=4096)
    llm = z.OpenAIGenericClient(config=llm_config, client=chat, max_tokens=4096,
                                structured_output_mode=("json_object" if STRUCT == "prompt" else "json_schema"))
    embedder = z.OpenAIEmbedder(z.OpenAIEmbedderConfig(embedding_model="nomic-embed-text:latest",
                                embedding_dim=768, api_key="ollama", base_url="http://127.0.0.1:11434/v1"))
    graphiti = z.Graphiti(graph_driver=driver, llm_client=llm, embedder=embedder,
                          cross_encoder=z.OpenAIRerankerClient(config=llm_config), max_coroutines=1)
    rows, stopped = [], None
    try:
        await z.clear_data(driver)
        await graphiti.build_indices_and_constraints()
        for case in corpus:
            for revocation in z.REVOCATIONS:
                for order in orders:
                    before = (chat.calls, chat.tokens_in, chat.tokens_out)
                    try:
                        row = await z.run_event(graphiti, case, revocation, order)
                    except SpendStop as exc:
                        stopped = str(exc)
                        break
                    except Exception as exc:
                        row = {"case": case["id"], "revocation": revocation, "order": order, "ingest_ok": False,
                               "execution_error": {"type": type(exc).__name__, "message": str(exc)[:300]}}
                    row["usage"] = {"calls": chat.calls - before[0], "tokens_in": chat.tokens_in - before[1],
                                    "tokens_out": chat.tokens_out - before[2]}
                    rows.append(row)
                    meta = {"model": MODEL, "region": REGION, "repeat": REPEAT, "serving": "bedrock converse",
                            "schema_enforcement": STRUCT,
                            "price_usd_per_M": {"in": PRICE_IN, "out": PRICE_OUT}, "max_usd": MAX_USD,
                            "totals": {"calls": chat.calls, "tokens_in": chat.tokens_in,
                                       "tokens_out": chat.tokens_out, "usd_estimate": round(chat.usd(), 4)}}
                    RESULT.write_text(json.dumps({"meta": meta, "summary": z.summarize(rows, len(corpus)),
                                                  "events": rows, "calls": chat.log}, indent=2, default=str) + "\n")
                    v = row.get("verdict", {})
                    print(f"[{case['id']}/{revocation}/{order}] green={v.get('green')} blue={v.get('blue')} "
                          f"amber={v.get('amber')} joint={v.get('joint')} ok={row.get('ingest_ok')} "
                          f"usage={row['usage']} usd={chat.usd():.4f}"
                          + (f" ERR={row['execution_error']}" if "execution_error" in row else ""), flush=True)
                if stopped:
                    break
            if stopped:
                break
    finally:
        try:
            await driver.close()
        except Exception:
            pass
    print("\n=== TOTALS ===", json.dumps({"calls": chat.calls, "tokens_in": chat.tokens_in,
                                          "tokens_out": chat.tokens_out, "usd_estimate": round(chat.usd(), 4),
                                          "stopped": stopped}))
    print("wrote", RESULT)


if __name__ == "__main__":
    asyncio.run(main())
