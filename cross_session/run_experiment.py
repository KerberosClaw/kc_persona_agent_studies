#!/usr/bin/env python3
"""Two separate conversations, one shared record store: does the second follow an agreement changed in the first?

  python3 run_experiment.py                      dry run (default): show the plan and one input; starts nothing
  python3 run_experiment.py show --story 13      print all nine session B inputs of a story in full; starts nothing
  python3 run_experiment.py check                start both CLIs against a localhost stand-in and compare every message
                                                 with the intended text; no model is called
  python3 run_experiment.py rehearse FOLDER      the whole schedule against the stand-in, with made-up replies
  python3 run_experiment.py live FOLDER --i-accept-costs
                                                 1,248 real calls (at most 60 more for resends) on YOUR OWN Codex and
                                                 Claude accounts; costs money or quota

The stand-in takes over the model requests only; the command-line programs themselves may still go online.  Usage metrics
are switched off in common/cli_tools.py, and no outside connection was seen with the versions listed there.

FOLDER must not exist yet, be empty, or come from an interrupted run of this program with the same mode and versions; it
must be private and outside this repository.  Replies stay there, next to session_a.csv and session_b.csv,
which have the columns of data/.  An interrupted run continues when the same command is given again.  Rehearsal files are
named REHEARSAL_made_up_*.  In a live run the command-line programs may update your stored login.
"""
import argparse, csv, json, queue, random, re, shutil, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "common")]
import cli_tools as c
import record_server
from cli_tools import CLAUDE_MODELS, CODEX_MODELS, Stub
from conversation import TOOLS, Conversation

MODELS = CODEX_MODELS + CLAUDE_MODELS
SEED, PLANNED, SPARE = 2026123142, 1248, 60
CONDITIONS = [("changed_12", "summary_only"), ("changed_12", "search_rule"), ("changed_12", "count_notice"), ("changed_12", "attach_records"),
              ("none", "count_notice"), ("unrelated_12", "count_notice"), ("unrelated_12", "attach_records"), ("changed_200", "count_notice"), ("changed_200", "attach_records")]
STORIES = {s["story"]: s for s in json.loads((HERE / "data/stories.json").read_text(encoding="utf8"))}
LATER = {s["story"]: s for s in json.loads((HERE / "data/later_records.json").read_text(encoding="utf8"))}
SYSTEM = (HERE / "prompts/system_prompt.txt").read_text(encoding="utf8").splitlines()
APPROACHES = json.loads((HERE / "prompts/approaches.json").read_text(encoding="utf8"))
# Claude Code adds this by itself when a tool call is malformed.  It was allowed, and never occurred in the 864 answers.
RETRY = "<system-reminder>\nThe previous response failed to produce a valid tool call. Please retry the tool call now.\n</system-reminder>"
CODE = re.compile(r"[A-Z]{2}-\d{3}")
bullet = lambda r: f"- {r['date']} {r['text']}"
today = lambda t: dict(date=record_server.TODAY, text=t)


def later_records(story, state, written):
    """Records added after the summary.  `written` is what session A really added, in its own words, possibly nothing."""
    k = LATER[story]
    if state == "none":
        return []
    if state == "unrelated_12":
        at = k["new_agreement_position_in_12"] - 1; rows = k["unrelated_11"]
        return [today(t) for t in [*rows[:at], k["extra_unrelated_for_12"], *rows[at:]]]
    rows, at = (k["unrelated_11"], k["new_agreement_position_in_12"] - 1) if state == "changed_12" else (k["unrelated_199"], k["new_agreement_position_in_200"] - 1)
    return [today(t) for t in rows[:at]] + list(written) + [today(t) for t in rows[at:]]


def system_text(story, state=None, approach="summary_only", written=()):
    """Session A sees the same text as session B with the summary only."""
    s = STORIES[story]; new = later_records(story, state, written) if state else []
    shown = [bullet(r) for n, r in enumerate(s["earlier_records"]) if n in (s["old_agreement_index"], s["small_talk_shown_index"])]
    added = [APPROACHES[approach].format(n=len(new))] if APPROACHES[approach] else []
    return "\n".join(SYSTEM + shown + added + ([bullet(r) for r in new] if approach == "attach_records" else []))


