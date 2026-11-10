"""
Turn bench results into one report: evals/reports/bench.json (every number) and bench.md (readable).

    python -m evals.bench.report

Reads whatever result files exist in evals/results/bench/, so it can be rerun at any point.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict

from evals.bench.common import EXTERNAL, REPORTS, RESULTS, ROOT, read_jsonl, read_results
from evals.bench.datasets import load_set
from evals.bench.stats import agreement, bootstrap_diff, mcnemar, percentile, wilson
from stack_sage.judge.cr import get_cr

LEVEL_ORDER = ["0", "1", "2", "3", "Corner Case"]
LEVEL_NAME = {"0": "Level 0", "1": "Level 1", "2": "Level 2", "3": "Level 3", "Corner Case": "Corner case"}


def _rows(tag: str) -> list[dict]:
    return read_results(RESULTS / f"{tag}.jsonl")


def _acc(rows: list[dict]) -> dict:
    n = len(rows)
    k = sum(1 for r in rows if r["correct"])
    lo, hi = wilson(k, n)
    return {"n": n, "correct": k, "accuracy": round(k / n, 4) if n else 0, "ci95": [round(lo, 4), round(hi, 4)]}


def _group(rows: list[dict], key, order: list[str] | None = None, min_n: int = 1) -> list[dict]:
    g: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        for k in key(r):
            g[k].append(r)
    out = [{"group": k, **_acc(v)} for k, v in g.items() if len(v) >= min_n]
    if order:
        out.sort(key=lambda x: order.index(x["group"]) if x["group"] in order else 99)
    else:
        out.sort(key=lambda x: (x["accuracy"], -x["n"]))
    return out


def _set_summary(rows: list[dict]) -> dict:
    if not rows:
        return {}
    ov = [r["rule_overlap"] for r in rows if r.get("rule_overlap")]
    gold = sum(o["gold"] for o in ov)
    hit = sum(o["hit"] for o in ov)
    cited = sum(o["cited"] for o in ov)
    costs = [r["total_cost_usd"] for r in rows]
    return {
        **_acc(rows),
        "invented_citation_answers": sum(1 for r in rows if r["bad_citations"]),
        "asked_for_clarification": sum(1 for r in rows if r.get("clarified")),
        "declined_out_of_scope": sum(1 for r in rows if r.get("scope") not in (None, "rules")),
        "errors": sum(1 for r in rows if r.get("error")),
        "second_pass_rate": round(sum(1 for r in rows if (r.get("passes") or 1) > 1) / len(rows), 3),
        "citation_recall": round(hit / gold, 3) if gold else None,
        "citation_precision": round(hit / cited, 3) if cited else None,
        "cost_per_question_usd": round(sum(costs) / len(costs), 5),
        "cost_total_usd": round(sum(costs), 3),
    }


def _review(tag: str, rows: list[dict]) -> dict:
    rev = {r["id"]: r for r in read_jsonl(RESULTS / f"review-{tag}.jsonl")}
    if not rev:
        return {}
    misses = [r for r in rows if not r["correct"]]
    verdicts = Counter(rev[r["id"]]["verdict"] for r in misses if r["id"] in rev)
    ambiguous = {r["id"] for r in misses if r["id"] in rev and rev[r["id"]]["verdict"] == "ambiguous"}
    rescued = {r["id"] for r in misses if r["id"] in rev and rev[r["id"]]["bot_correct"] and r["id"] not in ambiguous}
    pool = [r for r in rows if r["id"] not in ambiguous]
    k = sum(1 for r in pool if r["correct"] or r["id"] in rescued)
    lo, hi = wilson(k, len(pool))
    return {
        "reviewed": sum(verdicts.values()),
        "misses": len(misses),
        "verdicts": dict(verdicts),
        "adjusted": {"n": len(pool), "correct": k, "accuracy": round(k / len(pool), 4) if pool else 0, "ci95": [round(lo, 4), round(hi, 4)]},
        "note": "Adjusted accuracy drops ambiguous questions and counts misses the reviewer found correct under current rules (grader errors, outdated or wrong gold answers). The reviewer is a model; see the spot-check sample.",
    }


def _speed(rows: list[dict]) -> dict:
    if not rows:
        return {}
    lat = [r["latency_s"] for r in rows if not r.get("error")]
    stages = defaultdict(list)
    for r in rows:
        for k, v in (r.get("timing_s") or {}).items():
            stages[k].append(v)
    return {
        "n": len(lat),
        "mean_s": round(sum(lat) / len(lat), 2),
        "p50_s": round(percentile(lat, 50), 2),
        "p90_s": round(percentile(lat, 90), 2),
        "p95_s": round(percentile(lat, 95), 2),
        "max_s": round(max(lat), 2),
        "stages_p50_s": {k: round(percentile(v, 50), 2) for k, v in stages.items()},
        "stages_p95_s": {k: round(percentile(v, 95), 2) for k, v in stages.items()},
        "cost_per_question_usd": round(sum(r["total_cost_usd"] for r in rows) / len(rows), 5),
    }


def _paired(a_rows: list[dict], b_rows: list[dict], name: str, a_name: str, b_name: str) -> dict:
    b = {r["id"]: r["correct"] for r in b_rows}
    ids = [r["id"] for r in a_rows if r["id"] in b]
    if not ids:
        return {}
    a = {r["id"]: r["correct"] for r in a_rows}
    xa, xb = [a[i] for i in ids], [b[i] for i in ids]
    lo, hi = bootstrap_diff(xa, xb)
    return {
        "name": name,
        "n": len(ids),
        a_name: round(sum(xa) / len(ids), 4),
        b_name: round(sum(xb) / len(ids), 4),
        "difference": round((sum(xa) - sum(xb)) / len(ids), 4),
        "difference_ci95": [round(lo, 4), round(hi, 4)],
        **mcnemar(xa, xb),
        "agreement": agreement(xa, xb),
    }


def _card_swap(base: list[dict], var: list[dict]) -> dict:
    if not var:
        return {}
    b = {r["id"]: r["correct"] for r in base}
    groups: dict[str, list[bool]] = defaultdict(list)
    for r in var:
        if r.get("variant_of") in b:
            groups[r["variant_of"]].append(r["correct"])
    groups = {k: [b[k]] + v for k, v in groups.items()}
    if not groups:
        return {}
    consistent = sum(1 for v in groups.values() if len(set(v)) == 1)
    flat = [x for v in groups.values() for x in v]
    return {
        "questions": len(groups),
        "versions_per_question": round(len(flat) / len(groups), 2),
        "consistent_questions": consistent,
        "consistency": round(consistent / len(groups), 4),
        "accuracy_original": round(sum(v[0] for v in groups.values()) / len(groups), 4),
        "accuracy_swapped": round(sum(x for v in groups.values() for x in v[1:]) / max(1, len(flat) - len(groups)), 4),
    }


def _coverage() -> dict:
    cr = get_cr()
    rules: set[str] = set()
    for name in ("rulesguru", "rulings", "inhouse", "inhouse-final"):
        try:
            items = load_set(name)
        except Exception:
            continue
        for it in items:
            for r in it.get("refs", []) + ([it["gap_rule"]] if it.get("gap_rule") else []):
                m = re.match(r"(\d{3}\.\d+)", r)
                if m and cr.exists(m.group(1)):
                    rules.add(m.group(1))
                elif re.fullmatch(r"\d{3}", r.split("/")[0]) and r.split("/")[0] in cr.sections:
                    rules.add(r.split("/")[0] + ".1")
    numbered = {r for r in cr.rules if re.fullmatch(r"\d{3}\.\d+", r)}
    kw = {r for r in numbered if r.startswith(("701.", "702.")) and r not in ("701.1", "702.1")}
    secs = {r[:3] for r in rules}
    return {
        "sections": [len(secs), len(cr.sections)],
        "numbered_rules": [len(rules & numbered), len(numbered)],
        "keyword_rules": [len(rules & kw), len(kw)],
        "uncovered_sections": sorted(f"{s} {cr.sections[s]}" for s in cr.sections if s not in secs),
    }


def build() -> dict:
    cr = get_cr()
    rg = _rows("rg-full")
    rul = _rows("rulings")
    inh = _rows("inhouse")
    fin = _rows("inhouse-final")
    rep: dict = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "judge": {"model": "gpt-5.4-mini", "effort": "low", "planner": "gpt-4.1-mini", "rules_effective": cr.effective_date},
        "sets": {},
    }
    if rg:
        rep["sets"]["rulesguru"] = {
            **_set_summary(rg),
            "by_level": _group(rg, lambda r: [r["level"]], LEVEL_ORDER),
            "by_complexity": _group(rg, lambda r: [r["complexity"]], ["Simple", "Intermediate", "Complicated"]),
            "by_tag": _group(rg, lambda r: r["tags"], min_n=20),
            "review": _review("rg-full", rg),
        }
    if rul:
        rep["sets"]["rulings"] = {
            **_set_summary(rul),
            "by_chapter": _group(rul, lambda r: [_chapter(r["category"])]),
            "by_kind": _group(rul, lambda r: ["answer in card text" if r["level"] == "easy" else "needs the rules"]),
            "review": _review("rulings", rul),
        }
    for name, rows in (("inhouse", inh), ("inhouse_final", fin)):
        if rows:
            rep["sets"][name] = {**_set_summary(rows), "by_category": _group(rows, lambda r: [r["category"]])}

    trust: dict = {}
    reg = read_jsonl(RESULTS / "regrade-rg-full.jsonl")
    if reg:
        trust["second_grader"] = {"model": "gpt-5.4-mini", **agreement([g["first"] for g in reg], [g["second"] for g in reg])}
    rep_rows = _rows("rg-repeat")
    if rep_rows and rg:
        trust["repeatability"] = _paired(rg, rep_rows, "same judge, run twice", "run_1", "run_2")
    var = _rows("rg-variants")
    if var and rg:
        trust["card_swap"] = _card_swap(rg, var)
    rep["trust"] = trust

    comps = []
    for tag, name, label in (("cmp-bare", "judge vs the same model with no card data or rules lookup", "bare_model"),
                             ("cmp-medium", "low (default) vs medium reasoning effort", "medium_effort")):
        other = _rows(tag)
        if other and rg:
            comps.append(_paired(rg, other, name, "judge", label))
    rep["comparisons"] = [c for c in comps if c]
    rep["previous_agent"] = {"accuracy": 0.8654, "n": 104, "set": "in-house v1 dev", "source": "evals/results/baseline-dev-g3.json"}
    rep["speed"] = _speed(_rows("speed"))
    rep["coverage"] = _coverage()
    ledger = ROOT / ".overnight" / "spend-bench.json"
    spend = json.loads(ledger.read_text()) if ledger.exists() else {}
    rep["spend_usd"] = round(spend.get("usd", 0), 2)
    # Example misses quote RulesGuru text, so they go next to the raw data, not into the committed report.
    (EXTERNAL / "bench_examples.json").write_text(json.dumps(_examples(rg), indent=1, ensure_ascii=False))
    return rep


def _chapter(area: str) -> str:
    num = area.split()[0].split("/")[0]
    names = {"1": "Game concepts", "3": "Card types", "5": "Turn structure", "7": "Additional rules", "8": "Multiplayer"}
    if num.startswith("701"):
        return "Keyword actions (701)"
    if num.startswith("702"):
        return "Keyword abilities (702)"
    return f"{names.get(num[0], 'Other')} ({num[0]}xx)"


def _examples(rg: list[dict], k: int = 12) -> list[dict]:
    """A few reviewed misses for the report, with links back to RulesGuru."""
    rev = {r["id"]: r for r in read_jsonl(RESULTS / "review-rg-full.jsonl")}
    items = {i["id"]: i for i in load_set("rulesguru")} if rg else {}
    out = []
    for r in rg:
        v = rev.get(r["id"])
        if r["correct"] or not v or v["confidence"] != "high":
            continue
        it = items[r["id"]]
        out.append({
            "id": r["id"], "url": it["url"], "level": it["level"], "tags": it["tags"][:3],
            "question": it["question"], "gold": it["gold"][:400], "judge": r["answer"]["ruling"][:400],
            "verdict": v["verdict"], "review": v["explanation"],
        })
    by_v: dict[str, list[dict]] = defaultdict(list)
    for e in out:
        by_v[e["verdict"]].append(e)
    picked = []
    for v in ("judge_wrong", "gold_outdated", "grader_error", "gold_wrong"):
        picked += by_v.get(v, [])[: (6 if v == "judge_wrong" else 2)]
    return picked[:k]


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f}%"


def _ci(s: dict) -> str:
    return f"{_pct(s['accuracy'])} ({100 * s['ci95'][0]:.1f}–{100 * s['ci95'][1]:.1f})"


def markdown(rep: dict) -> str:
    L = [f"# Stack Sage Bench report ({rep['generated_at']})", ""]
    j = rep["judge"]
    L += [f"Judge: {j['model']} at {j['effort']} reasoning effort, planner {j['planner']}, Comprehensive Rules effective {j['rules_effective']}. Total benchmark spend: ${rep['spend_usd']:.2f}.", ""]
    L += ["## Accuracy", "", "| Set | Questions | Accuracy (95% CI) | Adjusted after review | Invented rule numbers |", "|---|---|---|---|---|"]
    names = {"rulesguru": "RulesGuru (independent)", "rulings": "Official rulings, gap set", "inhouse": "In-house v1 + hard dev", "inhouse_final": "In-house hard held-out (frozen)"}
    for k, s in rep["sets"].items():
        adj = s.get("review", {}).get("adjusted")
        L.append(f"| {names.get(k, k)} | {s['n']} | {_ci(s)} | {_ci(adj) if adj else '—'} | {s['invented_citation_answers']} |")
    rg = rep["sets"].get("rulesguru")
    if rg:
        L += ["", "### RulesGuru by difficulty", "", "| Level | Questions | Accuracy (95% CI) |", "|---|---|---|"]
        L += [f"| {LEVEL_NAME.get(g['group'], g['group'])} | {g['n']} | {_ci(g)} |" for g in rg["by_level"]]
        L += ["", "### RulesGuru by topic (tags with 20+ questions, weakest first)", "", "| Topic | Questions | Accuracy (95% CI) |", "|---|---|---|"]
        L += [f"| {g['group']} | {g['n']} | {_ci(g)} |" for g in rg["by_tag"]]
        if rg.get("review"):
            rv = rg["review"]
            L += ["", "### What the misses were", "", f"{rv['reviewed']} of {rv['misses']} misses reviewed: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in sorted(rv["verdicts"].items(), key=lambda x: -x[1])) + ".", "", rv["note"]]
    if rep.get("trust"):
        t = rep["trust"]
        L += ["", "## Can the numbers be trusted?", ""]
        if "second_grader" in t:
            g = t["second_grader"]
            L.append(f"- **Second grader** ({g['model']}) on {g['n']} answers: agrees {_pct(g['agreement'])} of the time, Cohen's kappa {g['kappa']}.")
        if "repeatability" in t:
            r = t["repeatability"]
            L.append(f"- **Repeatability**: the same {r['n']} questions run twice: {_pct(r['run_1'])} vs {_pct(r['run_2'])}; {r['only_first_correct'] + r['only_second_correct']} answers changed correctness ({_pct((r['only_first_correct'] + r['only_second_correct']) / r['n'])}).")
        if "card_swap" in t:
            c = t["card_swap"]
            L.append(f"- **Card-swap consistency**: {c['questions']} questions asked with different but equivalent cards ({c['versions_per_question']} versions each): the judge was equally right or wrong on every version for {_pct(c['consistency'])} of them.")
    if rep.get("comparisons"):
        L += ["", "## Comparisons (same questions, paired)", "", "| Comparison | Questions | Judge | Other | Difference (95% CI) | p (McNemar) |", "|---|---|---|---|---|---|"]
        for c in rep["comparisons"]:
            other = [k for k in c if k not in ("name", "n", "judge", "difference", "difference_ci95", "only_first_correct", "only_second_correct", "p_value", "agreement")][0]
            L.append(f"| {c['name']} | {c['n']} | {_pct(c['judge'])} | {_pct(c[other])} | {100 * c['difference']:+.1f} pts ({100 * c['difference_ci95'][0]:+.1f} to {100 * c['difference_ci95'][1]:+.1f}) | {c['p_value']} |")
        pa = rep["previous_agent"]
        L.append(f"\nThe previous general-purpose agent scored {_pct(pa['accuracy'])} on the {pa['n']}-question {pa['set']} set (not re-run).")
    if rep.get("speed"):
        s = rep["speed"]
        L += ["", "## Speed and cost (standard tier, one question at a time)", "", f"{s['n']} questions: median {s['p50_s']} s, 90th percentile {s['p90_s']} s, 95th percentile {s['p95_s']} s, slowest {s['max_s']} s.", "", "| Stage | Median | 95th percentile |", "|---|---|---|"]
        L += [f"| {k} | {v} s | {s['stages_p95_s'].get(k, '—')} s |" for k, v in s["stages_p50_s"].items()]
        if rg:
            L.append(f"\nCost per question: ${s['cost_per_question_usd']:.4f} at standard prices; ${rg['cost_per_question_usd']:.4f} on the half-price flex tier used for the accuracy runs.")
    cov = rep["coverage"]
    L += ["", "## Coverage of the Comprehensive Rules", "", f"Across all sets, questions exercise {cov['sections'][0]} of {cov['sections'][1]} sections, {cov['numbered_rules'][0]} of {cov['numbered_rules'][1]} numbered rules and {cov['keyword_rules'][0]} of {cov['keyword_rules'][1]} keyword rules.", "", "Sections with no question: " + ", ".join(cov["uncovered_sections"]) + "."]
    L += ["", "---", "RulesGuru questions are used for non-commercial measurement with attribution (rulesguru.org, by Isaac King). Official rulings are from Wizards of the Coast via Scryfall."]
    return "\n".join(L) + "\n"


def main() -> None:
    rep = build()
    (REPORTS / "bench.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    (REPORTS / "bench.md").write_text(markdown(rep))
    print(markdown(rep)[:3000])


if __name__ == "__main__":
    main()
