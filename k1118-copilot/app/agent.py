"""AutoRAG Agent(`autorag search`) 호출. lite retrieve와 달리 AutoRAG 안의 판단 모델(Qwen)이
검색어를 만들고, 문서를 읽고, 근거를 골라 답한 뒤 원문으로 다시 검증한다.

판단 모델은 프로젝트 전용 AutoRAG 설정(autorag/config.json)의 model·jev 칸에 Qwen을 넣어 지정한다."""
import json
import os
import subprocess

from . import corpus

AGENT_MODEL_ENV = 'K1118_AGENT_MODEL'


def agent_model():
    return os.environ.get(AGENT_MODEL_ENV, 'qwen4-max')


def qwen_model():
    return {
        'provider': 'qwen',
        'id': agent_model(),
        'api': 'openai-completions',
        'baseUrl': os.environ.get('QWEN_BASE_URL', 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1').rstrip('/'),
        'apiKeyEnv': 'QWEN_API_KEY',
    }


def ensure_qwen_config():
    """AutoRAG 설정의 판단 모델을 Qwen으로 맞춘다. 키 값은 설정 파일에 쓰지 않고 환경변수 이름만 적는다."""
    if not corpus.CONFIG.exists():
        ok, msg = corpus.refresh()
        if not ok:
            raise RuntimeError(msg[-300:])
    c = json.loads(corpus.CONFIG.read_text(encoding='utf-8'))
    m = qwen_model()
    if c.get('model') == m and c.get('jev') == {'backend': 'sllm', 'sllm': {'model': m}}:
        return
    c['model'] = m
    c['jev'] = {'backend': 'sllm', 'sllm': {'model': m}}
    c['queryDecomposition'] = False          # 기본값(openrouter 모델)을 쓰지 않는다
    corpus.CONFIG.write_text(json.dumps(c, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def _envelopes(buf):
    """버퍼에서 완성된 JSON 객체를 꺼낸다. 진행 줄은 한 줄, 답 봉투는 여러 줄로 온다."""
    dec = json.JSONDecoder()
    out = []
    while True:
        s = buf.lstrip()
        if not s.startswith('{'):
            i = s.find('{')
            if i < 0:
                return out, ''
            s = s[i:]
        try:
            obj, end = dec.raw_decode(s)
        except json.JSONDecodeError:
            return out, s
        out.append(obj)
        buf = s[end:]


def _results(resp):
    return [{'n': r.get('number'), 'title': r.get('title'), 'summary': r.get('summary'),
             'source': os.path.basename(r.get('source', '')),
             'section': ((r.get('locations') or [{}])[0]).get('section')} for r in resp.get('results', [])]


def search(query, top_k=4, final_thinking='low'):
    """`autorag search --json`을 돌리며 사건을 차례로 내보낸다.
    {'type':'progress','text'} → {'type':'preliminary','answer','results'} → {'type':'final',...} → {'type':'done','ok'}
    판단 모델 점검이 순간적으로 실패하면(종료 코드 3) 한 번 더 시도한다."""
    ensure_qwen_config()
    exe = corpus.autorag_bin()
    if not exe:
        yield {'type': 'done', 'ok': False, 'error': 'autorag CLI가 없습니다.'}
        return
    cmd = [exe, 'search', query, '--top-k', str(top_k), '--json', '--fast-thinking', 'off', '--final-thinking', final_thinking]
    for attempt in (1, 2):
        p = subprocess.Popen(cmd, cwd=corpus.ROOT, env=corpus.env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding='utf-8', bufsize=1)
        buf, seen = '', 0
        for line in p.stdout:
            buf += line
            objs, buf = _envelopes(buf)
            for o in objs:
                if o.get('type') == 'progress':
                    yield {'type': 'progress', 'text': o.get('text', '')}
                    continue
                resp = o.get('response', o)
                if not resp.get('answer') and not resp.get('results'):
                    continue                       # 실패 봉투(빈 답)는 화면에 내보내지 않는다
                seen += 1
                yield {'type': 'preliminary' if seen == 1 else 'final', 'answer': resp.get('answer', ''),
                       'results': _results(resp)}
        p.wait()
        if p.returncode == 3 and seen == 0 and attempt == 1:
            yield {'type': 'progress', 'text': '판단 모델(Qwen) 점검 실패, 다시 시도합니다.'}
            continue
        break
    yield {'type': 'done', 'ok': p.returncode == 0, 'code': p.returncode, 'model': agent_model(),
           'error': buf.strip()[-300:] if p.returncode else None}
