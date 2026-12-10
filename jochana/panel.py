"""답변석 + 독립 검증 패널(인용 감사석·반증석) + 원문 대조 판정."""
import os
import re
from concurrent.futures import ThreadPoolExecutor

from .qwen import chat_json

ANSWER_MODEL = os.environ.get("JOCHANA_ANSWER_MODEL", "qwen4-max")
AUDIT_MODEL = os.environ.get("JOCHANA_AUDIT_MODEL", "qwen3.8-max")
REFUTE_MODEL = os.environ.get("JOCHANA_REFUTE_MODEL", "qwen4-35b-a3b")

STATUSES = ["확정", "변경됨", "취소됨", "미확정", "문서에 없음"]


def _ev_block(ev: list[dict]) -> str:
    return "\n\n".join(f"[{e['n']}] {e['source']} · {e['section']}\n{e['text']}" for e in ev)


ANSWER_SYS = """너는 사용자의 문서에서 약속(누가·무엇을·언제까지)을 찾아 답한다.
근거 문단만 사용한다. 근거 번호 목록만 답하지 말고, 반드시 아래 키를 모두 가진 JSON 객체 하나로 답한다.
status는 확정·변경됨·취소됨·미확정·문서에 없음 중 하나, due는 YYYY-MM-DD HH:MM 또는 null.
형식 예시(값은 예시일 뿐):
{"status": "확정", "owner": "가람", "action": "현수막 주문", "due": "2026-01-02 15:00", "cites": [2],
 "quote": "가람 담당 · 현수막 주문 · 2026-01-02 15:00까지.", "answer": "가람이 1월 2일 15시까지 현수막을 주문하기로 했습니다."}"""

AUDIT_SYS = """너는 인용 감사관이다. 다른 모델의 답이 인용한 근거 문단에 실제로 적혀 있는지만 검사한다.
담당자 이름과 기한(날짜·시각)이 인용 문단에 글자 그대로 있는지 본다. 추측하지 않는다. JSON으로만 답한다:
{"supported": true|false, "problems": ["무엇이 근거와 다른지"], "owner_in_text": "근거에 적힌 담당자 또는 null", "due_in_text": "근거에 적힌 기한 YYYY-MM-DD HH:MM 또는 null"}"""

REFUTE_SYS = """너는 반증 담당이다. 다른 모델의 답을 뒤집을 증거를 찾는다.
근거 번호가 클수록 나중 문서다. 나중 문서에 같은 일의 변경·취소·미정 기록이 있는지, 문서끼리 충돌하는지 본다.
같은 일에 대한 기록이 아니면 무시한다. 근거에 그 일 자체가 없으면 found_in_docs=false. JSON으로만 답한다:
{"overturn": true|false, "status": "확정|변경됨|취소됨|미확정|문서에 없음", "owner": "이름 또는 null",
 "due": "YYYY-MM-DD HH:MM 또는 null", "quote": "뒤집는 근거 한 줄을 그대로", "found_in_docs": true|false, "reason": "한 문장"}"""


ANSWER_FALLBACK = os.environ.get("JOCHANA_ANSWER_FALLBACK", "qwen3.8-max")


def answer(q: str, ev: list[dict]) -> tuple[dict, dict]:
    u = f"질문: {q}\n\n근거:\n{_ev_block(ev)}"
    a, m = chat_json(ANSWER_MODEL, ANSWER_SYS, u, need="status", tries=2)
    if "status" not in a:  # qwen4-max가 가끔 근거 번호만 돌려준다 → 대체 모델
        a, m2 = chat_json(ANSWER_FALLBACK, ANSWER_SYS, u, need="status")
        m = dict(m2, ms=m["ms"] + m2["ms"], fallback_from=ANSWER_MODEL)
    return a, m


def audit(q: str, ev: list[dict], a: dict) -> tuple[dict, dict]:
    return chat_json(AUDIT_MODEL, AUDIT_SYS,
                     f"질문: {q}\n\n검사할 답: {a}\n\n근거:\n{_ev_block(ev)}", need="supported")


