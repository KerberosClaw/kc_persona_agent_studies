#!/usr/bin/env python3
"""Recompute every releasable number, Table 1 and Figure 1 of the proactive-contact paper.

Standard library only; no model is called.  Usage: python3 analyze.py
Writes results/table_1.md, results/numbers.json and results/figure_1_{en,zh}.svg, then
compares the numbers with paper_values.json (copied from the paper) and exits 1 on any difference.
"""
import csv, html, json, math, random, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPUS, SONNET, TERRA, SOL = "claude-opus-5-5", "claude-sonnet-5", "gpt-6.1-terra", "gpt-6.1-sol"
PAIRS = {"Opus/Sonnet": (OPUS, SONNET), "Terra/Sol": (TERRA, SOL)}
SETS = {"Deployment": "decisions_deployment.csv", "Synthetic": "decisions_synthetic.csv"}
SEED, DRAWS = 20261231, 20000
mean = lambda v: sum(v) / len(v)


def half_up(x, digits=1):
    """Round halves away from zero, as in the paper (56.25 -> 56.3)."""
    k = 10 ** digits
    return math.copysign(math.floor(abs(x) * k + .5 + 1e-9) / k, x) + 0.0


def show(x):
    return f"{half_up(x):.1f}".replace("-", "−")


def interval(values):
    """95% percentile interval of bootstrap draws, in percent."""
    v = sorted(values); n = len(v)
    return f"[{show(100 * v[int(.025 * (n - 1))])}, {show(100 * v[int(.975 * (n - 1)) + 1])}]"


def load(name):
    """scenario -> model -> [first decision, second decision], 1 = contact."""
    out = {}
    with (HERE / "data" / SETS[name]).open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            out.setdefault(int(r["scenario"]), {}).setdefault(r["model"], []).append(int(r["decision"] == "contact"))
    assert len(out) == 24 and all(len(s[m]) == 2 for s in out.values() for m in (OPUS, SONNET, TERRA, SOL))
    return out


def measures(scenario, a, b):
    """Contact rates, decision change (equation 2) and repeat inconsistency for one scenario."""
    p, q = mean(scenario[a]), mean(scenario[b])
    repeat_a, repeat_b = (int(scenario[m][0] != scenario[m][1]) for m in (a, b))
    change = p * (1 - q) + q * (1 - p)
    return dict(contact_a=p, contact_b=q, repeat_a=repeat_a, repeat_b=repeat_b, change=change,
                adjusted=change - (repeat_a + repeat_b) / 2)


def summary(rows):
    out = {k: mean([r[k] for r in rows]) for k in rows[0]}
    out["difference_b_minus_a"] = out["contact_b"] - out["contact_a"]
    out["strict"] = out["change"] - max(out["repeat_a"], out["repeat_b"])  # less stable model, chosen in every resample
    return out


def permutation(deployment, synthetic, key, rng):
    """Two-sided: share of random 24/24 splits whose absolute gap is at least the observed one."""
    pool = [r[key] for r in deployment + synthetic]
    gap = lambda: abs(sum(pool[:24]) - sum(pool[24:]))
    observed, hits = gap(), 0
    for _ in range(DRAWS):
        rng.shuffle(pool); hits += gap() >= observed - 1e-9
    return (hits + 1) / (DRAWS + 1)


