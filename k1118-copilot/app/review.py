"""회계사 판단 기록: 화면에서 확정한 범주·원천별 비율을 고객사별 내부자료(corpus/firm/판단기록_회사.md)로 남긴다.
같은 파일이 다음 변환의 근거(검색)이자 같은 계정을 바로 확정하는 기록이다. 법인 자료라 git에는 올리지 않는다(.gitignore)."""
import re
import time

from . import corpus
from .statement import bare

CATS3 = ('영업', '투자', '재무')
HEAD = '| 계정 | 재무제표 | 범주 | 메모 | 회계연도 | 기록 일시 |\n|---|---|---|---|---|---|\n'


def path(company):
    return corpus.CORPUS / 'firm' / f'판단기록_{corpus.safe(company)}.md'


def describe(parts):
    return ' · '.join(f"{p['category']} {p['share']:.0%}" for p in parts)


def check_parts(parts):
    """화면에서 온 값(신뢰 경계): 범주 셋 중 하나, 비율 0 초과, 합 100%."""
    if not parts or any(p.get('category') not in CATS3 or not 0 < float(p.get('share', 0)) <= 1 for p in parts):
        raise ValueError('범주는 영업·투자·재무, 비율은 0 초과 100% 이하여야 합니다.')
    if abs(sum(float(p['share']) for p in parts) - 1) > 0.001 or len({p['category'] for p in parts}) != len(parts):
        raise ValueError('비율 합이 100%이고 범주가 겹치지 않아야 합니다.')
    return [{'category': p['category'], 'share': round(float(p['share']), 4)} for p in parts]


def save(company, fs, year, name, parts, note):
    p = path(company)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f'# 회계사 판단 기록 — {company}\n\n- 이 법인 회계사가 화면에서 확정한 범주와 원천별 비율. 다음 변환에서 같은 계정은 이 판단을 먼저 쓴다.\n\n' + HEAD, encoding='utf-8')
    cell = lambda s: re.sub(r'[|\n\r]+', ' / ', str(s)).strip()
    with p.open('a', encoding='utf-8') as fh:
        fh.write(f"| {cell(name)} | {'연결' if fs == 'CFS' else '별도'} | {describe(parts)} | {cell(note)} | {year} | {time.strftime('%Y-%m-%d %H:%M')} |\n")


def load(company, fs):
    """계정(번호·주석 뗀 이름) → 가장 최근 판단 {'parts', 'note', 'year', 'row'}."""
    p = path(company)
    out = {}
    if not p.exists():
        return out
    want = '연결' if fs == 'CFS' else '별도'
    for row in p.read_text(encoding='utf-8').splitlines():
        c = [x.strip() for x in row.strip().strip('|').split('|')]
        if len(c) != 6 or c[1] != want:
            continue
        parts = [{'category': k, 'share': float(v) / 100} for k, v in re.findall(r'(영업|투자|재무) (\d+(?:\.\d+)?)%', c[2])]
        if parts and c[4].isdigit():
            out[bare(c[0])] = {'parts': parts, 'note': c[3], 'year': int(c[4]), 'row': row}
    return out
