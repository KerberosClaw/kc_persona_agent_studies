"""One conversation = one private folder and one CLI session with several turns.  The folder is deleted afterwards."""
import json, os, queue, shutil, signal, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import cli_tools as c
from cli_tools import CODEX_MODELS

TOOLS = ("search_records", "add_record")


class Conversation:
    def __init__(self, folder, model, system, store, stub=None):
        self.root, self.model, self.store = Path(folder), model, Path(store); self.session, self.turn, self.used, self.process = None, 0, {}, None
        self.root.mkdir(mode=0o700); self.codex = model in CODEX_MODELS
        self.log = self.store.with_name(self.root.name + ".calls.jsonl"); self.log.touch()
        server = dict(STORE=str(self.store), TOOL_LOG=str(self.log), PATH="/usr/bin:/bin"); args = ["-I", "-B", str(HERE / "record_server.py")]
        if self.codex:
            (self.root / "work").mkdir(); table = "{" + ",".join(f"{k}={json.dumps(v)}" for k, v in server.items()) + "}"
            self.env, self.args = c.codex_setup(self.root, model, system, stub, [
                f"mcp_servers.records.command={json.dumps(sys.executable)}", "mcp_servers.records.args=" + json.dumps(args), "mcp_servers.records.env=" + table,
                "mcp_servers.records.required=true", 'mcp_servers.records.default_tools_approval_mode="approve"'])
        else:
            self.env = c.claude_setup(self.root, system, stub, ENABLE_TOOL_SEARCH="false")
            (self.root / "mcp.json").write_text(json.dumps({"mcpServers": {"records": {"command": sys.executable, "args": args, "env": server}}}), encoding="utf8")

    def command(self):
        if self.codex:
            session = [self.session] if self.session else []
            return [shutil.which("codex"), "exec", *(["resume"] if session else []), *self.args, *session, "-"]
        return [shutil.which("claude"), "-p", "--model", self.model, "--effort", "low", "--setting-sources", "", "--strict-mcp-config", "--mcp-config", str(self.root / "mcp.json"), "--tools", "",
                "--allowedTools", ",".join("mcp__records__" + t for t in TOOLS), "--disable-slash-commands", "--no-chrome", "--system-prompt-file", str(self.root / "system.txt"),
                "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]

    def start(self, **more):
        return subprocess.Popen(self.command(), cwd=self.root / "work", env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, start_new_session=True, **more)

    def claude_turn(self, text):
        """One process stays open for the whole conversation; resuming a saved session would add account details."""
        if self.process is None:
            self.errors = (self.root / "stderr.txt").open("w+", encoding="utf8"); self.heard = queue.Queue(); self.process = self.start(stderr=self.errors)
            def pump(stream, box):
                for line in stream:
                    box.put(line)
                box.put(None)
            threading.Thread(target=pump, args=(self.process.stdout, self.heard), daemon=True).start()
        try:
            self.process.stdin.write(json.dumps(dict(type="user", message=dict(role="user", content=text)), ensure_ascii=False) + "\n"); self.process.stdin.flush()
        except OSError:
            pass
        out, end, late, code = [], time.monotonic() + c.CALL_SECONDS, False, 0
        while True:
            try:
                line = self.heard.get(timeout=max(.1, end - time.monotonic()))
            except queue.Empty:
                late = True; break
            if line is None:
                code = self.process.wait() or 1; break
            out.append(line)
            if '"type":"result"' in line and json.loads(line).get("type") == "result":
                break
        self.errors.flush()
        return "".join(out), (self.root / "stderr.txt").read_text(encoding="utf8"), code, late

    def codex_turn(self, text):
        with self.start(stderr=subprocess.PIPE) as process:
            try:
                out, err = process.communicate(text, timeout=c.CALL_SECONDS); late = False
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL); out, err = process.communicate(); late = True
        return out, err, process.returncode, late

    def say(self, text):
        """Send one user turn; seconds count from sending to the end of the answer."""
        before = len(self.calls()); started = time.monotonic()
        got = self.receipt(*(self.codex_turn if self.codex else self.claude_turn)(text))
        got.update(calls=self.calls()[before:], seconds=round(time.monotonic() - started, 1))
        if got["text"] is None:
            return got
        self.session = got["cli_session"]; self.turn += 1
        if self.codex:  # Codex reports totals for the whole session
            total, got["usage"] = got["usage"], {k: (v or 0) - (self.used.get(k) or 0) for k, v in got["usage"].items()}; self.used = total
        if got["tool_events"] != len(got["calls"]):
            got["why"] = "tool calls and server log differ"
        return got

    def calls(self):
        return [json.loads(x) for x in self.log.read_text(encoding="utf8").splitlines()]

    def receipt(self, out, err, code, late):
        said, seen, usage, strange, tools, trouble, done, session = [], set(), {}, [], 0, [err], False, self.session
        for e in c.events(out):
            kind = e.get("type")
            if self.codex:
                item = e.get("item") or {}; what = item.get("type")
                if kind == "thread.started":
                    session = e.get("thread_id")
                if kind == "item.completed" and what == "agent_message":
                    said.append(item.get("text"))
                elif what == "mcp_tool_call" and item.get("server") == "records" and item.get("tool") in TOOLS:
                    tools += kind == "item.completed"
                elif item and what not in ("agent_message", "reasoning", "error") and not (what == "mcp_tool_call" and item.get("server") == "codex" and "resource" in item.get("tool", "")):
                    strange.append(what)  # the three resource readers that Codex always adds are allowed; they find nothing
                if kind in ("error", "turn.failed") or what == "error" and "skip_host_skill_discovery" not in item.get("message", ""):
                    trouble.append(json.dumps(e))
                if kind == "turn.completed":
                    done, usage = True, e.get("usage") or {}
                if e.get("model"):
                    seen.add(e["model"])
            else:
                if kind == "system" and e.get("subtype") == "init":
                    session = e.get("session_id"); strange += [t for t in e.get("tools") or [] if t not in ["mcp__records__" + x for x in TOOLS]] + list(e.get("skills") or [])
                if kind == "assistant":
                    m = e.get("message") or {}; blocks = m.get("content") or []
                    if m.get("model") not in (None, "<synthetic>"):
                        seen.add(m["model"])
                    # progress notes start with a thought balloon; they are not part of the reply
                    said += [b["text"] for b in blocks if b.get("type") == "text" and b["text"].strip() and not b["text"].startswith("\U0001f4ad")]
                    tools += sum(b.get("type") == "tool_use" for b in blocks)
                if kind == "result":
                    done, usage = not e.get("is_error"), c.claude_usage(e.get("usage")); seen |= set(e.get("modelUsage") or {})
                    if not done:
                        trouble.append(json.dumps(e))
        ok = done and code == 0 and not late and bool(said); noise = " ".join(trouble)
        why = c.why_no_answer(noise, late) if not ok else "unexpected item" if strange else None
        if any(not m.startswith(self.model) for m in seen) or "model changed" in noise.lower():
            why = "other model"
        return dict(text="\n".join(said) if ok else None, why=why, cli_session=session, strange=strange, tool_events=tools,
                    usage={k: usage.get(k) for k in ("input_tokens", "cached_input_tokens", "output_tokens")}, trouble=None if ok else c.clean_trouble(noise))

    def sent(self):
        """What the CLI recorded about the messages it sent: Claude request bodies, or the Codex session file."""
        if not self.codex:
            return c.claude_bodies(self.root)
        return [json.loads(x) for f in sorted((self.root / "codex").glob("sessions/**/*.jsonl")) for x in f.read_text(encoding="utf8").splitlines()]

    def close(self):
        if self.process is not None:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(self.process.pid, sig); self.process.wait(10); break
                except ProcessLookupError:
                    break
                except subprocess.TimeoutExpired:
                    continue
            self.process = None
        shutil.rmtree(self.root, ignore_errors=True)
