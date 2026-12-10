"""A/B 채점: A = 분류석 단독(판정 전 답), B = 분류석 + 감사석·반증석 + 코드 판정. 변환 결과(results/*.json)를 다시 돌리지 않고 채점한다.
정답은 eval/gold.tsv(사람이 기준서를 보고 단 것). python -m eval.run"""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FS = {'연결': 'CFS', '별도': 'OFS', 'CFS': 'CFS', 'OFS': 'OFS'}


def norm(s):
    return ''.join(str(s).split())


def load_gold():
    rows = []
    with open(ROOT / 'eval' / 'gold.tsv', encoding='utf-8') as f:
        for r in csv.DictReader((l for l in f if not l.startswith('#')), delimiter='\t'):
            rows.append(r)
    return rows


def correct(pred, gold):
    """보류는 정답이 보류일 때만 맞다. 정답이 「A|보류」처럼 둘이면 어느 쪽이든 맞다."""
    return pred in gold.split('|')


def sign_test(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def main():
    gold = load_gold()
    results = {}
    for p in (ROOT / 'results').glob('*.json'):
        r = json.loads(p.read_text(encoding='utf-8'))
        results.setdefault((norm(r['company']), r['year'], r['fs']), r)
    a_ok = b_ok = n = a_ungrounded = b_final = wins = losses = 0
    missing = []
    for g in gold:
        r = results.get((norm(g['company']), int(g['year']), FS[g['fs']]))
        line = r and next((l for l in r['lines'] if norm(l['name']) == norm(g['line'])), None)
        if not line:
            missing.append(f"{g['company']} {g['year']} {g['line']}")
            continue
        n += 1
        a = line['classify'].get('category')
        b = line['decision']['category']
        ca, cb = correct(a, g['gold_category']), correct(b, g['gold_category'])
        a_ok += ca
        b_ok += cb
        wins += cb and not ca
        losses += ca and not cb
        a_ungrounded += not line['decision']['grounded']               # A는 근거 없는 답을 그대로 냈다
        if line['decision']['status'] != '근거 없음':
            b_final += 1
    if not n:
        print('채점할 줄이 없습니다. eval/gold.tsv를 채우고 해당 회사를 먼저 변환하세요.')
    else:
        print(f'채점 {n}줄')
        print(f'A 분류석 단독      정확도 {a_ok / n:.1%}   근거 없는 답 {a_ungrounded / n:.1%}')
        print(f'B 패널 + 원문 대조 정확도 {b_ok / n:.1%}   근거 없는 답 0건 (판정이 {a_ungrounded}건을 「근거 없음 → 보류」로 돌림, 최종 범주 {b_final}건)')
        print(f'B가 이긴 줄 {wins}, 진 줄 {losses}, 부호검정 p = {sign_test(wins, losses):.3f}')
    if missing:
        print('결과가 없는 정답 줄:', *missing[:20], sep='\n  ')


if __name__ == '__main__':
    main()
