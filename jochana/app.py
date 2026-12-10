"""웹 서버: /api/ask (SSE로 단계별 진행 전송), / (화면)."""
import json
import pathlib
import time

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse

from . import panel, retrieve

app = FastAPI(title="jochana 약속 지킴이")
WEB = pathlib.Path(__file__).resolve().parent.parent / "web"


def _sse(obj) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/ask")
def ask(q: str, deep: bool = False):
    def gen():
        t0 = time.time()
        if deep:
            yield _sse({"type": "stage", "stage": "autorag", "msg": "AutoRAG Agent(autorag search, 판단 모델 qwen4-max) 실행"})
            ev = []
            for e in retrieve.deep(q):
                if e["type"] == "deep_done":
                    ev = e["evidence"]
                    yield _sse({"type": "agent_answer", "text": e["agent_answer"]})
                else:
                    yield _sse(e)
        else:
            yield _sse({"type": "stage", "stage": "retrieve", "msg": "AutoRAG 하이브리드 검색(autorag lite retrieve)"})
            ev = retrieve.lite(q)
        yield _sse({"type": "evidence", "evidence": ev, "ms": int((time.time() - t0) * 1000)})
        yield _sse({"type": "stage", "stage": "panel", "msg": f"답변석 {panel.ANSWER_MODEL} → 인용 감사석 {panel.AUDIT_MODEL} · 반증석 {panel.REFUTE_MODEL}"})
        r = panel.run(q, ev)
        r["total_ms"] = int((time.time() - t0) * 1000)
        yield _sse({"type": "result", **r})
    return StreamingResponse(gen(), media_type="text/event-stream")
