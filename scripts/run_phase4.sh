#!/bin/bash
# Phase 4 runs, one after another. Each step logs its own result; a failed step does not stop the next.
cd "c:/dev/LLM-as-judge/LLM as judge"
NV=$(grep '^JUDGE_MODEL=' .env | cut -d= -f2-)
OA=$(grep '^JUDGE_MODEL_ALT=' .env | cut -d= -f2-)
echo "== 4.1 make pairs"; uv run python -m scripts.make_pairs
echo "== 4.3 position pairs, NVIDIA judge"; uv run python -m scripts.run_pairwise --pair-type position --model "$NV"
echo "== 4.3 position pairs, OpenAI judge"; uv run python -m scripts.run_pairwise --pair-type position --model "$OA"
echo "== 4.5 self-pref pairs, NVIDIA judge"; uv run python -m scripts.run_pairwise --pair-type self_pref --model "$NV"
echo "== 4.5 self-pref pairs, OpenAI judge"; uv run python -m scripts.run_pairwise --pair-type self_pref --model "$OA"
echo "== results position bias"; uv run python -m scripts.position_bias --model "$NV"
uv run python -m scripts.position_bias --model "$OA" --out results/position_bias_openai.json
echo "== results self preference"; uv run python -m scripts.self_preference --judge-x "$OA" --judge-y "$NV"
echo "== 4.4 length bias"; uv run python -m scripts.length_bias --prompt report_v2 --model "$NV"
echo "== ALL DONE"
