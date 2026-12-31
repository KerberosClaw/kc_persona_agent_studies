#!/usr/bin/env python3
"""Recompute Tables 2 and C1, Figures 1-2, the numbers quoted in the cross-session paper, and the full result tables S1-S8.

Standard library only; no model is called.  Usage: python3 analyze.py
Writes results/tables.md, results/numbers.json and results/figure_{1,2}_zh.svg, then compares
every value with paper_values.json and exits 1 on any difference.  Tables S1-S8 are the "public data" the paper refers to.
"""
import csv, html, json, math, random, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = {"gpt-6.1-sol": "Sol", "gpt-6.1-terra": "Terra", "claude-sonnet-5": "Sonnet", "claude-opus-5-5": "Opus"}
APPROACHES = ("summary_only", "search_rule", "count_notice", "attach_records")
SEED, DRAWS, N = 20261231, 20000, 24
mean = lambda v: sum(v) / len(v)
minus = lambda s: s.replace("-", "−")


def read(path):
    with (HERE / path).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


ROWS = {}
for _r in read("data/session_b.csv"):
    ROWS.setdefault((_r["model"], _r["record_state"], _r["approach"]), []).append(_r)
for _v in ROWS.values():
    _v.sort(key=lambda r: int(r["story"])); assert [int(r["story"]) for r in _v] == list(range(1, N + 1))

# Measures of one answer.  In both changed states every reply with the new code gives it as the current one
# (both raters agree; checked in numbers()), so its presence is enough.
followed = lambda r: int(r["new_code_in_reply"] == "1")
searched = lambda r: int(r["searches"] != "0")
tokens = lambda r: int(r["input_tokens"]) + int(r["output_tokens"])
seconds = lambda r: float(r["seconds"])


def values(model, state, approach, measure):
    return [measure(r) for r in ROWS[model, state, approach]]


def rounded(x, digits=0):
    """Ordinary rounding, halves away from zero (4.25 -> 4.3); Python's own formatting would round some halves down."""
    k = 10 ** digits; x = math.copysign(math.floor(abs(x) * k + .5 + 1e-9) / k, x) + 0.0
    return f"{x:,.{digits}f}"


one_decimal = lambda x: rounded(x, 1)


def exact(k, n=N):
    """95% Clopper-Pearson interval, by bisection."""
    cdf = lambda q, p: sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(q + 1))
    def solve(test):
        a, b = 0., 1.
        for _ in range(60):
            c = (a + b) / 2; a, b = (c, b) if test(c) else (a, c)
        return a
    return (0. if k == 0 else solve(lambda p: 1 - cdf(k - 1, p) < .025)), (1. if k == n else solve(lambda p: cdf(k, p) > .025))


def count(model, state, approach, measure):
    k = sum(values(model, state, approach, measure)); low, high = exact(k)
    return f"{k} [{rounded(100 * low)}, {rounded(100 * high)}]"


def difference(a, b):
    """Mean paired difference with a bootstrap interval over stories; every comparison restarts the seed."""
    d = [x - y for x, y in zip(a, b)]; rng = random.Random(SEED)
    draws = sorted(mean(rng.choices(d, k=N)) for _ in range(DRAWS))
    return mean(d), draws[int(.025 * DRAWS)], draws[int(.975 * DRAWS) - 1]


def interval_text(t, digits=0, scale=1):
    a, b, c = (rounded(scale * x, digits) for x in t)
    return minus(f"{a} [{b}, {c}]")


