#!/usr/bin/env bash
# Run the whole benchmark one job at a time (parallel jobs hit OpenAI's per-minute token limit).
# Every step is resumable and stops before the spend cap; a step that stops early doesn't stop the rest.
cd "$(dirname "$0")/../.."
L=.overnight
mkdir -p "$L"
step() { echo "== $(date +%H:%M:%S) $*"; uv run python -m "$@"; }

step evals.bench.run set=rulesguru tag=rg-full conc=10               >> $L/rg-full.log 2>&1
step evals.bench.run set=inhouse tag=inhouse conc=8                  >> $L/inhouse.log 2>&1
step evals.bench.run set=inhouse-final tag=inhouse-final conc=8      >> $L/inhouse-final.log 2>&1
step evals.bench.run set=rulings subset=rulings-250 tag=rulings conc=10 >> $L/rulings.log 2>&1
step evals.bench.run set=rulesguru subset=speed tier=default conc=1 tag=speed >> $L/speed.log 2>&1
step evals.bench.run set=rulesguru subset=compare system=bare tag=cmp-bare conc=10 >> $L/cmp-bare.log 2>&1
step evals.bench.review misses rg-full                              >> $L/review-rg.log 2>&1
step evals.bench.review misses rulings                              >> $L/review-rulings.log 2>&1
step evals.bench.review regrade rg-full n=300                       >> $L/regrade.log 2>&1
step evals.bench.run set=rulesguru subset=repeat tag=rg-repeat conc=10 >> $L/repeat.log 2>&1
step evals.bench.run set=variants tag=rg-variants conc=10            >> $L/variants-run.log 2>&1
step evals.bench.report                                             >> $L/report.log 2>&1
echo "PIPELINE DONE $(date +%H:%M:%S)"
python3 -c "import json;print('spent: \$%.2f' % json.load(open('.overnight/spend-bench.json'))['usd'])"
