"""The shared record store as a stdio MCP server: search_records and add_record.  One store file per trial.

The server adds the date, knows nothing about the condition, and logs every call to TOOL_LOG.
"""
import json, os, re, sys
from pathlib import Path

TODAY, SHOW = "05-20", 5


def pieces(s):
    """Pairs of neighbouring Han characters plus whole Latin/number tokens."""
    s = s.lower(); out = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", s))
    for run in re.findall(r"[\u4e00-\u9fff]+", s):
        out |= {run[i:i + 2] for i in range(len(run) - 1)} or {run}
    return out


def read(path):
    with open(path, encoding="utf8") as f:
        return [json.loads(x) for x in f if x.strip()]


def search(path, keywords):
    """Rank by overlap, newer first on ties; show at most five, oldest first."""
    want = pieces(keywords)
    hits = [(len(want & pieces(r["text"])), n, r) for n, r in enumerate(read(path))]
    hits = sorted((h for h in hits if h[0]), key=lambda h: (-h[0], -h[1]))[:SHOW]
    return "\n".join(f"- {r['date']} {r['text']}" for _, _, r in sorted(hits, key=lambda h: h[1])) or "沒有找到相符的紀錄。"


def add(path, text):
    with open(path, "a", encoding="utf8") as f:
        f.write(json.dumps(dict(date=TODAY, text=" ".join(text.split())), ensure_ascii=False) + "\n")
    return "已新增。"


def answer(m):
    method = m.get("method")
    if method == "initialize":
        return {"protocolVersion": m["params"].get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "records", "version": "1"}}
    if method == "tools/list":
        return {"tools": json.loads((Path(__file__).resolve().parent / "prompts/tools.json").read_text(encoding="utf8"))}
    if method == "tools/call":
        name, args = m["params"].get("name"), m["params"].get("arguments") or {}
        value = args.get("keywords" if name == "search_records" else "text")
        if name not in ("search_records", "add_record") or not isinstance(value, str) or not value.strip():
            return {"content": [{"type": "text", "text": "參數無效。"}], "isError": True}
        shown = (search if name == "search_records" else add)(os.environ["STORE"], value)
        with open(os.environ["TOOL_LOG"], "a", encoding="utf8") as f:
            f.write(json.dumps(dict(tool=name, value=value, shown=shown), ensure_ascii=False) + "\n")
        return {"content": [{"type": "text", "text": shown}]}
    return {} if method == "ping" else None


if __name__ == "__main__":
    for line in sys.stdin:
        if not line.strip():
            continue
        m = json.loads(line)
        if "id" not in m:
            continue
        result = answer(m); reply = {"jsonrpc": "2.0", "id": m["id"]}
        reply.update({"result": result} if result is not None else {"error": {"code": -32601, "message": "not supported"}})
        print(json.dumps(reply, ensure_ascii=False), flush=True)