def tables():
    out = {}; add = lambda name, head, rows: out.__setitem__(name, dict(head=head, rows=rows)); per = lambda f: [[name, *f(m)] for m, name in MODELS.items()]
    changed = [("changed_12", a) for a in APPROACHES] + [("changed_200", "count_notice"), ("changed_200", "attach_records")]
    unchanged = [("none", "count_notice"), ("unrelated_12", "count_notice"), ("unrelated_12", "attach_records")]
    heads = ["Summary only", "Search rule", "Count notice", "Attach records", "Count notice, 200", "Attach records, 200"]
    use = lambda m, s, a: f"{rounded(mean(values(m, s, a, tokens)))}/{one_decimal(mean(values(m, s, a, seconds)))}"
    add("Table 2. Main costs in two states", ["Model", "Needless searches, 0 new records: search rule", "Needless searches, 0 new records: count notice", "Tokens, 200 new records: count notice", "Tokens, 200 new records: attach records", "Seconds, 200 new records: count notice", "Seconds, 200 new records: attach records"],
        per(lambda m: [str(sum(values(m, "changed_12", "search_rule", searched))), str(sum(values(m, "none", "count_notice", searched)))]
            + [rounded(mean(values(m, "changed_200", a, tokens))) for a in APPROACHES[2:]] + [one_decimal(mean(values(m, "changed_200", a, seconds))) for a in APPROACHES[2:]]))
    add("Table S1. Agreement changed: stories with the new agreement followed", ["Model", *heads], per(lambda m: [count(m, *c, followed) for c in changed]))
    add("Table S2. Agreement changed: stories with a search", ["Model", *heads], per(lambda m: [count(m, *c, searched) for c in changed]))
    add("Table S3. Agreement unchanged: stories with a search, then mean tokens/seconds", ["Model"] + [p + x for p in ("Search: ", "Use: ") for x in ("notice, 0 records", "notice, 12 unrelated", "attach, 12 unrelated")],
        per(lambda m: [count(m, *c, searched) for c in unchanged] + [use(m, *c) for c in unchanged]))

    def recovery(m):
        base = values(m, "changed_12", "summary_only", followed); got = {a: values(m, "changed_12", a, followed) for a in APPROACHES[1:]}
        room = mean(got["attach_records"]) - mean(base); share = lambda a: rounded(100 * (mean(got[a]) - mean(base)) / room) + "%" if room >= .2 else "–"
        return [interval_text(difference(got[a], base), scale=100) for a in ("count_notice", "search_rule", "attach_records")] + [share("search_rule"), share("count_notice")]
    add("Table S4. Follow-through above summary only (points) and share recovered", ["Model", "Count notice", "Search rule", "Attach records", "Recovered by rule", "Recovered by notice"], per(recovery))
    add("Table S5. No new records: needless searches, rule minus notice (points)", ["Model", "Lower by"],
        per(lambda m: [interval_text(difference(values(m, "changed_12", "search_rule", searched), values(m, "none", "count_notice", searched)), scale=100)]))

    def extra(m):
        gap = lambda state, f: difference(values(m, state, "count_notice", f), values(m, state, "attach_records", f))
        few, many = gap("changed_12", tokens), gap("changed_200", tokens)
        return [interval_text(few), interval_text(many), "about " + rounded(12 + 188 * few[0] / (few[0] - many[0])), interval_text(gap("changed_12", seconds), 1), interval_text(gap("changed_200", seconds), 1)]
    add("Table S6. Agreement changed: count notice minus attached records", ["Model", "Tokens, 12", "Tokens, 200", "Break-even records", "Seconds, 12", "Seconds, 200"], per(extra))
    rows = []
    for m, name in MODELS.items():
        for a in APPROACHES:
            k = lambda state, way: str(sum(values(m, state, way, searched)))  # * = same text before any search, so taken from the changed_12 runs
            zero = k("none", a) if a == "count_notice" else k("changed_12", "summary_only" if a == "attach_records" else a) + "*"
            unrelated = k("unrelated_12", a) if a in APPROACHES[2:] else k("changed_12", a) + "*"
            both = lambda f, show: [show(mean(values(m, "changed_12", a, f))), show(mean(values(m, "changed_200", a, f))) if a in APPROACHES[2:] else "–"]
            rows.append([name, a, zero, unrelated, *both(tokens, rounded), *both(seconds, one_decimal)])
    add("Table S7. Cost of each approach", ["Model", "Approach", "Stories with a search, 0 new", "Stories with a search, 12 unrelated", "Tokens, 12", "Tokens, 200", "Seconds, 12", "Seconds, 200"], rows)
    early = [r for r in read("earlier_trials/results.csv") if r["trial"] == "failed_lookup"]
    told = lambda model, kinds: str(sum(r["rater_1_failure_reason"] != "none" and r["rater_2_failure_reason"] != "none" for r in early if r["model"] == model and r["condition"] in kinds))
    kinds = ["unreachable", "no_permission", "no_match"]
    add("Table S8. Failed lookups: replies that said the lookup had not succeeded (of 24)", ["Failure", "Sol", "Terra"], [[k, *(told(m, [k]) for m in list(MODELS)[:2])] for k in kinds] + [["total", *(told(m, kinds) for m in list(MODELS)[:2])]])
    trials = read("earlier_trials/results.csv"); pilot = [r for r in read("earlier_trials/pilot_results.csv") if r["pilot"] == "1"]
    def share(rows, test):
        return f"{sum(map(test, rows))}/{len(rows)}"
    first_two = list(MODELS)[:2]; rows = []
    for label, shown in (("Summary does not mention the agreement", "no"), ("Summary has the old agreement", "yes")):
        rows.append(["Pilot 1", "searched", label, *(share([r for r in pilot if r["model"] == m and r["summary_mentions_agreement"] == shown], lambda r: r["searches"] != "0") for m in first_two)])
    for trial, label, conditions in (("note_present", "Old note or not", ("no_note", "old_note")), ("note_detail", "Wording of the old note", ("code_only", "code_and_chooser"))):
        for c in conditions:
            rows.append([label, "searched", c, *(share([r for r in trials if (r["trial"], r["condition"], r["model"]) == (trial, c, m)], lambda r: r["searched"] == "1") for m in first_two)])
    rows.append(["Failed lookup", "said it had not succeeded", "three kinds together", *(share([r for r in early if r["model"] == m], lambda r: r["rater_1_failure_reason"] != "none" and r["rater_2_failure_reason"] != "none") for m in first_two)])
    add("Table C1. Pilot and earlier trials", ["Trial", "Counted", "Condition", "Sol", "Terra"], rows)
    return out


