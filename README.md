# Losing Track of Sources: code and data

Code and data for the paper "Losing Track of Sources: Measuring and Preventing Revocation Errors in Agent Memory Systems" (ACM SAC 2027).

## Folders

- `src/`: the evaluations behind the paper. It holds the experiment scripts for Graphiti, Mem0 and Cognee and their stored results. Start here to reproduce the paper.
- `benchmark/`: the dataset (40 two-source cases) and a scoring tool. Start here to test another memory system. It runs without `src/`.

## Quick start

These commands need only Python 3. They use stored results and call no model.

    python3 src/analysis/check_paper_counts.py               # check the paper's counts against the stored results
    python3 src/bedrock/analysis/table_larger_extractors.py  # print Table 9
    python3 benchmark/kit/run_kit.py replay --check          # print Table 5
    python3 benchmark/dataset/validate_cases.py              # check the dataset

## Going further

Running the experiments again needs a local Ollama server and one Python environment per memory system. The 12-extractor runs also need an AWS account with Amazon Bedrock. See `src/README.md`.

To test another memory system, see `benchmark/kit/README.md`.
