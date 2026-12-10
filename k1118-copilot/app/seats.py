"""모델 좌석. 서로의 답을 보지 않는다(감사석만 분류석 답을 받아 그 인용을 검토한다). 판정은 judge.py가 한다."""
import json

from .qwen import chat_json

MODE_KO = {'none': '특정 주요 영업활동 없음(일반 회사)', 'invest': '자산 투자가 주요 영업활동',
           'finance': '고객 금융 제공이 주요 영업활동', 'both': '자산 투자와 고객 금융 제공 둘 다'}

RULES = """규칙:
- 아래 「근거」 묶음에 있는 내용만 쓴다. 근거에 없는 사실·문단 번호는 쓰지 않는다.
- quotes의 text는 근거 원문에서 한 글자도 바꾸지 않고 옮긴 연속된 문장(10~80자)이다. n은 그 근거 번호다.
- 지금 손익계산서에서 어느 위치(영업이익 위/아래)에 있었는지는 범주 판단의 근거가 아니다. 계정의 성격과 주요 영업활동 전제로 판단한다.
- JSON 객체 하나만 답한다."""


def evidence_text(ev):
    return '\n\n'.join(f"[{e['n']}] ({e['kind']} · {e['ref']})\n{e['text']}" for e in ev)


def line_text(line, periods, mode):
    vals = ', '.join(f'{p}: {v:,}' if v is not None else f'{p}: -' for p, v in zip(periods, line['value']))
    return (f"계정: {line['name']}\nXBRL 계정 ID: {line.get('account_id') or '(없음)'}\n금액(손익 방향 부호): {vals}\n"
            f"현행 손익계산서 위치: {'영업이익 위' if line['above_op'] else '영업이익 아래'}\n주요 영업활동 전제: {MODE_KO[mode]}")


def main_business(company, ev):
    system = ('너는 K-IFRS 1118호(IFRS 18) 전환을 돕는 회계 감사인이다. 회사가 「특정 주요 영업활동」(49문단, B30~B41)을 가지는지 '
              '공시 근거로 판단한다. 판단은 주장이 아니라 사실과 증거에 기초한다(B33).\n' + RULES +
              '\n형식: {"mode": "none|invest|finance|both", "quotes": [{"n": 번호, "text": "원문 그대로"}], "reason": "두세 문장"}')
    user = f'회사: {company}\n\n근거:\n{evidence_text(ev)}'
    return chat_json('MAIN', system, user, need='mode')


def classify(line, periods, mode, ev):
    system = ('너는 K-IFRS 1118호(IFRS 18) 전환을 돕는 회계 감사인이다. 손익 계정 하나를 영업·투자·재무 범주 중 하나로 분류한다. '
              '공시와 자료만으로 원천을 가를 수 없는 혼합 계정(외환차이·파생상품 손익 등)이면 「보류」라고 답한다.\n' + RULES +
              '\n형식: {"category": "영업|투자|재무|보류", "paragraphs": ["53", "B48"], '
              '"quotes": [{"n": 번호, "text": "원문 그대로"}], "reason": "두세 문장"}')
    user = f'{line_text(line, periods, mode)}\n\n근거:\n{evidence_text(ev)}'
    return chat_json('CLASSIFY', system, user, need='category')


def audit(line, answer, ev):
    system = ('너는 인용 감사인이다. 분류 답이 인용한 문장이 근거에 실제로 있고, 그 문장과 문단이 정말 그 범주를 뒷받침하는지만 본다. '
              '범주를 새로 정하지 않는다. JSON 객체 하나만 답한다.\n형식: {"ok": true|false, "problems": ["문제 한 줄", ...]}')
    user = f"계정: {line['name']}\n\n분류 답:\n{json.dumps(answer, ensure_ascii=False)}\n\n근거:\n{evidence_text(ev)}"
    return chat_json('AUDIT', system, user, need='ok')


def refute(line, periods, mode, ev):
    system = ('너는 반증 담당 감사인이다. 이 계정을 하나의 범주로 단정하면 틀릴 수 있는 이유를 근거에서 찾는다. '
              '(1) 원천(영업 채권·차입금·투자 자산 등)에 따라 금액이 서로 다른 범주로 갈리면 mixed_source이고 alt_category에 갈라지는 다른 범주를 적는다. '
              '원천이 여럿이어도 모두 같은 범주로 가면 mixed_source가 아니다. 공시·내부자료에 이 계정 금액이 실제로 나뉜다는 문장이 있을 때만 mixed_source이고, '
              '「~일 수 있다」는 추측뿐이면 none이다. mixed_source면 quotes에 이 회사 공시(또는 이 회사 조서)에서 alt_category로 갈 원천이 이 계정 안에 실제로 들어 있음을 보여 주는 문장을 꼭 넣는다. '
              '법인 공통 방법론·메모의 일반 원칙만 있고 이 회사 사실이 없으면 none이다. 매출원가·판매비와관리비 안의 감가상각비·인건비 같은 영업 원가는 갈림이 아니다, '
              '(2) 다른 범주가 더 맞다는 근거가 있으면 other_category, (3) 반대 근거가 없으면 none.\n' + RULES +
              '\n형식: {"objection": "none|other_category|mixed_source", "alt_category": "영업|투자|재무|", '
              '"quotes": [{"n": 번호, "text": "원문 그대로"}], "reason": "두세 문장"}')
    user = f'{line_text(line, periods, mode)}\n\n근거:\n{evidence_text(ev)}'
    return chat_json('REFUTE', system, user, need='objection')