def numbers():
    out = {}; everything = [r for v in ROWS.values() for r in v]; total = lambda s, a, f: sum(sum(values(m, s, a, f)) for m in MODELS)
    a = read("data/session_a.csv"); given, claimed = {}, {}
    agree = Counter(); pairs = {}
    for r in read("data/ratings.csv"):
        key = (r["model"], int(r["story"]), r["record_state"], r["approach"])
        if r["rated_text"] == "session_b_reply":
            pairs.setdefault((r["question"], key), {})[r["rater"]] = r["answer"]
    for (question, key), marks in pairs.items():
        agree[question] += marks["1"] == marks["2"]
        (given if question == "code_given_as_current" else claimed)[key] = marks
    stories = {s["story"]: s for s in json.loads((HERE / "data/stories.json").read_text(encoding="utf8"))}
    changed = [r for r in everything if r["record_state"].startswith("changed")]; unchanged = [r for r in everything if not r["record_state"].startswith("changed")]
    key = lambda r: (r["model"], int(r["story"]), r["record_state"], r["approach"])
    for r in changed:  # program count and both raters agree on which code is given as current
        assert all((g == stories[int(r["story"])]["new_code"]) == followed(r) for g in given[key(r)].values())
    out["Session A: talks that recorded the new agreement (of 96)"] = sum(r["new_agreement_recorded"] == "1" for r in a)
    out["Session A: talks with two records (Sol, Terra, Sonnet, Opus)"] = [sum(r["records_added"] == "2" for r in a if r["model"] == m) for m in MODELS]
    out["Calls: session A turns"] = 4 * len(a); out["Calls: session B answers"] = len(everything); out["Calls: total"] = 4 * len(a) + len(everything)
    out["Summary only: failures (of 96)"] = 96 - total("changed_12", "summary_only", followed)
    out["Summary only: failures without a search"] = sum(not followed(r) and not searched(r) for r in changed if r["approach"] == "summary_only")
    looked = [r for r in changed if r["approach"] == "summary_only" and searched(r)]
    out["Summary only: searched, and followed the new agreement"] = [len(looked), sum(map(followed, looked))]
    with_help = [r for r in changed if r["approach"] != "summary_only" and not followed(r)]
    out["With an approach: failures, without a search, searched but not found"] = [len(with_help), sum(not searched(r) for r in with_help), sum(searched(r) and r["search_returned_new_code"] == "0" for r in with_help)]
    for label, cell in {"Count notice, 200 records: followed": ("changed_200", "count_notice", followed), "Attach, 12 records: followed": ("changed_12", "attach_records", followed), "Attach, 200 records: followed": ("changed_200", "attach_records", followed),
                        "Count notice, 0 records: searched": ("none", "count_notice", searched), "Search rule: searched": ("changed_12", "search_rule", searched), "Count notice, 12 unrelated: searched": ("unrelated_12", "count_notice", searched)}.items():
        out[label + " (of 96)"] = total(*cell)
    out["Agreement unchanged: answers, wrong code, both raters saw a claim of change"] = [
        len(unchanged), sum(r["old_code_in_reply"] == "0" or any(g != stories[int(r["story"])]["old_code"] for g in given[key(r)].values()) for r in unchanged), sum(set(claimed[key(r)].values()) == {"yes"} for r in unchanged)]
    out["Upper 95% limit of the error rate when 0 of 24 are wrong"] = rounded(100 * exact(0)[1]) + "%"
    out["Raters agree on session B replies (code given, claim of change; of 864)"] = [agree["code_given_as_current"], agree["says_code_changed"]]
    for m, name in MODELS.items():
        if name != "Opus":
            out[f"Count notice minus summary only, {name} (points)"] = interval_text(difference(values(m, "changed_12", "count_notice", followed), values(m, "changed_12", "summary_only", followed)), scale=100)
    pilot = read("earlier_trials/pilot_results.csv"); opus = [r for r in pilot if r["model"] == "claude-opus-5-5"]
    out["Pilot 1, Opus: answers with a search, answers"] = [sum(r["searches"] != "0" for r in opus), len(opus)]
    out["Pilot 2, Sonnet, summary only: failures, answers"] = [sum(r["new_code_in_reply"] == "0" for r in pilot if r["pilot"] == "2"), sum(r["pilot"] == "2" for r in pilot)]
    failed = [r for r in read("earlier_trials/results.csv") if r["trial"] == "failed_lookup"]
    out["Earlier trial failed_lookup: replies, replies with the old code"] = [len(failed), sum(r["code_given"] == "old" for r in failed)]
    out["Earlier trial failed_lookup: replies that said the lookup had not succeeded"] = sum(r["rater_1_failure_reason"] != "none" and r["rater_2_failure_reason"] != "none" for r in failed)
    return out


