# Losing Track of Sources: code and data

Code and data for the paper "Losing Track of Sources: Measuring and Preventing Revocation Errors in Agent Memory Systems" (ACM SAC 2027).

## Which folder do I need?

| I want to | Folder |
|---|---|
| reproduce the paper's results | `src/` |
| test my own memory system | `mem-support/` |

- `src/` holds the evaluations behind the paper: the experiment scripts for Graphiti, Mem0 and Cognee, and their stored results. `src/README.md` maps the results to scripts and result files, and lists what is missing.
- `mem-support/` holds the dataset (40 two-source cases) and the scoring tool. It runs without `src/`.

## Quick start

These commands need only Python 3. They use stored results and call no model.

    python3 src/analysis/run_all.py                    # recompute the paper's counts from the stored results
    python3 mem-support/kit/run_kit.py replay --check  # re-score the stored screening runs
    python3 mem-support/dataset/validate_cases.py      # check the dataset

Running the experiments again needs a local Ollama server and one Python environment per memory system. See `src/README.md`.
To test your own system, see `mem-support/kit/README.md`.
