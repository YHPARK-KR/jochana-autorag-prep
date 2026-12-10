"""AutoRAG Agent 호출. 빠른 경로=lite retrieve, 깊은 경로=search(Qwen 판단 에이전트)."""
import json
import os
import re
import subprocess

WORKSPACE = os.environ.get("AUTORAG_WORKSPACE", ".")


def _clean(content: str) -> str:
    lines = content.splitlines()
    if lines and lines[0].startswith("files/"):
        lines = lines[1:]
    return "\n".join(l for l in lines if "합성 데모 자료" not in l).strip()


def _date(section: str) -> str:
    m = re.search(r"\d{4}-\d{2}-\d{2}", section or "")
    return m.group(0) if m else ""


def lite(query: str, k: int = 5) -> list[dict]:
    out = subprocess.run(["autorag", "lite", "retrieve", query, "--top-k", str(k), "--json"],
                         cwd=WORKSPACE, capture_output=True, text=True, timeout=60)
    data = json.loads(out.stdout)
    ev = []
    for r in data.get("results", []):
        md = r.get("metadata", {})
        ev.append({"source": os.path.basename(r["source"]), "section": md.get("section", ""),
                   "date": _date(md.get("section", "")), "text": _clean(r.get("content", ""))})
    return _number(ev)


def _number(ev: list[dict]) -> list[dict]:
    # 날짜 오름차순: 뒤 번호일수록 최신 문서
    ev.sort(key=lambda e: e["date"])
    for i, e in enumerate(ev, 1):
        e["n"] = i
    return ev


def deep(query: str, k: int = 5):
    """autorag search 진행 문구를 줄 단위로 내보내고, 끝에 근거 목록을 돌려준다."""
    p = subprocess.Popen(["autorag", "search", query, "--top-k", str(k)], cwd=WORKSPACE,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    lines = []
    for line in p.stdout:
        line = line.rstrip("\n")
        lines.append(line)
        yield {"type": "progress", "line": line}
    p.wait()
    sources = []
    for l in lines:
        m = re.match(r"\s*source:\s*(.+)$", l)
        if m:
            sources.append(m.group(1).strip())
    ev = []
    for s in dict.fromkeys(sources):
        try:
            txt = open(s, encoding="utf-8").read()
        except OSError:
            continue
        head = txt.splitlines()[0].lstrip("# ") if txt else ""
        ev.append({"source": os.path.basename(s), "section": head, "date": _date(head),
                   "text": "\n".join(l for l in txt.splitlines() if "합성 데모 자료" not in l).strip()})
    answer = "\n".join(l for l in lines if l.startswith("**") or (l and not l[0].isdigit() and "source:" not in l and "location:" not in l))
    yield {"type": "deep_done", "evidence": _number(ev), "agent_answer": answer[-1500:]}