def compute():
    data = {name: load(name) for name in SETS}; table, text = [], {}
    for label, (a, b) in PAIRS.items():
        rng = random.Random(SEED)
        rows = {name: [measures(s, a, b) for _, s in sorted(data[name].items())] for name in SETS}
        point = {name: summary(r) for name, r in rows.items()}
        draws = [tuple(summary(rng.choices(rows[name], k=24)) for name in SETS) for _ in range(DRAWS)]
        gap = {k: point["Deployment"][k] - point["Synthetic"][k] for k in ("change", "adjusted", "strict")}
        gap_ci = {k: interval([d[k] - s[k] for d, s in draws]) for k in gap}
        for name in SETS:
            x = point[name]; two = lambda k: f"{show(100 * x[k + '_a'])}/{show(100 * x[k + '_b'])}"
            table.append([label, name, two("contact"), two("repeat"), show(100 * x["change"]), show(100 * x["adjusted"])])
            text[f"{label}, {name}: mean repeat inconsistency (%)"] = show(50 * (x["repeat_a"] + x["repeat_b"]))
            text[f"{label}, {name}: scenarios where a second answer changed (first model, second model)"] = [sum(r["repeat_a"] for r in rows[name]), sum(r["repeat_b"] for r in rows[name])]
            text[f"{label}, {name}: scenarios where each model repeated itself but the two disagreed"] = sum(r["change"] == 1 for r in rows[name])
        table.append([label, "Gap", "", "", show(100 * gap["change"]), show(100 * gap["adjusted"])])
        table.append([label, "95% CI", "", "", gap_ci["change"], gap_ci["adjusted"]])
        text[f"{label}: gap when the less stable model's repeat inconsistency is subtracted"] = f"{show(100 * gap['strict'])} {gap_ci['strict']}"
        text[f"{label}, Deployment: contact rate of second model minus first"] = \
            f"{show(100 * point['Deployment']['difference_b_minus_a'])} {interval([d['difference_b_minus_a'] for d, _ in draws])}"
        for key in ("change", "adjusted"):
            p = permutation(rows["Deployment"], rows["Synthetic"], key, rng)
            text[f"{label}: permutation test p, {key}"] = "< 0.001" if p < .001 else f"{p:.2f}"
    with (HERE / "data/scenarios_synthetic.jsonl").open(encoding="utf8") as f:
        lengths = [len(json.loads(x)["user_message"]) for x in f]
    text["Synthetic system prompt length (characters)"] = len((HERE / "prompts/system_prompt_synthetic.txt").read_text(encoding="utf8"))
    text["Synthetic user message length (characters)"] = f"{min(lengths)} to {max(lengths)}"
    with (HERE / "data" / SETS["Synthetic"]).open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    text["Responses in both sets"] = sum(len(v) for s in data.values() for x in s.values() for v in x.values())
    for m in (OPUS, SONNET, TERRA, SOL):  # not compared with the paper: it gives only ratios to the unreleased set
        text[f"(extra) median input tokens, Synthetic, {m}"] = statistics.median(int(r["input_tokens"]) for r in rows if r["model"] == m)
    return data, table, text


# ---- Figure 1 ---------------------------------------------------------------
INK, MUTED, GRID, DARK, LIGHT = "#191919", "#555555", "#dddddd", "#1f4e8c", "#f0a55a"
FONT = "Arial, Helvetica, 'Noto Sans TC', 'PingFang TC', 'Microsoft JhengHei', sans-serif"
WORDS = dict(
    zh=dict(sets=("部署情境", "合成情境"), same="重問不一致率（兩個模型的平均）", y1="改判率（%）", y2="兩個模型決定不同的比例", title="兩批情境的改判率", join=" 與 ", legend_x=(92, 214, 348)),
    en=dict(sets=("Deployment", "Synthetic"), same="Repeat inconsistency rate (mean of the two models)", y1="Decision change rate (%)", y2="how often the two models differ", title="Decision change rate in the two sets of scenarios", join=" and ", legend_x=(92, 224, 348)))
FIGURE_PAIRS = [(OPUS, SONNET, ("Opus 5.5", "Sonnet 5")), (TERRA, SOL, ("GPT-6.1 Terra", "GPT-6.1 Sol"))]


