"""/api/agent: 계정 하나를 AutoRAG Agent(판단 모델 Qwen)로 더 찾는다. SSE로 진행·첫 답·검증 답을 보낸다."""
import hashlib
import json
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from . import agent, qwen

router = APIRouter(on_startup=[agent.ensure_qwen_embedder])   # 검색 임베딩도 Qwen API로
WEB = Path(__file__).resolve().parent.parent / 'web'
CACHE = Path(__file__).resolve().parent.parent / 'results' / 'agent'      # 한 번 찾은 답(시연에서 바로 보여 주기)


def cache_file(text):
    return CACHE / (hashlib.sha1(f'{agent.agent_model()}|{text}'.encode('utf-8')).hexdigest()[:16] + '.json')


def question(account, now='', company=''):
    who = f'{company} ' if company else ''
    where = f' 현행 손익계산서에서는 {now}에 있다.' if now else ''
    return (f'{who}「{account}」 계정은 K-IFRS 1118호(IFRS 18)에서 영업·투자·재무·법인세·중단영업 중 어느 범주로 분류해야 하나?{where} '
            '근거가 된 기준서 문단 번호와 회사 공시 문장을 들어 답하고, 판단이 갈리면 어떤 조건에서 갈리는지 말하라.')


@router.get('/api/agent')
def ask(account: str = '', q: str = '', now: str = '', company: str = '', fresh: bool = False):
    if not (q or account) or len(q or account) > 300:
        raise HTTPException(400, '계정명이나 질문을 넣어 주세요.')
    text = q or question(account, now, company[:60])
    f = cache_file(text)

    def sse(e):
        return f'data: {json.dumps(e, ensure_ascii=False)}\n\n'

    def gen():
        if f.exists() and not fresh:              # 저장된 답: 다시 찾지 않고 그대로 보낸다
            saved = json.loads(f.read_text(encoding='utf-8'))
            yield sse({'type': 'start', 'query': text, 'model': saved['model'], 'cached': saved['saved_at']})
            for e in saved['events']:
                yield sse(e)
            return
        yield sse({'type': 'start', 'query': text, 'model': agent.agent_model()})
        events, t0 = [], time.time()
        qwen.record('AutoRAG Agent 시작', agent.agent_model(), 0, None)
        try:
            for e in agent.search(text):
                if e['type'] != 'progress':
                    e = dict(e, sec=round(time.time() - t0))     # 걸린 시간도 함께 저장한다
                    events.append(e)
                yield sse(e)
        except Exception as e:                    # 화면에 그대로 보여 준다
            yield sse({'type': 'done', 'ok': False, 'error': f'{type(e).__name__}: {e}'})
            return
        qwen.record('AutoRAG Agent', agent.agent_model(), int((time.time() - t0) * 1000), bool(events and events[-1].get('ok')))
        if events and events[-1].get('ok'):
            CACHE.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps({'query': text, 'model': agent.agent_model(), 'saved_at': time.strftime('%Y-%m-%d %H:%M'),
                                     'events': events}, ensure_ascii=False, indent=1), encoding='utf-8')
    return StreamingResponse(gen(), media_type='text/event-stream')


@router.get('/agent.js')
def script():
    return FileResponse(WEB / 'agent.js', media_type='text/javascript')
