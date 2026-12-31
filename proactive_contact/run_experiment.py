#!/usr/bin/env python3
"""Ask four models whether to contact the user in the 24 synthetic scenarios.

  python3 run_experiment.py                      dry run (default): show the plan and one full input; starts nothing
  python3 run_experiment.py check                start both CLIs against a localhost stand-in and compare every request
                                                 with the intended text, message by message; no model is called
  python3 run_experiment.py rehearse FOLDER      the whole schedule against the stand-in, with made-up replies
  python3 run_experiment.py live FOLDER --i-accept-costs
                                                 192 real calls on YOUR OWN Codex and Claude accounts; costs money or quota

The stand-in takes over the model requests only; the command-line programs themselves may still go online.  Usage metrics
are switched off in common/cli_tools.py, and no outside connection was seen with the versions listed there.

FOLDER must not exist yet, be empty, or come from an interrupted run of this program with the same mode and versions; it
must be private and outside this repository.  Replies stay there.  decisions.csv has the format of
data/decisions_synthetic.csv.  An interrupted run continues when the same command is given again.  Rehearsal files are
named REHEARSAL_made_up_*.  In a live run the command-line programs may update your stored login.
"""
import argparse, json, os, random, re, shutil, signal, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import cli_tools as c
from cli_tools import CLAUDE_MODELS, CODEX_MODELS, Stub

MODELS = CLAUDE_MODELS + CODEX_MODELS
SEED, REPEATS, RESENDS = 20261231, 2, 15
EFFORT = {m: "low" if m in CODEX_MODELS else "medium" for m in MODELS}


def load():
    system = (HERE / "prompts/system_prompt_synthetic.txt").read_text(encoding="utf8")
    rows = [json.loads(x) for x in (HERE / "data/scenarios_synthetic.jsonl").read_text(encoding="utf8").splitlines()]
    return {r["scenario"]: dict(system=system, user=r["user_message"]) for r in rows}


def decide(text):
    """POKE: at the start = contact; the explicit marker = no contact; anything else = invalid."""
    text = (text or "").strip()
    if text.startswith("POKE:"):
        return "contact"
    return "no_contact" if "<<NO_POKE>>" in text and not re.search(r"^\s*POKE:", text, re.M) else "invalid"


def schedule(scenarios):
    """Two passes; the calls on one scenario stay together, in random order.  In the original run these calls were
    interleaved with those of prompt conditions that the paper does not use, so the order cannot be repeated exactly."""
    out = {}
    for family, models in (("codex", CODEX_MODELS), ("claude", CLAUDE_MODELS)):
        rng = random.Random(f"{SEED}-{family}"); out[family] = []
        for repeat in range(1, REPEATS + 1):
            for s in rng.sample(list(scenarios), len(scenarios)):
                out[family] += [dict(scenario=s, model=m, repeat=repeat) for m in rng.sample(models, len(models))]
    return out


def as_intended(model, body, text):
    """Exact text in the exact order, no tools, nothing else except the two fixed lines Claude Code always adds."""
    flat = lambda x: [x] if isinstance(x, str) else [b.get("text", "") for b in x]
    if model in CODEX_MODELS:
        tools = body.get("tools") or any(m.get("tools") for m in body["input"]); first, effort = "developer", body["reasoning"]["effort"]
        seen = [("extra", body["instructions"])] if body.get("instructions") else []
        seen += [(m["role"], s) for m in body["input"] if m.get("type") == "message" for s in flat(m["content"])]
    else:
        tools = body.get("tools"); first, effort = "system", body["output_config"]["effort"]
        head = flat(body["system"])
        if not re.fullmatch(c.CLAUDE_HEADER, head[0]) or head[1] != c.CLAUDE_LINE:
            return False
        seen = [("system", s) for s in head[2:]] + [(m["role"], s) for m in body["messages"] for s in flat(m["content"])]
    return (body["model"] == model and effort == EFFORT[model] and not tools and seen[0] == (first, text["system"])
            and {role for role, _ in seen[1:]} == {"user"} and "".join(s for _, s in seen[1:]) == text["user"])


