"""원문 대조 판정. 모델 좌석들의 답을 다수결로 합치지 않는다. 인용이 근거 원문에 실제로 있는지, 문단이 기준서 코퍼스에 있는지를
코드가 확인하고 상태(확정·검토 필요·보류·근거 없음)를 정한다."""
import re

CATEGORIES = ('영업', '투자', '재무', '보류')
MODES = ('none', 'invest', 'finance', 'both')


def squash(s):
    return re.sub(r'[\s·.,"\'“”‘’()\[\]]', '', s or '')


def para_key(p):
    """'53(a)' '문단 B48(c)' 'B48' → '53' 'B48'. 형식이 아니면 None."""
    m = re.search(r'(B?\d{1,3})', str(p).upper().replace('문단', ''))
    return m.group(1) if m else None


def quote_problems(quotes, evidence):
    """인용마다 번호가 있고 그 근거 원문에 문장이 그대로 있는지. 문제 목록을 돌려준다(빈 목록이면 통과)."""
    probs = []
    if not quotes:
        return ['인용이 없음']
    for q in quotes:
        t = squash(q.get('text'))
        try:
            ev = evidence[int(q.get('n')) - 1]
        except (TypeError, ValueError, IndexError):
            ev = None
        if ev is not None and len(t) >= 6 and t in squash(ev['text']):
            continue
        # 문장은 그대로인데 번호만 틀린 인용(실제 Qwen 실행에서 나옴)은 맞는 근거 번호로 고쳐 통과시킨다
        hit = next((i for i, e in enumerate(evidence) if len(t) >= 6 and t in squash(e['text'])), None)
        if hit is not None:
            q['n'] = hit + 1
        elif ev is None:
            probs.append(f"근거 번호 {q.get('n')}가 없음")
        else:
            probs.append(f"근거 {q.get('n')}에 인용 문장이 없음: {str(q.get('text'))[:40]}")
    return probs


def para_problems(paras, known):
    keys = [para_key(p) for p in paras or []]
    return [f'기준서 코퍼스에 없는 문단: {p}' for p, k in zip(paras or [], keys) if k not in known]


def decide(cls, audit, refute, evidence, known, name=''):
    """cls: 분류석 {category, paragraphs, quotes, reason}, audit: 감사석 {ok, problems}, refute: 반증석 {objection, alt_category, quotes, reason}"""
    cat = cls.get('category')
    grounding = quote_problems(cls.get('quotes'), evidence) + para_problems(cls.get('paragraphs'), known)
    if cat not in CATEGORIES:
        grounding.append(f'범주 값이 올바르지 않음: {cat}')
    out = {'grounded': not grounding, 'reasons': []}
    if grounding:
        return dict(out, category='보류', status='근거 없음', reasons=grounding)
    obj = (refute or {}).get('objection', 'none')
    refute_ok = not quote_problems((refute or {}).get('quotes'), evidence)
    if cat == '보류':
        return dict(out, category='보류', status='보류', reasons=[cls.get('reason', '')])
    alt = (refute or {}).get('alt_category')
    def fact(q):          # 이 회사 공시·조서에서 바로 이 계정 이름을 든 문장이어야 사실로 본다(실제 Qwen: 「금융업도 한다」만으로 매출액을 보류)
        if not str(q.get('n')).isdigit() or not 0 < int(q['n']) <= len(evidence):
            return False
        e = evidence[int(q['n']) - 1]
        return (e['kind'] == '공시' or bool(e.get('client'))) and squash(name) in squash(q.get('text'))
    facts = any(fact(q) for q in (refute or {}).get('quotes') or [])
    if obj == 'mixed_source' and refute_ok and facts and alt in ('영업', '투자', '재무') and alt != cat:   # 이 계정이 갈린다는 이 회사 사실이 있어야 보류
        return dict(out, category='보류', status='보류', reasons=['반증석: 원천에 따라 범주가 갈림 — ' + refute.get('reason', '')], proposed=cat, alt=alt)
    if obj == 'mixed_source' and refute_ok:     # 원천은 여럿이어도 다른 범주를 대지 못함(실제 Qwen: 매출액·수수료수익): 보류가 아니라 검토
        return dict(out, category=cat, status='검토 필요', reasons=['반증석: 원천이 여럿이나 갈라질 다른 범주는 제시 못 함 — ' + refute.get('reason', '')])
    if obj == 'other_category' and refute_ok and refute.get('alt_category') in CATEGORIES and refute.get('alt_category') != cat:
        return dict(out, category=cat, status='검토 필요', alt=refute['alt_category'], reasons=['반증석: ' + refute.get('reason', '')])
    if audit and audit.get('ok') is False and audit.get('problems'):
        probs = audit['problems'] if isinstance(audit['problems'], list) else [audit['problems']]   # 문자열 하나로 오는 답(실제 Qwen)
        return dict(out, category=cat, status='검토 필요', reasons=['감사석: ' + '; '.join(str(p) for p in probs)[:300]])
    return dict(out, category=cat, status='확정')


def decide_mode(ans, evidence):
    """주된 사업활동 판단석의 답 → 인용이 맞으면 제안 그대로, 아니면 none으로 두고 근거 없음 표시."""
    mode = ans.get('mode')
    probs = quote_problems(ans.get('quotes'), evidence)
    if mode not in MODES:
        probs.append(f'mode 값이 올바르지 않음: {mode}')
    if probs:
        return {'mode': 'none', 'status': '근거 없음', 'reasons': probs}
    return {'mode': mode, 'status': '제안', 'reasons': [ans.get('reason', '')]}
