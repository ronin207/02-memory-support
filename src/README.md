# Code and results of the paper's experiments

This folder holds the experiments of *Losing Track of Sources: Measuring and Preventing Revocation Errors in Agent Memory Systems* (ACM SAC 2027): the scripts, and the results they produced.

Each experiment gives a memory system two sources, A and B, revokes one of them, and checks two errors:

- a claim that only the revoked source supported is still there;
- a claim that the other source still supports is gone.

The dataset and scoring tool for testing another memory system are in `../benchmark/`.

## Check the paper's numbers

This needs only Python 3 and calls no model: it recomputes the numbers from the stored results. Run the commands from the repository root.

| Paper | Command | What you see |
|---|---|---|
| Table 5 | `python3 benchmark/kit/run_kit.py replay --check` | the table, and a PASS line for each system |
| Table 7 | `python3 src/recovery-check/rescore_recov_local.py src/recovery-check/results/recov_local_gemma3-12b_n48_j1_judge_dump.json` | what the model answered for each kind of support, per condition |
| Table 9 | `python3 src/bedrock/analysis/table_larger_extractors.py` | the table rows |
| Tables 5 to 8 and the counts in the text | `python3 src/analysis/check_paper_counts.py` | one line per count, then `PASS: 79, MISMATCH: 0, ERROR: 0, NOT-COMPUTABLE: 2` |

The Table 5 command uses a copy of the result files listed below, kept in `benchmark/kit/data/`. The last command also covers runs that are not in the paper; those lines say so. The two counts it cannot compute are explained under Known gaps.

## Folders

- `common-corpus/`: the 40 cases run on all three systems, the reader study, and the attribution test on Mem0.
- `mem0-cohorts/`: further Mem0 experiments, including the order test.
- `recovery-check/`: whether a model can tell from a merged note which source supported each claim.
- `bedrock/`: the experiments repeated with 12 other extractors on Amazon Bedrock.
- `analysis/`: the scripts that recompute the paper's counts.
- `requirements/`: the package versions for each memory system.
- `runs/`: the setup script. The other files there, and `HANDOFF.md`, are working notes that you do not need.
- `tools/`: helper scripts. `build_kit.py` builds the data files in `benchmark/kit/`.

## Where each result comes from

Paths are relative to this folder. In file names, `zep` means Graphiti, `approachii` marks the runs on the 40 cases, and `fresh` means a new Cognee store for each test.

| Paper result | Code | Result file |
|---|---|---|
| **§4.1.1, Table 5.** What remains and what is lost after a revocation, on all three systems | `common-corpus/run_zep_approachii.py` (Graphiti), `run_mem0_approachii.py`, `run_cognee_approachii_fresh.py` | `common-corpus/results/zep_approachii_result-llama318b.json`, `mem0_approachii_result-llama318b.json`, `cognee_approachii_fresh_result-llama318b.json` |
| **§4.1.1, Table 9.** The Table 5 experiment repeated with 12 extractors | `bedrock/run_mem0_screening_bedrock.py` (`run_stage.sh`), `run_graphiti_screening_bedrock.py` and `run_cognee_screening_bedrock.py` (`run_stage_system.sh`); table: `bedrock/analysis/table_larger_extractors.py` | `bedrock/results/*_screening-*-r1.json` |
| **§4.1.2, Table 6.** The reader study: a model answers questions from Graphiti's memory, and we count answers that still state the revoked claim | `common-corpus/run_nativereader.py`; labelling: `analyze_nativereader_reblind.py`, `build_strict_adjudication_sheet_v2.py`, `compose_strict_from_sheet.py`, `build_strict_baseline_sheet.py`, `analyze_nativereader_strict.py`; retest: `build_second_annotator_sheet.py`, `compose_second_annotator.py` | `common-corpus/results/nativereader_*` |
| **§4.1.2, retrieval controls.** Whole store as context; Graphiti's default search | `common-corpus/run_nativereader_fullctx.py`, `build_fullctx_blinded_sheet.py`, `compose_fullctx.py`; `run_nativereader_defaultsearch.py`, `analyze_defaultsearch_auto.py` | `common-corpus/results/nativereader_fullctx_*`, `nativereader_defaultsearch_*` |
| **§4.2.1.** Graphiti: where the revoked text remains | uses the Graphiti run of Table 5 | `common-corpus/results/zep_approachii_result-llama318b.json` |
| **§4.2.2.** Mem0: the order test, which adds the two sources in both orders | `mem0-cohorts/run_mem0_native_matrix_v3.py` | `mem0-cohorts/results/mem0_native_matrix_v3.json` |
| **§4.2.2.** Mem0: the order test repeated with 12 extractors, source A added first | `bedrock/run_mem0_repair_bedrock.py` (`run_stage_repair.sh`) (the runs without repair; the runs with repair are not in the paper) | `bedrock/results/mem0_repair-*-r1.json` |
| **§4.2.3, Table 7.** Whether the support can be recovered from a merged note | `recovery-check/recoverability_experiment.py`, `rescore_recov_local.py` | `recovery-check/results/recov_local_gemma3-12b_n48_j1_*.json` |
| **§4.2.4.** Claims that need both sources | `common-corpus/run_live_experiment_v3.py`, `verify_live_experiment_v3.py`; `classify_joint_survivors.py`, `classify_joint_survivors_fresh.py` | `common-corpus/results/live_graphiti_agt_cedar_v3*.json`, `joint_survivor_classification*.json`; the Table 5 result files |
| **§4.3.1, Table 8.** Attribution test: the source of each claim is recorded with Mem0's extracted records | `common-corpus/run_b_core_infer_true_binding.py` | `common-corpus/results/b_core_infer_true_binding.json` |
| **§4.3.1, Table 8.** Attribution test: the "Fixture-assisted" row | `mem0-cohorts/run_mem0_support_ledger_repair_v3.py` | `mem0-cohorts/results/mem0_support_ledger_repair_v3.json` |

