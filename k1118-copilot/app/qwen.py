"""Qwen 호출(OpenAI 호환 모드). JSON 객체 하나를 받는다. 형식이 틀리면 대체 모델로 한 번 더 묻는다."""
import json
import os
import re
import time

from openai import OpenAI

_client = None


def ready():
    return bool(os.environ.get('QWEN_API_KEY'))


def client():
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.environ['QWEN_API_KEY'], timeout=120,
                         base_url=os.environ.get('QWEN_BASE_URL', 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1'))
    return _client


def model(seat):
    defaults = {'CLASSIFY': 'qwen4-max', 'AUDIT': 'qwen3.8-max', 'REFUTE': 'qwen4-35b-a3b', 'MAIN': 'qwen4-max', 'FALLBACK': 'qwen3.8-max'}
    return os.environ.get(f'K1118_{seat}_MODEL', defaults[seat])


def parse(text):
    m = re.search(r'\{.*\}', text or '', re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        d = None
    return d if isinstance(d, dict) else None


def chat_json(seat, system, user, need):
    """(답 dict, 메타). need 키가 없거나 JSON이 아니면 대체 모델로 다시 묻는다. 둘 다 실패하면 ({}, 메타)."""
    t0 = time.time()
    tries = []
    for m in (model(seat), model('FALLBACK')):
        try:
            r = client().chat.completions.create(
                model=m, temperature=0, response_format={'type': 'json_object'},
                messages=[{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
                extra_body={'enable_thinking': False})
            text = r.choices[0].message.content
            d = parse(text)
            tries.append({'model': m, 'ok': bool(d and need in d), 'tokens': getattr(r.usage, 'total_tokens', None)})
            if d and need in d:
                return d, {'model': m, 'ms': int((time.time() - t0) * 1000), 'tries': tries}
        except Exception as e:                       # 모델 이름 오류·시간 초과 등: 다음 모델로
            tries.append({'model': m, 'ok': False, 'error': str(e)[:200]})
    return {}, {'model': None, 'ms': int((time.time() - t0) * 1000), 'tries': tries}