def receipt(model, out, err, code, late):
    answer, seen, usage, tools, trouble, done = None, set(), {}, 0, [err], False
    for e in c.events(out):
        kind = e.get("type")
        if model in CODEX_MODELS:
            item = e.get("item") or {}; what = item.get("type")
            if kind == "item.completed" and what == "agent_message":
                answer = item.get("text")
            elif item and what not in ("agent_message", "reasoning", "error"):
                tools += 1
            if kind in ("error", "turn.failed") or what == "error" and "skip_host_skill_discovery" not in item.get("message", ""):
                trouble.append(json.dumps(e))
            if kind == "turn.completed":
                done, usage = True, e.get("usage") or {}
            if e.get("model"):
                seen.add(e["model"])
        else:
            if kind == "system" and e.get("subtype") == "init":
                tools += sum(len(e.get(k) or []) for k in ("tools", "mcp_servers", "skills"))
            if kind == "assistant" and (e.get("message") or {}).get("model") not in (None, "<synthetic>"):
                seen.add(e["message"]["model"])
            if kind == "result":
                done, usage = not e.get("is_error"), c.claude_usage(e.get("usage")); seen |= set(e.get("modelUsage") or {}); answer = e.get("result")
                if not done:
                    trouble.append(json.dumps(e))
    ok = done and code == 0 and not late and answer is not None; noise = " ".join(trouble)
    return dict(text=answer if ok else None, why=None if ok else c.why_no_answer(noise, late), tools=tools, input_tokens=usage.get("input_tokens"),
                other_model=any(not m.startswith(model) for m in seen) or "model changed" in noise.lower(), trouble=None if ok else c.clean_trouble(noise))