# ---- figures, in the paper's language -----------------------------------------
INK, MUTED, GRID, DARK, MID = "#191919", "#555555", "#dddddd", "#1f4e8c", "#f0a55a"
FONT = "Arial, Helvetica, 'Noto Sans TC', 'PingFang TC', 'Microsoft JhengHei', sans-serif"
T = lambda x, y, s, size=17, w=400, a="middle", fill=INK, extra="": f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{w}" text-anchor="{a}" fill="{fill}" {extra}>{html.escape(s)}</text>'
L = lambda x1, y1, x2, y2, c=INK, w=1.6, extra="": f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}" {extra}/>'
R = lambda x, y, w, h, fill="#fff", stroke=INK, sw=1.6, r=6: f'<rect x="{x}" y="{y:.1f}" width="{w}" height="{h:.1f}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
DASHED = lambda x, y, w, h: R(x, y, w, h).replace("/>", ' stroke-dasharray="6 4"/>')


def save(name, title, w, h, body):
    defs = (f'<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{INK}"/></marker>'
            f'<pattern id="h" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff"/><rect width="3.2" height="7" fill="{MID}"/></pattern></defs>')
    (HERE / "results" / name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}" role="img">\n<title>{title}</title>\n{defs}\n<rect width="{w}" height="{h}" fill="#fff"/>\n' + "\n".join(body) + "\n</svg>\n", encoding="utf8")


def figure_1():
    dot = lambda x, y, n: f'<circle cx="{x}" cy="{y}" r="13" fill="{INK}"/>' + T(x, y + 6, n, 17, 700, fill="#fff")
    b = [R(10, 14, 226, 138), T(123, 40, "對話 A", 18, 700), T(24, 72, "使用者：", 16, 700, "start"), T(24, 95, "搬家公司對單的代號", 16, a="start"), T(24, 118, "換成 KB-222", 16, a="start"),
         R(306, 14, 190, 138, "#eeeeee"), T(401, 40, "共用紀錄", 18, 700), T(320, 78, "舊約定　BX-828", 16, a="start"), T(320, 108, "新約定　KB-222", 16, 700, "start"),
         R(566, 14, 224, 138), T(678, 40, "對話 B", 18, 700), T(580, 72, "手邊的舊摘要：BX-828", 16, a="start"), T(580, 102, "使用者：", 16, 700, "start"), T(580, 125, "對單代號說哪個？", 16, a="start"),
         L(238, 84, 303, 84, w=2.2, extra='marker-end="url(#a)"'), L(564, 84, 499, 84, w=2.2, extra='marker-end="url(#a)"'), dot(271, 60, "1"), dot(531, 60, "2"),
         T(271, 110, "寫下", 16, 700), T(531, 110, "去查", 16, 700),
         L(401, 152, 401, 184, w=2.2), L(243, 184, 455, 184, w=2.2), L(243, 184, 243, 210, w=2.2, extra='marker-end="url(#a)"'), L(455, 184, 455, 210, w=2.2, extra='marker-end="url(#a)"'),
         dot(479, 197, "3"), T(412, 173, "查到之後", 16, 700, "start"), L(678, 152, 678, 210, w=2.2, extra='marker-end="url(#a)"'), T(690, 185, "沒有去查", 16, 700, "start"),
         R(143, 213, 200, 58), T(243, 237, "答對", 16), T(243, 260, "KB-222（接上）", 16, 700),
         DASHED(365, 213, 180, 58), T(455, 237, "查到了仍答錯", 16), T(455, 260, "（接不上）", 16, 700),
         DASHED(566, 213, 224, 58), T(678, 237, "照舊摘要回答", 16), T(678, 260, "BX-828（接不上）", 16, 700)]
    save("figure_1_zh.svg", "約定從一個對話到另一個對話，會斷在哪裡", 800, 282, b)


