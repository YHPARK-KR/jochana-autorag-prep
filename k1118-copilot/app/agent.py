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