def refute(q: str, ev: list[dict], a: dict) -> tuple[dict, dict]:
    return chat_json(REFUTE_MODEL, REFUTE_SYS,
                     f"질문: {q}\n\n뒤집어 볼 답: {a}\n\n근거(번호 클수록 최신):\n{_ev_block(ev)}", need="overturn")


def _norm(s) -> str:
    return re.sub(r"\s+", "", str(s or ""))


def _in(needle, hay: str) -> bool:
    n = _norm(needle)
    return bool(n) and n in _norm(hay)


def judge(ev: list[dict], a: dict, au: dict, rf: dict) -> dict:
    """다수결이 아니라 원문 문자열 대조로 판정한다."""
    all_text = "\n".join(e["text"] for e in ev)
    cited = "\n".join(e["text"] for e in ev if e["n"] in (a.get("cites") or [])) or all_text
    checks = []

    # 1) 반증석이 원문 인용으로 뒤집으면 채택
    if rf.get("overturn") and _in(rf.get("quote"), all_text) and rf.get("status") in STATUSES:
        ok_vals = all(_in(v, rf["quote"]) for v in (rf.get("owner"), rf.get("due")) if v)
        if ok_vals:
            checks.append(f"반증 채택: 원문에 「{rf['quote']}」 있음")
            return {"status": rf["status"], "owner": rf.get("owner"), "due": rf.get("due"),
                    "quote": rf["quote"], "checks": checks, "by": "반증석"}
        checks.append("반증 기각: 반증석이 든 값이 인용 문장에 없음")
    elif rf.get("overturn"):
        checks.append("반증 기각: 반증석 인용이 원문에 없음")

    st = a.get("status")
    if st == "문서에 없음":
        if rf.get("found_in_docs") and rf.get("overturn"):
            checks.append("답은 「없음」인데 반증석이 근거를 주장 → 보류")
            return {"status": "보류", "checks": checks, "by": "판정"}
        checks.append("답변석·반증석 모두 근거 없음")
        return {"status": "문서에 없음", "checks": checks, "by": "답변석"}

    # 2) 답변 값이 인용 문단에 글자 그대로 있는가
    parts = [x for x in re.split(r"\s*(?:/|\n|\|)\s*", str(a.get("quote") or "")) if x.strip()]
    quote_ok = bool(parts) and all(_in(x.lstrip("- "), all_text) for x in parts)
    owner_ok = (not a.get("owner")) or _in(a.get("owner"), cited)
    due_ok = (not a.get("due")) or _in(a.get("due"), cited)
    checks.append(f"인용 원문 일치 {'O' if quote_ok else 'X'} · 담당자 {'O' if owner_ok else 'X'} · 기한 {'O' if due_ok else 'X'}")
    if au.get("supported") is False:
        checks.append("인용 감사석: " + "; ".join(au.get("problems") or ["근거 불일치"]))
    if quote_ok and owner_ok and due_ok and au.get("supported") is not False:
        return {"status": st if st in STATUSES else "확정", "owner": a.get("owner"), "due": a.get("due"),
                "quote": a.get("quote"), "checks": checks, "by": "답변석"}
    return {"status": "보류", "owner": a.get("owner"), "due": a.get("due"), "checks": checks, "by": "판정"}


def run(q: str, ev: list[dict]) -> dict:
    a, am = answer(q, ev)
    with ThreadPoolExecutor(2) as ex:
        fa, fr = ex.submit(audit, q, ev, a), ex.submit(refute, q, ev, a)
        (au, aum), (rf, rfm) = fa.result(), fr.result()
    return {"answer": a, "audit": au, "refute": rf, "verdict": judge(ev, a, au, rf),
            "calls": [dict(am, seat="답변석"), dict(aum, seat="인용 감사석"), dict(rfm, seat="반증석")]}
