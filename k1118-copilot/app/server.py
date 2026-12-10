"""웹 서버: / (화면), /api/convert (SSE로 단계별 진행), /api/results (저장된 결과), /api/suggest (회사명 후보)."""
import json
import queue
import threading
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from . import agent_api, qwen_api, convert as conv, dart, judge, statement
from .env import load

load()
app = FastAPI(title='k1118-copilot')
app.include_router(agent_api.router)          # /api/agent: AutoRAG Agent(판단 모델 Qwen)로 더 찾기
app.include_router(qwen_api.router)           # /api/qwen: Qwen API 연결 상태·키 입력·연결 시험·호출 기록
WEB = Path(__file__).resolve().parent.parent / 'web'


def sse(kind, data):
    return f'data: {json.dumps({"type": kind, "data": data}, ensure_ascii=False)}\n\n'


@app.get('/')
def index():
    return FileResponse(WEB / 'index.html')


@app.get('/api/suggest')
def suggest(q: str):
    return dart.suggest(q)


@app.get('/api/results')
def results():
    files = sorted(conv.RESULTS.glob('*.json'), key=lambda p: -p.stat().st_mtime) if conv.RESULTS.exists() else []
    return [p.name for p in files]


@app.get('/api/results/{name}')
def result(name: str):
    p = conv.RESULTS / name
    if p.parent != conv.RESULTS or p.suffix != '.json' or not p.exists():     # 경로 밖 파일을 열지 않는다
        raise HTTPException(404)
    r = json.loads(p.read_text(encoding='utf-8'))
    snap = dart.snap_path(r['company'], r['year'], r['fs'])
    if 'original' not in r and snap.exists():                   # 「전환 전」 표가 생기기 전에 만든 결과: 저장된 공시에서 채운다
        f = json.loads(snap.read_text(encoding='utf-8'))
        r['original'] = conv.original_of(statement.shape(f['lines']))
        r.setdefault('unit', f.get('unit'))
    return r


@app.get('/review.js')
def review_js():
    return FileResponse(WEB / 'review.js', media_type='text/javascript')


@app.post('/api/accept')
def accept(b: dict = Body(...)):
    """회계사 판단 저장: {company, year, fs, mode, order, parts: [{category, share}], note} → 다시 계산한 결과."""
    try:
        return conv.accept(str(b['company']), int(b['year']), str(b['fs']), str(b['mode']), b['order'], b['parts'], str(b.get('note', ''))[:300])
    except FileNotFoundError as e:
        raise HTTPException(404, f'결과나 저장본이 없습니다: {e}')
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(400, str(e))


@app.get('/api/convert')
def convert(company: str, year: int, fs: str = 'CFS', mode: str = '', refresh: bool = False):
    if fs not in ('CFS', 'OFS') or (mode and mode not in judge.MODES) or not 2000 <= year <= 2100:
        raise HTTPException(400, '입력값이 올바르지 않습니다.')
    q = queue.Queue()

    def work():
        try:
            r = conv.convert(company, year, fs, mode or None, refresh, progress=lambda k, d: q.put((k, d)))
            q.put(('result', r['file']))
        except Exception as e:                            # 화면에 그대로 보여 준다
            q.put(('error', f'{type(e).__name__}: {e}'))
        q.put(None)
    threading.Thread(target=work, daemon=True).start()

    def gen():
        while (item := q.get()) is not None:
            yield sse(*item)
    return StreamingResponse(gen(), media_type='text/event-stream')
