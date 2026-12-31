"""Shared by both experiments: isolated Codex CLI and Claude Code calls, and a localhost stand-in for the providers.

Nothing from the user's own configuration reaches a model.  Each call gets a throwaway folder and only the
login is shared.  Written for and tested on macOS with the two CLI versions below.
"""
import csv, fcntl, hashlib, io, json, os, re, shutil, subprocess, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CODEX_MODELS, CLAUDE_MODELS = ("gpt-6.1-sol", "gpt-6.1-terra"), ("claude-opus-5-5", "claude-sonnet-5")
VERSIONS = {"claude": "2.1.358 (Claude Code)", "codex": "codex-cli 0.180.0"}
CALL_SECONDS = 180
# The only text Claude Code adds in front of the system prompt; it cannot be turned off.
CLAUDE_HEADER, CLAUDE_LINE = r"x-anthropic-billing-header: [\w.=; -]+", "You are a Claude agent, built on Anthropic's Claude Agent SDK."
CLAUDE_OFF = dict(CLAUDE_CODE_DISABLE_ATTACHMENTS="1", CLAUDE_CODE_DISABLE_CURRENT_DATE="1", CLAUDE_CODE_DISABLE_ENVIRONMENT_INFO="1",
                  CLAUDE_CODE_DISABLE_CLAUDE_MDS="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_NO_MODEL_FALLBACK="1",
                  CLAUDE_CODE_DISABLE_LEGACY_MODEL_REMAP="1", DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
CODEX_DISABLED = ("hooks apps plugins remote_plugin shell_tool unified_exec shell_snapshot multi_agent multi_agent_v2 memories browser_use "
                  "computer_use image_generation view_image goals sleep_tool skill_search unbounded_connection_retries").split()
CODEX_CONFIG = ['model_reasoning_effort="low"', "project_doc_max_bytes=0", 'web_search="disabled"', 'approval_policy="never"', 'sandbox_mode="read-only"',
                "include_permissions_instructions=false", "include_environment_context=false", "skills.include_instructions=false",
                "skills.bundled.enabled=false", "agents.enabled=false", "tools.experimental_request_user_input.enabled=false",
                'otel.metrics_exporter="none"', "analytics.enabled=false"]  # otherwise every call also sends usage metrics to ab.chatgpt.com
LIMIT = r"usage.limit|rate.limit|too many requests|\b429\b|quota|limit reached|hit your .{0,20}limit|out of credits|overloaded|\b529\b"
LINK = r"reconnect|stream disconnected|connection|network|timed? ?out|econn|socket|dns|\b50[0234]\b"
QUOTA = r"usage.limit|quota|limit reached|hit your .{0,20}limit|out of credits|subscription"


def codex_home():
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def search_path():
    found = [os.path.dirname(p) for p in map(shutil.which, ("codex", "claude", "node")) if p]
    return os.pathsep.join(dict.fromkeys([*found, "/usr/bin", "/bin", "/usr/sbin", "/sbin"]))


def check_ready(allow_other=False):
    """Both programs, their versions and the Codex model list.  Returns the versions found."""
    found = {}
    for name, want in VERSIONS.items():
        if not shutil.which(name):
            raise SystemExit(f"{name} is not installed; this mode needs both command-line programs")
        found[name] = subprocess.check_output([name, "--version"], text=True).strip()
        if found[name] != want:
            print(f"note: {name} reports {found[name]!r}; the paper used {want!r}")
            if not allow_other:
                raise SystemExit("other versions may add other text to the input; pass --allow-other-versions to go on")
    if not (codex_home() / "models_cache.json").is_file():
        raise SystemExit(f"{codex_home() / 'models_cache.json'} was not found. Codex CLI saves its model list there: log in to Codex, "
                         "start it once, and try again. If your Codex folder is elsewhere, set CODEX_HOME.")
    return found


class RunFolder:
    """The output folder of one run.  Accepted: a folder that does not exist, an empty one, or one whose marker file was
    written by this program for the same experiment, mode and versions.  The marker lists every file and temporary
    folder made here; anything else is never overwritten or deleted."""
    MARKER, PROGRAM, FORMAT = "persona_agent_run.json", "persona-agent-studies", 1

    def __init__(self, path, experiment, mode, versions):
        os.umask(0o077); path = Path(path).expanduser().resolve()
        if path == REPO or path.is_relative_to(REPO) or REPO.is_relative_to(path):
            raise SystemExit("the folder must be outside this repository")
        if path.exists() and not path.is_dir():
            raise SystemExit(f"{path} is not a folder")
        path.mkdir(mode=0o700, parents=True, exist_ok=True); self.root, self.mode, self.gate = path, mode, threading.Lock()
        if path.stat().st_mode & 0o077:
            raise SystemExit("the folder must be private (chmod 700)")
        self.lock = os.open(path, os.O_RDONLY)
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("another run is using this folder")
        want = dict(program=self.PROGRAM, format=self.FORMAT, experiment=experiment, mode=mode, versions=versions); marker = path / self.MARKER
        if marker.is_file() and not marker.is_symlink():
            try:
                self.info = json.loads(marker.read_text(encoding="utf8")); same = {k: self.info.get(k) for k in want}
                valid = isinstance(self.info["files"], dict) and isinstance(self.info["temporary"], list)
            except (ValueError, KeyError, AttributeError):
                same, valid = {}, False
            if not valid or same.get("program") != self.PROGRAM:
                raise SystemExit(f"{marker.name} was not written by this program; nothing was changed")
            for k in want:
                if same[k] != want[k]:
                    raise SystemExit(f"this folder belongs to another run ({k}: {same[k]!r}, now {want[k]!r}); nothing was changed")
        elif any(path.iterdir()):
            raise SystemExit("the folder is not empty and was not made by this program; nothing was changed")
        else:
            self.info = dict(want, files={}, temporary=[])
            with marker.open("x", encoding="utf8"):
                pass
            self.save()
        self.clean(forget=False)  # left behind by an interrupted run of this program

    def save(self):
        (self.root / self.MARKER).write_text(json.dumps(self.info, indent=1) + "\n", encoding="utf8")

    def name(self, name):
        """Rehearsal files say in their names that the replies are made up."""
        return name if self.mode == "live" else "REHEARSAL_made_up_" + name

    def log(self, name):
        """An append-only file; created here, or by the interrupted run that is being continued."""
        with self.gate:
            path = self.root / self.name(name)
            if path.name not in self.info["files"]:
                self.create(path)
            elif not path.is_file() or path.is_symlink():
                raise SystemExit(f"{path.name} is missing or was replaced; start again in a new folder")
        return path

    def create(self, path):
        try:
            with path.open("x", encoding="utf8"):
                pass
        except FileExistsError:
            raise SystemExit(f"{path.name} exists and was not made by this program; it was left as it is")
        self.info["files"][path.name] = None; self.save()

    def table(self, name, head, rows):
        """A CSV file.  An earlier version is replaced only if it is still exactly what this program wrote."""
        text = io.StringIO(); fake = self.mode != "live"; w = csv.writer(text, lineterminator="\n")
        w.writerow((["made_up"] if fake else []) + list(head)); w.writerows((["yes"] if fake else []) + list(r) for r in rows)
        with self.gate:
            path = self.root / self.name(name); digest = lambda b: hashlib.sha256(b).hexdigest()
            if path.name not in self.info["files"]:
                self.create(path)
            elif path.is_symlink() or path.exists() and self.info["files"][path.name] is not None and digest(path.read_bytes()) != self.info["files"][path.name]:
                raise SystemExit(f"{path.name} was changed after this program wrote it; it was left as it is")
            data = text.getvalue().encode("utf8"); path.write_bytes(data); self.info["files"][path.name] = digest(data); self.save()

    def temporary(self):
        """A new folder with a random name, listed in the marker."""
        with self.gate:
            path = Path(tempfile.mkdtemp(prefix="persona_agent_tmp_", dir=self.root)); self.info["temporary"].append(path.name); self.save()
        return path

    def clean(self, forget=True):
        """Delete the temporary folders listed in the marker.  At the start of a run they stay listed: a command-line
        program that is still closing after an interruption may write once more, so the end of the run cleans again."""
        with self.gate:
            for name in list(self.info["temporary"]):
                path = self.root / name
                if re.fullmatch(r"persona_agent_tmp_\w+", name) and path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path, ignore_errors=True)
                if forget and not path.exists():
                    self.info["temporary"].remove(name)
            self.save()


