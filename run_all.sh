#!/usr/bin/env bash
# Reproduce every number in the report. Usage: bash run_all.sh [backend] [model]
set -e
BE=${1:-anthropic}; MODEL=${2:-}
PY=${PY:-python}; M="$PY -m brminer"
MA=""; [ -n "$MODEL" ] && MA="--model $MODEL"
$M --backend heuristic mine --force | tail -2
cp data/records.jsonl data/records_heuristic.jsonl
$M --backend $BE $MA mine --force
$M --backend $BE $MA eval-triage
$M --backend $BE $MA report
