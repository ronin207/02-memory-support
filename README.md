# Losing Track of Sources: code and data

Code and data for the paper "Losing Track of Sources: Measuring and Preventing Revocation Errors in Agent Memory Systems" (ACM SAC 2027).

## Which folder do I need?

| I want to | Folder |
|---|---|
| reproduce the paper's results | `src/` |
| test my own memory system | `benchmark/` |

- `src/` holds the evaluations behind the paper: the experiment scripts for Graphiti, Mem0 and Cognee, and their stored results. `src/README.md` maps the results to scripts and result files, and lists what is missing.
- `benchmark/` holds the dataset (40 two-source cases) and the scoring tool. It runs without `src/`.

## Quick start

These commands need only Python 3. They use stored results and call no model.

    python3 src/analysis/run_all.py                    # recompute the paper's counts from the stored results
    python3 src/bedrock/analysis/table_larger_extractors.py  # recompute the 12-extractor table (Table 9)
    python3 benchmark/kit/run_kit.py replay --check  # re-score the stored screening runs
    python3 benchmark/dataset/validate_cases.py      # check the dataset

Running the experiments again needs a local Ollama server and one Python environment per memory system. The 12-extractor runs also need an AWS account with Amazon Bedrock. See `src/README.md`.
To test your own system, see `benchmark/kit/README.md`.