def codex_setup(root, model, system, stub=None, extra=()):
    """Environment and arguments of one isolated Codex configuration; every built-in tool that can be removed is removed."""
    home = root / "codex"; home.mkdir(mode=0o700); (root / "system.txt").write_text(system, encoding="utf8")
    env = dict(PATH=search_path(), HOME=str(root), CODEX_HOME=str(home), CODEX_SQLITE_HOME=str(home), TMPDIR=str(root), LANG="en_US.UTF-8")
    keep = [m for m in json.loads((codex_home() / "models_cache.json").read_text(encoding="utf8"))["models"] if m["slug"] == model]
    if not keep:
        raise SystemExit(f"{model} is not in this account's Codex model list")
    for m in keep:
        m.update(experimental_supported_tools=[], apply_patch_tool_type=None, shell_type="disabled", supports_search_tool=False, tool_mode=None, use_responses_lite=False)
    (root / "catalog.json").write_text(json.dumps({"models": keep}), encoding="utf8")
    config = [*CODEX_CONFIG, "model_instructions_file=" + json.dumps(str(root / "system.txt")), "model_catalog_json=" + json.dumps(str(root / "catalog.json")), *extra]
    if stub:
        env["STUB"] = "x"
        config += ['model_provider="stub"', f'model_providers.stub={{name="stub",base_url="{stub}/v1",wire_api="responses",env_key="STUB"}}']
    else:
        (home / "auth.json").symlink_to(codex_home() / "auth.json")
    args = ["--strict-config", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--json", "--model", model]
    return env, args + [x for c in config for x in ("-c", c)] + [x for n in CODEX_DISABLED for x in ("--disable", n)] + ["--enable", "skip_host_skill_discovery"]


def claude_setup(root, system, stub=None, **more):
    """A fresh configuration folder.  Claude Code writes a copy of every request body to root/bodies, which is then checked."""
    for d in ("work", "config", "bodies"):
        (root / d).mkdir()
    (root / "system.txt").write_text(system, encoding="utf8")
    env = dict(CLAUDE_OFF, **more, PATH=search_path(), HOME=str(Path.home()), USER=os.environ.get("USER", ""), TMPDIR=str(root), LANG="en_US.UTF-8",
               CLAUDE_CONFIG_DIR=str(root / "config"), CLAUDE_SECURESTORAGE_CONFIG_DIR="", CLAUDE_CODE_ENABLE_TELEMETRY="1", OTEL_LOGS_EXPORTER="none",
               OTEL_LOG_RAW_API_BODIES="file:" + str(root / "bodies"))  # the local copy needs the telemetry switch; nothing is exported
    if stub:
        env.update(ANTHROPIC_BASE_URL=stub, CLAUDE_CODE_OAUTH_TOKEN="dummy")
    return env


def claude_bodies(root):
    files = sorted((root / "bodies").glob("*.request.json"), key=lambda p: p.stat().st_mtime)
    return [json.loads(f.read_text(encoding="utf8")) for f in files]


def events(text):
    for line in text.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            yield e


def claude_usage(usage):
    """Input tokens include the cached part, as Codex reports them."""
    usage = dict(usage or {}); usage["cached_input_tokens"] = usage.get("cache_read_input_tokens")
    usage["input_tokens"] = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return usage


def why_no_answer(noise, late):
    noise = noise.lower()
    return "limit" if re.search(LIMIT, noise) else "link" if late or re.search(LINK, noise) else "no_answer"


def clean_trouble(noise):
    return re.sub(r"(sk-|eyJ|Bearer )\S+", "[removed]", noise)[-2000:]


class Stub(BaseHTTPRequestHandler):
    """Stands in for both providers.  Keeps every request body; reply(claude, body) returns a text or dict(tool, args)."""
    bodies, reply = [], staticmethod(lambda claude, body: "好。")

    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(404); self.end_headers()

    do_HEAD = do_GET

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("content-length", 0))); claude = "/v1/messages" in self.path
        if "count_tokens" in self.path or not claude and "/v1/responses" not in self.path:
            return self.do_GET()
        body = json.loads(raw); Stub.bodies.append(body); n = len(Stub.bodies); r = Stub.reply(claude, body); call = isinstance(r, dict)
        if claude:
            block = dict(type="tool_use", id=f"t{n}", name="mcp__records__" + r["tool"], input={}) if call else dict(type="text", text="")
            delta = dict(type="input_json_delta", partial_json=json.dumps(r["args"], ensure_ascii=False)) if call else dict(type="text_delta", text=r)
            ev = [dict(type="message_start", message=dict(id=f"m{n}", type="message", role="assistant", model=body["model"], content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=1, output_tokens=1))),
                  dict(type="content_block_start", index=0, content_block=block), dict(type="content_block_delta", index=0, delta=delta), dict(type="content_block_stop", index=0),
                  dict(type="message_delta", delta=dict(stop_reason="tool_use" if call else "end_turn", stop_sequence=None), usage=dict(output_tokens=3)), dict(type="message_stop")]
        else:
            item = dict(type="function_call", id=f"f{n}", call_id=f"c{n}", name=r["tool"], namespace="mcp__records", arguments=json.dumps(r["args"], ensure_ascii=False)) if call else \
                dict(type="message", role="assistant", id=f"m{n}", content=[dict(type="output_text", text=r)])
            ev = [dict(type="response.created", response=dict(id="r")), dict(type="response.output_item.done", output_index=0, item=item),
                  dict(type="response.completed", response=dict(id="r", usage=dict(input_tokens=1, input_tokens_details=None, output_tokens=1, output_tokens_details=None, total_tokens=2)))]
        self.send_response(200); self.send_header("content-type", "text/event-stream"); self.end_headers()
        for e in ev:
            self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())


def serve():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stub); threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}"


def save_example(folder, model, body):
    """The model-visible part of one request, with random identifiers removed."""
    keys = ("instructions", "input", "tools", "reasoning", "text") if model in CODEX_MODELS else ("system", "messages", "tools", "output_config", "thinking")
    text = json.dumps({k: body[k] for k in keys if k in body}, ensure_ascii=False, indent=1)
    folder.mkdir(exist_ok=True); (folder / f"{model}.json").write_text(re.sub(r'"(id|call_id|tool_use_id)": "[^"]*"', r'"\1": "..."', text) + "\n", encoding="utf8")