## Run an experiment again

You need Python 3.12 and a running [Ollama](https://ollama.com) server. From the repository root:

    bash src/runs/setup_home.sh --all

This creates one Python environment per memory system in `src/envs/` and downloads the four local models. They are separate because the systems need different package versions.

**A new run overwrites the stored result file of the same name.** Copy the results first, or bring them back afterwards with `git restore src/common-corpus/results`.

To run the Table 5 experiment again:

    ORDER_LIMIT=1 src/envs/graphiti/bin/python src/common-corpus/run_zep_approachii.py
    ORDER_LIMIT=1 src/envs/mem0/bin/python src/common-corpus/run_mem0_approachii.py
    mv src/common-corpus/results/cognee_approachii_fresh_result-llama318b.json src/envs/
    ORDER_LIMIT=1 src/envs/cognee/bin/python src/common-corpus/run_cognee_approachii_fresh.py

`ORDER_LIMIT=1` adds source A before source B, as in the paper. The `mv` line is needed because the Cognee script continues from an existing result file, and skips every test that is already in it. Put `CASE_LIMIT=1` in front as well to try one case out of 40.

The wording of the stored memories can differ between runs, and an outcome can change with it.

For the other experiments, use the environment of the system that the script tests. The start of each script describes its settings. Two experiments need more:

- `recovery-check/` (Table 7): the script does not call a model itself. Import `build_cases` and `run` from `recoverability_experiment.py`, and pass `run` a function that takes a system prompt and a user prompt and returns the model's answer. Save what `run` returns as JSON, in a file whose name ends in `_judge_dump.json`, and score it with `rescore_recov_local.py`. The paper used 48 cases, the default seed, `gemma3:12b`, and one answer per question; `run` asks three times.
- `bedrock/`: also needs `boto3` (1.44.21 was used) and an AWS account with access to the models. These runs cost money.

The local models run at temperature zero. `ollama list` shows the digests, which should start with: `llama3.1:8b` 46e0c10c, `gemma3:12b` f4031aab, `mistral:latest` 6577803a, `nomic-embed-text` 0a109f42.

Run Ollama with its default settings. The Homebrew service sets `OLLAMA_FLASH_ATTENTION=1` and `OLLAMA_KV_CACHE_TYPE=q8_0`, which can change the answers.

## Labelling sheets

In the reader study, answers were labelled on shuffled sheets. The `*_KEYMAP_do-not-open.json` files say which case each row came from. Do not open them before labelling a sheet yourself.

## Known gaps

- No script is listed for the "Adapter, extraction off" row of Table 8.
- Two counts cannot be recomputed from this repository: the check of the reference rules in §4.2.4, which needs an external tool (`agt-cedar-lifecycle`), and the number of Graphiti stores whose node summary keeps the revoked identifier, which needs the database files.
- Two experiments cannot be run again from this repository alone. The retrieval controls of §4.1.2 read the databases that the reader study creates, so run the reader study first and update `common-corpus/results/nativereader_group_locations.json`. `run_live_experiment_v3.py` (§4.2.4) needs `agt-cedar-lifecycle`.
- Some script descriptions mention folders of an earlier workspace (`work/...`, `envs/...`).

## Runs that are not in the paper

| Run | Code | Result file |
|---|---|---|
| Mem0: filtering against deletion | `mem0-cohorts/run_mem0_filter_transition_v3.py` | `mem0-cohorts/results/mem0_filter_transition_v3.json` |
| Mem0: three sources and two-of-three | `mem0-cohorts/run_mem0_native_matrix_3src.py` | `mem0-cohorts/results/mem0_native_matrix_3src*.json`, `t2_mem0_native_matrix_3src_wb.json` |
| Mem0: paraphrased sources | `mem0-cohorts/run_mem0_native_matrix_para.py` | `mem0-cohorts/results/mem0_native_matrix_para.json` |
| Mem0: which branch suppresses the second writer | `mem0-cohorts/run_mem0_branchlog.py` | `mem0-cohorts/results/mem0_branchlog_summary.json`, `results/branchlog/*.sidecar.json` |
| Mem0: all cohorts pooled | `mem0-cohorts/analyze_native_cohorts.py` | `mem0-cohorts/results/analysis_native_cohorts.json` |
