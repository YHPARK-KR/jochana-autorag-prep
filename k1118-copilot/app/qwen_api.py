"""/api/qwen/*: Qwen API 연결 상태·키 입력·연결 시험·최근 호출 기록. 키 값은 응답·화면에 전혀 싣지 않는다(운영진 공지: 저장소·영상에 키 노출 금지)."""
import os
import time
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import agent, qwen

router = APIRouter()
WEB = Path(__file__).resolve().parent.parent / 'web'
DEFAULT_BASE = 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1'


def status():
    key = os.environ.get('QWEN_API_KEY', '')
    base = os.environ.get('QWEN_BASE_URL', DEFAULT_BASE)
    return {'ready': bool(key), 'key': '설정됨(값은 화면에 표시하지 않음)' if key else '',
            'base_host': '.'.join(['ws-…'] + urlparse(base).netloc.split('.')[1:]) if urlparse(base).netloc.startswith('ws-') else urlparse(base).netloc, 'api': 'OpenAI 호환 /chat/completions',
            'seats': [{'seat': '분류석', 'model': qwen.model('CLASSIFY')}, {'seat': '감사석', 'model': qwen.model('AUDIT')},
                      {'seat': '반증석', 'model': qwen.model('REFUTE')}, {'seat': '주요 영업활동', 'model': qwen.model('MAIN')},
                      {'seat': '대체', 'model': qwen.model('FALLBACK')},
                      {'seat': 'AutoRAG Agent 판단', 'model': agent.agent_model()},
                      {'seat': 'AutoRAG 검색 임베딩', 'model': agent.EMBED_MODEL if os.environ.get('K1118_EMBEDDER', 'qwen-api') != 'local' else 'Qwen3-Embedding-0.6B(로컬)'}]}


@router.get('/api/qwen/status')
def get_status():
    return status()


class Key(BaseModel):
    key: str
    base_url: str = ''


@router.post('/api/qwen/key')
def set_key(k: Key):
    """키를 이 서버 프로세스 메모리에만 둔다(파일에 쓰지 않음). AutoRAG Agent도 같은 환경변수를 읽는다."""
    key, base = k.key.strip(), k.base_url.strip()
    if len(key) < 8 or len(key) > 300:
        raise HTTPException(400, 'API 키를 확인해 주세요.')
    if base and not base.startswith('https://'):
        raise HTTPException(400, '주소는 https:// 로 시작해야 합니다.')
    os.environ['QWEN_API_KEY'] = key
    if base:
        os.environ['QWEN_BASE_URL'] = base
    qwen._client = None                     # 새 키로 다시 연결
    return ping()


@router.post('/api/qwen/ping')
def ping():
    """실제 Qwen 호출 한 번으로 연결을 확인한다."""
    if not qwen.ready():
        raise HTTPException(400, 'Qwen API 키가 없습니다.')
    m, t0 = qwen.model('CLASSIFY'), time.time()
    try:
        r = qwen.client().chat.completions.create(
            model=m, temperature=0, max_tokens=80, extra_body={'enable_thinking': False},
            messages=[{'role': 'system', 'content': '너는 K-IFRS 1118호 전환을 돕는 회계 보조다. 한 줄로만 답한다.'},
                      {'role': 'user', 'content': 'K-IFRS 1118호가 손익의 수익·비용을 나누는 다섯 범주 이름을 기준서 용어(영업, 투자, 재무, 법인세, 중단영업) 그대로 쉼표로 나열하고, 영업손익이 어떤 범주의 합인지 한 구절 덧붙여라.'}])
        ms, tok = int((time.time() - t0) * 1000), getattr(r.usage, 'total_tokens', None)
        qwen.record('연결 시험', m, ms, True, tok)
        return dict(status(), ok=True, model=m, ms=ms, tokens=tok, reply=(r.choices[0].message.content or '').strip()[:200])
    except Exception as e:
        ms = int((time.time() - t0) * 1000)
        qwen.record('연결 시험', m, ms, False, error=type(e).__name__)
        return dict(status(), ok=False, model=m, ms=ms, error=f'{type(e).__name__}: {str(e)[:200]}')


@router.get('/api/qwen/calls')
def calls(after: int = 0):
    return [c for c in list(qwen.CALLS) if c['id'] > after]


@router.get('/qwen.js')
def script():
    return FileResponse(WEB / 'qwen.js', media_type='text/javascript')
