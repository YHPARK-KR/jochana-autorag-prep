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


def chat_json(model: str, system: str, user: str) -> tuple[dict, dict]:
    """JSON 객체 하나를 받는다. (결과, 메타{model, ms, tokens})"""
    t = time.time()
    r = client().chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format={"type": "json_object"},
        temperature=0,
        extra_body={"enable_thinking": False},
    )
    text = r.choices[0].message.content or "{}"
    m = re.search(r"\{.*\}", text, re.S)
    data = json.loads(m.group(0)) if m else {}
    meta = {"model": model, "ms": int((time.time() - t) * 1000),
            "tokens": getattr(r.usage, "total_tokens", None)}
    return data, meta