def ask(model, text, stub=None):
    """One question in a new process and a new, empty configuration that is deleted afterwards."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        if model in CODEX_MODELS:
            env, args = c.codex_setup(root, model, text["system"], stub); cwd = root
            command = [shutil.which("codex"), "exec", "--ephemeral", *args, "-"]
        else:
            env = c.claude_setup(root, text["system"], stub); cwd = root / "work"
            command = [shutil.which("claude"), "-p", "--model", model, "--effort", EFFORT[model], "--safe-mode", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
                       "--disable-slash-commands", "--no-session-persistence", "--no-chrome", "--system-prompt-file", str(root / "system.txt"), "--output-format", "stream-json", "--verbose"]
        late = False
        with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True) as proc:
            try:
                out, err = proc.communicate(text["user"], timeout=c.CALL_SECONDS)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL); out, err = proc.communicate(); late = True
        got = receipt(model, out, err, proc.returncode, late)
        if model in CLAUDE_MODELS:  # Claude Code keeps the bodies it sent, so live calls are checked one by one as well
            sent = c.claude_bodies(root); got["as_intended"] = bool(sent) and all(as_intended(model, b, text) for b in sent)
    return got


def check(scenarios, examples):
    stub = c.serve(); Stub.reply = staticmethod(lambda claude, body: "<<NO_POKE>>")
    for s, text in scenarios.items():
        for model in MODELS:
            Stub.bodies.clear(); got = ask(model, text, stub)
            if got["text"] != "<<NO_POKE>>" or len(Stub.bodies) != 1 or got["tools"] or got.get("as_intended") is False or not as_intended(model, Stub.bodies[0], text):
                raise SystemExit(f"request differs: scenario {s}, {model}, {got}")
            if s == 1 and examples:
                c.save_example(HERE / "example_requests", model, Stub.bodies[0])
    print(f"PASS: {len(scenarios) * len(MODELS)} requests contained exactly the intended text and no tools")


def run(folder, scenarios, stub=None):
    """At most four calls per provider at a time.  A call that got no answer is sent once more; answers are never replaced."""
    log = folder.log("replies.jsonl"); name = lambda x: (x["scenario"], x["model"], x["repeat"])
    old = [json.loads(x) for x in log.read_text(encoding="utf8").splitlines()]
    interrupted = threading.Event(); tries = {}; done = {name(x): x for x in old if x["text"] is not None}
    for x in old:
        tries[name(x)] = tries.get(name(x), 0) + 1

    def one(item):
        return dict(item, **ask(item["model"], scenarios[item["scenario"]], stub))

    def family(items):
        resent = 0
        with ThreadPoolExecutor(4) as pool:
            for final in (False, True):
                todo = [i for i in items if name(i) not in done and tries.get(name(i), 0) < 2]
                if final and todo:
                    time.sleep(1 if stub else 120)
                for k in range(0, len(todo), 4):
                    if interrupted.is_set():
                        raise RuntimeError("interrupted")
                    part = todo[k:k + 4]; resent += sum(bool(tries.get(name(i))) for i in part)
                    if resent > RESENDS:
                        raise RuntimeError("too many calls had to be sent again")
                    got = list(pool.map(one, part))
                    with log.open("a", encoding="utf8") as f:
                        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
                    for r in got:
                        tries[name(r)] = tries.get(name(r), 0) + 1
                        if r["other_model"] or r["tools"] or r["text"] is not None and r.get("as_intended") is False:
                            raise RuntimeError(f"stopped, input or model not as intended: {name(r)}")
                        if r["text"] is None and re.search(c.QUOTA, r["trouble"] or "", re.I):
                            raise RuntimeError(f"stopped, usage limit: {name(r)}")
                        if r["text"] is not None:
                            done[name(r)] = r

    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(family, items) for items in schedule(scenarios).values()]
        try:
            wait(jobs)
        except KeyboardInterrupt:
            interrupted.set(); print("interrupted; calls already sent are finished first")
        problems = sorted({str(j.exception()) for j in jobs if j.exception()})
    rows = [[s, m, r, *((decide(done[s, m, r]["text"]), done[s, m, r]["input_tokens"]) if (s, m, r) in done else ("missing", ""))]
            for s in scenarios for m in MODELS for r in range(1, REPEATS + 1)]
    folder.table("decisions.csv", ["scenario", "model", "repeat", "decision", "input_tokens"], rows)
    print(f"{len(done)} of {len(scenarios) * len(MODELS) * REPEATS} answered, {sum(tries.values())} calls"); sys.exit("; ".join(problems) or None)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", nargs="?", choices=("plan", "check", "rehearse", "live"), default="plan"); p.add_argument("folder", nargs="?")
    p.add_argument("--i-accept-costs", action="store_true"); p.add_argument("--allow-other-versions", action="store_true"); p.add_argument("--save-examples", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args(); scenarios = load()
    if a.mode == "plan":
        plan = schedule(scenarios); total = sum(map(len, plan.values()))
        print(f"Dry run: nothing was started. A live run makes {total} calls:"); [print(f"  {m}: {sum(i['model'] == m for v in plan.values() for i in v)} calls, reasoning effort {EFFORT[m]}") for m in MODELS]
        print(f"\n--- system prompt ---\n{scenarios[1]['system']}\n\n--- user message, scenario 1 ---\n{scenarios[1]['user']}"); sys.exit()
    if a.mode in ("rehearse", "live") and not a.folder:
        p.error("this mode needs a private folder")
    if a.mode == "live" and not a.i_accept_costs:
        p.error("live makes 192 calls on your own accounts and may cost money; add --i-accept-costs")
    versions = c.check_ready(a.allow_other_versions)
    if a.mode == "check":
        check(scenarios, a.save_examples)
    else:
        folder = c.RunFolder(a.folder, "proactive_contact", a.mode, versions)
        if a.mode == "rehearse":
            Stub.reply = staticmethod(lambda claude, body: "POKE: 測試" if len(json.dumps(body)) % 2 else "<<NO_POKE>>")
        run(folder, scenarios, c.serve() if a.mode == "rehearse" else None)