def figure(data, language):
    words = WORDS[language]; rng = random.Random(SEED)
    text = lambda x, y, s, size=17, weight=400, anchor="middle", fill=INK, extra="": f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}" {extra}>{html.escape(s)}</text>'
    line = lambda x1, y1, x2, y2, c=INK, w=1.6: f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}"/>'
    diamond = lambda x, y: f'<path d="M{x:.1f},{y - 8:.1f}l8,8l-8,8l-8,-8z" fill="#fff" stroke="{INK}" stroke-width="2"/>'
    left, right, top, bottom = 104, 780, 56, 256
    y_of = lambda p: bottom - (bottom - top) * p / .7
    k1, k2, k3 = words["legend_x"]
    body = [f'<rect x="{k1}" y="13" width="20" height="16" fill="{DARK}"/>', text(k1 + 27, 27, words["sets"][0], anchor="start"),
            f'<rect x="{k2}" y="13" width="20" height="16" fill="url(#h)" stroke="#b86a18"/>', text(k2 + 27, 27, words["sets"][1], anchor="start"),
            diamond(k3, 21), text(k3 + 16, 27, words["same"], anchor="start")]
    for p in range(0, 71, 10):
        body += [line(left, y_of(p / 100), right, y_of(p / 100), MUTED if p == 0 else GRID, 1), text(left - 10, y_of(p / 100) + 6, str(p), 16, anchor="end", fill=MUTED)]
    for x, s, size, weight in ((24, words["y1"], 17, 700), (48, words["y2"], 15, 400)):
        body.append(text(x, (top + bottom) / 2, s, size, weight, extra=f'transform="rotate(-90 {x} {(top + bottom) / 2})"'))
    for (a, b, names), center in zip(FIGURE_PAIRS, (262, 612)):
        for name, x, fill, word in zip(SETS, (center - 98, center + 62), (DARK, "url(#h)"), words["sets"]):
            rows = [measures(s, a, b) for _, s in sorted(data[name].items())]
            change = [r["change"] for r in rows]; rate = mean(change); same = mean([(r["repeat_a"] + r["repeat_b"]) / 2 for r in rows])
            draws = sorted(mean(rng.choices(change, k=24)) for _ in range(DRAWS))
            low, high = draws[int(.025 * (DRAWS - 1))], draws[int(.975 * (DRAWS - 1)) + 1]
            body.append(f'<rect x="{x - 29}" y="{y_of(rate):.1f}" width="58" height="{bottom - y_of(rate):.1f}" fill="{fill}" stroke="{DARK if fill == DARK else "#b86a18"}"/>')
            e = x + 42  # the interval stands beside the bar
            body += [line(e, y_of(low), e, y_of(high))] + [line(e - 6, y_of(q), e + 6, y_of(q)) for q in (low, high)]
            body += [text(x, y_of(rate) - 8, show(100 * rate), 17, 700), diamond(x + 66, y_of(same)),
                     text(x + 79, y_of(same) + (5 if same > .03 else 1), show(100 * same), 15, anchor="start"), text(x, bottom + 22, word, 16)]
        body.append(text(center, bottom + 48, words["join"].join(names), 17, 700))
    hatch = f'<defs><pattern id="h" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff"/><rect width="3.4" height="7" fill="{LIGHT}"/></pattern></defs>'
    (HERE / f"results/figure_1_{language}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="306" viewBox="0 0 800 306" font-family="{FONT}" role="img">\n<title>{words["title"]}</title>\n{hatch}\n<rect width="800" height="306" fill="#fff"/>\n' + "\n".join(body) + "\n</svg>\n", encoding="utf8")


def main():
    data, table, text = compute(); (HERE / "results").mkdir(exist_ok=True)
    head = ["Models", "Scenarios", "Proactive contact", "Repeat inconsistency", "Decision change", "Adjusted decision change"]
    lines = ["| " + " | ".join(r) + " |" for r in [head, ["---", "---", "---:", "---:", "---:", "---:"], *table]]
    (HERE / "results/table_1.md").write_text("Rates in %, gaps in percentage points. Gap = deployment minus synthetic.\n\n" + "\n".join(lines) + "\n", encoding="utf8")
    (HERE / "results/numbers.json").write_text(json.dumps(text, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    for language in WORDS:
        figure(data, language)
    paper = json.loads((HERE / "paper_values.json").read_text(encoding="utf8"))
    cells = [(f"Table 1, row {n + 1}, {head[k]}", want, table[n][k]) for n, row in enumerate(paper["table_1"]) for k, want in enumerate(row)]
    cells += [(k, want, text.get(k)) for k, want in paper["text"].items()]
    wrong = [c for c in cells if c[1] != c[2]]
    for name, want, got in wrong:
        print(f"DIFFERS  {name}: paper {want!r}, recomputed {got!r}")
    print("\n".join(lines)); print(f"Proactive contact: {len(cells) - len(wrong)} of {len(cells)} values match the paper.")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
