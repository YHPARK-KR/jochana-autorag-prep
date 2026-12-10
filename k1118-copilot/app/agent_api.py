"""/api/agent: 계정 하나를 AutoRAG Agent(판단 모델 Qwen)로 더 찾는다. SSE로 진행·첫 답·검증 답을 보낸다."""
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from . import agent

router = APIRouter()
WEB = Path(__file__).resolve().parent.parent / 'web'


def question(account, now=''):
    where = f' 현행 손익계산서에서는 {now}에 있다.' if now else ''
    return (f'「{account}」 계정은 K-IFRS 1118호(IFRS 18)에서 영업·투자·재무·법인세·중단영업 중 어느 범주로 분류해야 하나?{where} '
            '근거가 된 기준서 문단 번호와 회사 공시 문장을 들어 답하고, 판단이 갈리면 어떤 조건에서 갈리는지 말하라.')


@router.get('/api/agent')
def ask(account: str = '', q: str = '', now: str = ''):
    if not (q or account) or len(q or account) > 300:
        raise HTTPException(400, '계정명이나 질문을 넣어 주세요.')
    text = q or question(account, now)

    def gen():
        yield f'data: {json.dumps({"type": "start", "query": text, "model": agent.agent_model()}, ensure_ascii=False)}\n\n'
        try:
            for e in agent.search(text):
                yield f'data: {json.dumps(e, ensure_ascii=False)}\n\n'
        except Exception as e:                    # 화면에 그대로 보여 준다
            yield f'data: {json.dumps({"type": "done", "ok": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False)}\n\n'
    return StreamingResponse(gen(), media_type='text/event-stream')


@router.get('/agent.js')
def script():
    return FileResponse(WEB / 'agent.js', media_type='text/javascript')