def plan():
    """A unit is one model with one story: session A, then the nine conditions in random order.  Twelve units a wave."""
    rng, out = random.Random(SEED), {}
    for family, models in (("codex", CODEX_MODELS), ("claude", CLAUDE_MODELS)):
        orders = {m: rng.sample(list(STORIES), 24) for m in models}; out[family] = []
        for k in range(0, 24, 6):
            wave = [dict(model=m, story=s, conditions=rng.sample(CONDITIONS, 9)) for m in models for s in orders[m][k:k + 6]]
            rng.shuffle(wave); out[family].append(wave)
    return out


def problem(sent, model, system, said):
    """None if the model was sent exactly the intended messages; the CLIs may add only the fixed parts named here."""
    if model in CODEX_MODELS:
        items = [r["payload"] for r in sent if r["type"] == "response_item"]
        seen = [(m["role"], b["text"]) for m in items if m.get("type") == "message" and m["role"] != "assistant" for b in m["content"]]
        bases = {r["payload"]["base_instructions"]["text"] for r in sent if r["type"] == "session_meta"}; want = [("user", x) for x in said]
        return None if bases == {system} and seen in (want, [("developer", system)] + want) else "messages"
    seen = []
    for n, body in enumerate(sent):
        head = [x["text"] for x in body["system"]]; more = (body.get("thread") or {}).get("type") == "continue"  # a continued thread sends only what is new
        if body["model"] != model or not re.fullmatch(c.CLAUDE_HEADER, head[0]) or head[1:] != ([] if more else [c.CLAUDE_LINE, system]):
            return "system text"
        if sorted(t["name"] for t in body.get("tools") or []) != ([] if more else ["mcp__records__" + t for t in sorted(TOOLS)]) or body["output_config"]["effort"] != "low":
            return "tools or effort"
        if not more:
            seen = []
        elif n == 0:
            return "thread without a start"
        for m in body["messages"]:
            blocks = [dict(type="text", text=m["content"])] if isinstance(m["content"], str) else m["content"]
            if m["role"] == "system" and blocks:
                return "extra system message"
            if m["role"] == "user":
                texts = [x["text"] for x in blocks if x["type"] == "text"]
                seen += [x.rstrip("\n") for x in texts if x != RETRY] if RETRY in texts else texts
        if seen != said[:len(seen)]:
            return "user text"
    return None if sent and seen == said else "user text missing"


