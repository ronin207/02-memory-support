#!/usr/bin/env python3
"""Recompute the paper's table "Identifier screening repeated with 12 extractors" and the order-test sentence
of the Mem0 study from the saved result files. No model calls.

Eligibility follows the paper's rule: a case whose event fails in one revocation direction is ineligible in both.
"""
import collections, glob, json, os, re
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
NAMES = [("gemma-3-4b-it", "Gemma 3 4B"), ("ministral-3-8b-instruct", "Ministral 3 8B"), ("gemma-3-12b-it", "Gemma 3 12B"),
         ("gpt-oss-20b-1:0", "gpt-oss 20B"), ("gemma-3-27b-it", "Gemma 3 27B"), ("qwen3-32b-v1:0", "Qwen3 32B"),
         ("gpt-oss-120b-1:0", "gpt-oss 120B"), ("qwen3-235b-a22b-2507-v1:0", "Qwen3 235B"),
         ("mistral-large-3-675b-instruct", "Mistral Large 3"), ("v3.2", "DeepSeek V3.2"), ("glm-5", "GLM-5"), ("kimi-k2.5", "Kimi K2.5")]
short = lambda m: re.sub(r"^(bedrock/converse/)?[a-z\-]+\.", "", m)

def gated(system):
    out = {}
    for f in glob.glob(os.path.join(R, f"{system}_screening-*-r1.json")):
        d = json.load(open(f)); by = collections.defaultdict(dict)
        for e in d["events"]:
            by[e["case"]][e["revocation"]] = e
        good = [c for c, v in by.items() if len(v) == 2 and all(x.get("ingest_ok") and "verdict" in x for x in v.values())]
        n = lambda rev, cls, val: sum(1 for c in good if by[c][rev]["verdict"].get(cls) == val)
        out[short(d["meta"]["model"])] = dict(cases=len(good), events_run=len(d["events"]),
            remains_A=n("revoke_A", "blue", "leak"), remains_B=n("revoke_B", "amber", "leak"),
            lost_A=n("revoke_A", "green", "over_redaction"), lost_B=n("revoke_B", "green", "over_redaction"))
    return out

g, m, c = gated("graphiti"), gated("mem0"), gated("cognee")
order = {}
for f in glob.glob(os.path.join(R, "mem0_repair-*-r1.json")):
    d = json.load(open(f)); order[short(d["meta"]["model"])] = (d["summary"]["none"]["green_lost"], d["summary"]["none"]["eligible"])
print("Extractor | Graphiti eligible | remains del A | del B | Mem0 shared lost del A | Cognee shared lost | order test, A first (Mem0 study sentence)")
for key, name in NAMES:
    G, M, C = g[key], m[key], c[key]
    ge = f"{2*G['cases']}/80" if G["cases"] else "--"
    ga = f"{G['remains_A']}/{G['cases']}" if G["cases"] else "--"; gb = f"{G['remains_B']}/{G['cases']}" if G["cases"] else "--"
    co = f"{C['lost_A']+C['lost_B']}/{2*C['cases']}" if C["events_run"] == 80 else f"-- (only {C['events_run']} of 80 events run)"
    print(f"{name} | {ge} | {ga} | {gb} | {M['lost_A']}/{M['cases']} | {co} | {order[key][0]}/{order[key][1]}")
print("\nlowest order-test loss:", min(v[0] for v in order.values()), "| highest Mem0 screening loss:", max(v["lost_A"] for v in m.values()),
      "| Graphiti eligible range on the eight complete runs:", sorted(2*v["cases"] for v in g.values() if v["cases"] >= 30))

# Uniform form used in the paper: per system, eligible events of 80, events in which the revoked exclusive
# identifier remains and events in which the shared identifier is lost, both revocations pooled.
def cell(d, key, complete):
    v = d[key]
    if not complete(v):
        return "--  & --  & -- "
    return f"{2*v['cases']:<3} & {v['remains_A']+v['remains_B']:<3} & {v['lost_A']+v['lost_B']:<2}"
print("\nLaTeX rows (Graphiti | Mem0 | Cognee: eligible, remains, lost):")
for key, name in NAMES:
    print(f"    {name:<15} & {cell(g, key, lambda v: v['cases'] > 0)} & {cell(m, key, lambda v: True)} & {cell(c, key, lambda v: v['events_run'] == 80)} \\\\")