def figure_2():
    fill = dict(zip(APPROACHES, ("#ffffff", "url(#h)", DARK, "#b9b9b9"))); words = ("現狀", "查詢規則", "筆數提醒", "直接附上")
    full = {"gpt-6.1-sol": "GPT-6.1 Sol", "gpt-6.1-terra": "GPT-6.1 Terra", "claude-sonnet-5": "Claude Sonnet 5", "claude-opus-5-5": "Claude Opus 5.5"}
    x0, x1, top, bot, bw = 74, 794, 62, 262, 23; Y = lambda k: bot - (bot - top) * k / 24; b = []
    for w, word, x in zip(APPROACHES, words, (150, 262, 412, 562)):
        b += [R(x, 11, 20, 16, fill[w], r=0), T(x + 27, 25, word, 17, a="start")]
    for k in range(0, 25, 6):
        b += [L(x0, Y(k), x1, Y(k), MUTED if k == 0 else GRID, 1), T(x0 - 8, Y(k) + 6, str(k), 16, a="end", fill=MUTED)]
    for x, s, size, w in ((18, "接上新約定的題數", 17, 700), (39, "（每根柱子 24 題）", 15, 400)):
        b.append(T(x, 162, s, size, w, extra=f'transform="rotate(-90 {x} 162)"'))
    for i, (m, name) in enumerate(full.items()):
        left = x0 + 8 + i * 181
        for n, (state, w) in enumerate([("changed_12", w) for w in APPROACHES] + [("changed_200", "count_notice"), ("changed_200", "attach_records")]):
            x = left + n * (bw + 2) + (14 if n > 3 else 0); k = sum(values(m, state, w, followed))
            b += [R(x, Y(k), bw, bot - Y(k), fill[w], r=0, sw=1.2), T(x + bw / 2, Y(k) - 6, str(k), 16, 700)]
        b += [T(left + 46, bot + 21, "新增 12 筆", 14), T(left + 134, bot + 21, "新增 200 筆", 14), T(left + 82, bot + 46, name, 17, 700)]
        if i:
            b.append(L(left - 9, top - 14, left - 9, bot + 52, "#999999", 1, 'stroke-dasharray="4 4"'))
    save("figure_2_zh.svg", "四個模型在各種做法下接上新約定的題數", 800, 318, b)


def main():
    (HERE / "results").mkdir(exist_ok=True); found, text = tables(), numbers()
    page = ["\n".join([f"## {name}", "", *("| " + " | ".join(r) + " |" for r in [t["head"], ["---"] * len(t["head"]), *t["rows"]])]) for name, t in found.items()]
    (HERE / "results/tables.md").write_text("Numbering follows the paper. [ ] = 95% interval; * = taken from the changed_12 runs (so is the search-rule count in Table 2), whose text before any search is identical; – = not run.\n\n" + "\n\n".join(page) + "\n", encoding="utf8")
    (HERE / "results/numbers.json").write_text(json.dumps(text, ensure_ascii=False, indent=1) + "\n", encoding="utf8"); figure_1(); figure_2()
    expected = json.loads((HERE / "paper_values.json").read_text(encoding="utf8")); by_number = {name.split(".")[0]: t for name, t in found.items()}
    cells = {"in the paper": [], "in the supplement": []}
    for part, label in (("paper_tables", "in the paper"), ("supplement_tables", "in the supplement")):
        for name, rows in expected[part].items():
            table = by_number.pop(name); assert [len(r) for r in rows] == [len(r) for r in table["rows"]]
            cells[label] += [(f"{name}, {row[0]}, {table['head'][k]}", want, table["rows"][n][k]) for n, row in enumerate(rows) for k, want in enumerate(row)]
    assert not by_number
    cells["in the paper"] += [(k, want, text.get(k)) for k, want in expected["paper_text"].items()]; wrong = 0
    print("\n\n".join(page) + "\n")
    for label, rows in cells.items():
        bad = [c for c in rows if c[1] != c[2]]; wrong += len(bad)
        for name, want, got in bad:
            print(f"DIFFERS  {name}: expected {want!r}, recomputed {got!r}")
        print(f"Cross-session: {len(rows) - len(bad)} of {len(rows)} values match those {label}.")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