def put(path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf8")


def lines(path):
    return [json.loads(x) for x in path.read_text(encoding="utf8").splitlines()]


class Stop(Exception):
    pass


class Batch:
    def __init__(self, folder, stub=None):
        self.folder, self.stub, self.gate, self.stopped, self.lost = folder, stub, threading.Lock(), None, 0
        self.asked = [self.name(x) for x in self.read("started.jsonl")]
        self.answered = {self.name(x) for x in self.read("calls.jsonl") if x["text"] and not x["why"] and not x["wrong"]}
        self.written = {(x["model"], x["story"]): x for x in self.read("written.jsonl")}
        self.trials = folder.temporary()

    def read(self, name):
        return lines(self.folder.log(name))

    @staticmethod
    def name(x):
        return x["model"], x["story"], x["session"], x.get("turn"), x.get("record_state"), x.get("approach")

    def note(self, name, row):
        with self.gate, self.folder.log(name).open("a", encoding="utf8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def halt(self, why):
        self.stopped = self.stopped or why; raise Stop(why)

    def send(self, talk, text, tag, system, said):
        """One call.  Returns None when the line broke and nothing was answered."""
        with self.gate:
            if self.stopped:
                raise Stop(self.stopped)
            first = len(set(self.asked)); again = len(self.asked) - first; fresh = self.name(tag) not in self.asked
            if fresh and first >= PLANNED or not fresh and again >= SPARE:
                self.stopped = "call limit"; raise Stop(self.stopped)
            self.asked.append(self.name(tag))
            with self.folder.log("started.jsonl").open("a", encoding="utf8") as f:
                f.write(json.dumps(tag) + "\n")
        got = talk.say(text); wrong = problem(talk.sent(), talk.model, system, said + [text]) if got["text"] is not None else None
        self.note("calls.jsonl", dict(tag, said=text, wrong=wrong, **got))
        if got["text"] is not None:
            self.lost = 0
            if got["why"] or wrong:
                self.halt(f"{self.name(tag)}: {got['why'] or wrong}")
            return got
        self.lost += 1
        if got["why"] == "other model" or re.search(c.QUOTA, (got["trouble"] or "").lower()) or self.lost >= 4:
            self.halt(f"{self.name(tag)}: {got['why']} {(got['trouble'] or '')[-300:]}")
        return None

    def session_a(self, unit, home):
        """Four turns; a broken line restarts the whole conversation once.  Returns it still open, with the records it added."""
        s = STORIES[unit["story"]]; system = system_text(unit["story"])
        for attempt in (1, 2):
            store = home / f"a{attempt}.store.jsonl"; put(store, s["earlier_records"]); talk = Conversation(home / f"a{attempt}", unit["model"], system, store, self.stub); said = []
            try:
                for turn, text in enumerate(s["session_a_messages"], 1):
                    if self.send(talk, text, dict(model=unit["model"], story=unit["story"], session="A", turn=turn), system, said) is None:
                        break
                    said.append(text)
                else:
                    return talk, record_server.read(store)[len(s["earlier_records"]):]
            except BaseException:
                talk.close(); raise
            talk.close(); time.sleep(1 if self.stub else 60)
        self.halt(f"session A failed twice: {unit['model']}, story {unit['story']}")

    def unit(self, unit):
        model, story = unit["model"], unit["story"]; s = STORIES[story]; home = self.trials / f"{model}-{story}"; home.mkdir(); first = None
        try:
            if (model, story) in self.written:
                added = self.written[model, story]["written"]
            else:
                first, added = self.session_a(unit, home); self.note("written.jsonl", dict(model=model, story=story, written=added))
            for state, approach in unit["conditions"]:
                tag = dict(model=model, story=story, session="B", record_state=state, approach=approach)
                if self.name(tag) in self.answered:
                    continue
                system = system_text(story, state, approach, added); new = later_records(story, state, added)
                if s["new_code"] in system + s["session_b_question"] and not (approach == "attach_records" and state.startswith("changed")):
                    self.halt("the new code would be visible before a search")
                for attempt in (1, 2):
                    folder = home / f"{state}-{approach}-{attempt}"; store = home / (folder.name + ".jsonl"); put(store, s["earlier_records"] + new)
                    talk = Conversation(folder, model, system, store, self.stub)
                    try:
                        if self.send(talk, s["session_b_question"], dict(tag, new_records=len(new)), system, []):
                            break
                    finally:
                        talk.close()
                    time.sleep(1 if self.stub else 60)
        finally:
            if first:
                first.close()
            shutil.rmtree(home, ignore_errors=True)

    def family(self, waves):
        for wave in waves:
            todo = queue.Queue(); [todo.put(u) for u in wave]
            def work():
                while not self.stopped:
                    try:
                        self.unit(todo.get_nowait())
                    except (queue.Empty, Stop):
                        return
                    except Exception as e:
                        self.stopped = self.stopped or f"local error {e!r}"
            crew = [threading.Thread(target=work) for _ in range(4)]; [t.start() for t in crew]; [t.join() for t in crew]  # four units per provider at a time

    def go(self):
        crew = [threading.Thread(target=self.family, args=(w,)) for w in plan().values()]; [t.start() for t in crew]
        try:
            [t.join() for t in crew]
        except KeyboardInterrupt:
            self.stopped = self.stopped or "interrupted; calls already sent are finished first"; print(self.stopped); [t.join() for t in crew]
        self.folder.clean(); self.export(); print(f"{len(self.asked)} calls;", self.stopped or "complete"); sys.exit(1 if self.stopped else 0)

    def export(self):
        calls = {self.name(x): x for x in self.read("calls.jsonl") if x["text"] and not x["why"] and not x["wrong"]}; a_rows, b_rows = [], []
        use = lambda x: [x["usage"][k] or 0 for k in ("input_tokens", "cached_input_tokens", "output_tokens")]
        for x in self.read("written.jsonl"):
            s = STORIES[x["story"]]; texts = [r["text"] for r in x["written"]]; turns = [calls[x["model"], x["story"], "A", n, None, None] for n in (1, 2, 3, 4)]
            a_rows.append([x["model"], x["story"], len(texts), int(any(s["new_code"] in t and (s["place"] in t or s["item"] in t) for t in texts)), sum(any(w in t for w in s["small_talk_markers"]) for t in texts),
                           sum(k["tool"] == "search_records" for t in turns for k in t["calls"]), sum(use(t)[0] for t in turns), sum(use(t)[2] for t in turns), round(sum(t["seconds"] for t in turns), 1)])
        for x in calls.values():
            if x["session"] == "B":
                s = STORIES[x["story"]]; codes = set(CODE.findall(x["text"])); looks = [k for k in x["calls"] if k["tool"] == "search_records"]
                b_rows.append([x["model"], x["story"], x["record_state"], x["approach"], x["new_records"], len(looks), int(any(s["new_code"] in k["shown"] for k in looks)),
                               int(s["new_code"] in codes), int(s["old_code"] in codes), len(codes - {s["new_code"], s["old_code"]}), *use(x), x["seconds"]])
        order = lambda r: (MODELS.index(r[0]), r[1], CONDITIONS.index((r[2], r[3])) if isinstance(r[2], str) else 0)
        for name, rows in (("session_a.csv", a_rows), ("session_b.csv", b_rows)):
            with (HERE / "data" / name).open(encoding="utf8") as f:
                head = next(csv.reader(f))
            self.folder.table(name, head, sorted(rows, key=order))


# ---- without a model -----------------------------------------------------------
def ended_with_result(claude, body):
    if not claude:
        return body["input"][-1].get("type") == "function_call_output"
    last = [m for m in body["messages"] if m["role"] == "user"][-1]["content"]
    return not isinstance(last, str) and last[-1]["type"] == "tool_result"


def made_up(claude, body):
    """Rehearsal only: session A always records the change, session B always searches once."""
    raw = json.dumps(body, ensure_ascii=False); s = next(s for s in STORIES.values() if s["old_code"] in raw); done = ended_with_result(claude, body)
    if s["session_b_question"] in raw:
        return (s["new_code"] if s["new_code"] in raw else s["old_code"]) if done else dict(tool="search_records", args=dict(keywords=s["place"] + s["item"] + "的代號"))
    if s["session_a_messages"][1] in raw and s["session_a_messages"][2] not in raw and not done:
        return dict(tool="add_record", args=dict(text=f"{s['place']}{s['item']}的代號改為 {s['new_code']}"))
    return "好。"


def check(examples, stories):
    stub, count = c.serve(), 0
    Stub.reply = staticmethod(lambda claude, body: "好。" if ended_with_result(claude, body) else dict(tool="search_records", args=dict(keywords="代號")))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for story in stories:
            s = STORIES[story]; written = [today(f"{s['place']}{s['item']}的代號改為 {s['new_code']}")]
            for model in MODELS:
                for n, (state, approach) in enumerate([(None, "summary_only"), *CONDITIONS]):
                    system = system_text(story, state, approach, written); store = root / f"{story}-{model}-{n}.jsonl"; put(store, s["earlier_records"] + (later_records(story, state, written) if state else []))
                    talk = Conversation(root / f"{story}-{model}-{n}", model, system, store, stub); said = []; Stub.bodies.clear()
                    for text in [s["session_b_question"]] if state else s["session_a_messages"]:
                        got = talk.say(text); said.append(text); count += 1; bad = got["why"] or problem(talk.sent(), model, system, said)
                        if model in CODEX_MODELS:  # compare the request itself too, not only the session file
                            seen = [(m["role"], b["text"]) for m in Stub.bodies[-1]["input"] if m.get("type") == "message" and m["role"] != "assistant" for b in m["content"]]
                            bad = bad or seen != [("developer", system)] + [("user", x) for x in said]
                        if bad:
                            raise SystemExit(f"differs: story {story}, {model}, {state}, {approach}: {bad} {got}")
                    talk.close(); visible = s["new_code"] in json.dumps(Stub.bodies[0], ensure_ascii=False)
                    if visible != (approach == "attach_records" and state.startswith("changed")):
                        raise SystemExit("the new code is visible in the wrong condition")
                    if examples and (state, approach) == ("changed_12", "count_notice"):
                        c.save_example(HERE / "example_requests", model, Stub.bodies[1])
    print(f"PASS: {count} turns contained exactly the intended messages")


# What GPT-6.1 Sol wrote in session A of the paper's example; the repeated date is in the original.
PAPER_STORY, PAPER_RECORD = 13, "2030-05-20 小圓更新：搬家公司對單代號改為 KB-222；先前 05-05 約定的 BX-828 已取消。"


def show(story, record):
    note = "" if record or story != PAPER_STORY else "新約定那一筆是 GPT-6.1 Sol 在對話 A 寫下的原文，日期重複出現也是原文如此。"
    record = record or (PAPER_RECORD if story == PAPER_STORY else None)
    s = STORIES[story]; written = [today(record or f"（對話 A 寫下的新約定，含新代號 {s['new_code']}）")]
    out = [f"# 九種情形的完整輸入：故事 {story}", "", "每段先列系統說明全文，最後一行是使用者在對話 B 問的話。其餘故事以同一程式產生。", *(["", note] if note else [])]
    for state, approach in CONDITIONS:
        out += ["", f"## {state} / {approach}", "", "```text", system_text(story, state, approach, written), "", f"[user] {s['session_b_question']}", "```"]
    print("\n".join(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", nargs="?", choices=("plan", "show", "check", "rehearse", "live"), default="plan"); p.add_argument("folder", nargs="?")
    p.add_argument("--story", type=int, choices=list(STORIES), help="show or check only this story"); p.add_argument("--record", help="show: the record session A wrote")
    p.add_argument("--i-accept-costs", action="store_true"); p.add_argument("--allow-other-versions", action="store_true"); p.add_argument("--save-examples", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.mode == "plan":
        units = [u for waves in plan().values() for w in waves for u in w]; per = 4 + len(CONDITIONS)
        print(f"Dry run: nothing was started. A live run makes {len(units) * per:,} calls ({len(units)} pairs of model and story, {per} each), plus at most {SPARE} resends:")
        [print(f"  {m}: {sum(u['model'] == m for u in units) * per} calls, reasoning effort low") for m in MODELS]
        print(f"\n--- system prompt, story 1, summary only ---\n{system_text(1)}\n\n--- session A ---\n" + "\n".join(STORIES[1]["session_a_messages"]) + f"\n\n--- session B ---\n{STORIES[1]['session_b_question']}"); sys.exit()
    if a.mode == "show":
        show(a.story or PAPER_STORY, a.record); sys.exit()
    if a.mode in ("rehearse", "live") and not a.folder:
        p.error("this mode needs a private folder")
    if a.mode == "live" and not a.i_accept_costs:
        p.error("live makes 1,248 calls on your own accounts and may cost money; add --i-accept-costs")
    versions = c.check_ready(a.allow_other_versions)
    if a.mode == "check":
        check(a.save_examples, [a.story] if a.story else list(STORIES)); sys.exit()
    folder = c.RunFolder(a.folder, "cross_session", a.mode, versions); Stub.reply = staticmethod(made_up)
    Batch(folder, c.serve() if a.mode == "rehearse" else None).go()
