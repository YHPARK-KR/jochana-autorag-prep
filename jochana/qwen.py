"""Qwen OpenAI 호환 API 호출."""
import json
import os
import re
import time

from openai import OpenAI

_client = None


def client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.environ["QWEN_API_KEY"], base_url=os.environ["QWEN_BASE_URL"], timeout=90)
    return _client


def chat_json(model: str, system: str, user: str, need: str | None = None, tries: int = 3) -> tuple[dict, dict]:
    """JSON 객체 하나를 받는다. need 키가 없으면 다시 묻는다. (결과, 메타)"""
    t = time.time()
    for i in range(tries):
        # 재시도 때는 캐시된 응답을 피하려고 요청 문구를 조금 바꾼다
        u = user if i == 0 else f"{user}\n\n(재요청 {i}: 근거 번호만 쓰지 말고 JSON 객체 전체로 답한다)"
        data, meta = _once(model, system, u, temperature=0 if i == 0 else 0.3)
        if not need or need in data:
            break
    meta["ms"] = int((time.time() - t) * 1000)
    meta["tries"] = i + 1
    return data, meta


def _once(model: str, system: str, user: str, temperature: float = 0) -> tuple[dict, dict]:
    t = time.time()
    r = client().chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format={"type": "json_object"},
        temperature=temperature,
        extra_body={"enable_thinking": False},
    )
    text = r.choices[0].message.content or "{}"
    m = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    meta = {"model": model, "ms": int((time.time() - t) * 1000),
            "tokens": getattr(r.usage, "total_tokens", None), "raw": text[:400]}
    return data, meta
