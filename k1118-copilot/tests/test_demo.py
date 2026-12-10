"""시연 시나리오 끝까지 돌리기(키·네트워크 불필요): 가상 회사 누리온로보틱스 + 가상 다온회계법인 내부자료.
Qwen 자리에는 근거 원문만 인용하는 가짜 좌석을 넣고, 검색·판정·3개년 손익계산서는 실제 코드로 돈다."""
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import convert, corpus, qwen, retrieve

GOLD = {'할부금융 이자수익': '영업', '투자부동산 임대수익': '투자', '예금이자수익': '투자', '사채 이자비용': '재무',
        '리스부채 이자비용': '재무', '할부금융 차입금 이자비용': '영업', '관계기업투자손익 (주석 12)': '투자',
        '당기손익-공정가치측정금융자산 평가이익': '투자'}
META = {'model': 'fake-qwen', 'ms': 0, 'tries': [{'model': 'fake-qwen', 'ok': True, 'tokens': 0}]}


def blocks(user):
    return {int(n): t for n, t in re.findall(r'\[(\d+)\] \([^\n]*\)\n(.*?)(?=\n\n\[\d+\] \(|\Z)', user, re.S)}


def quote(ev, word=''):
    """word가 든 근거에서 그 단어 주변 20자를 원문 그대로 인용한다."""
    for n, t in ev.items():
        body = t.split('\n', 1)[-1]
        i = body.find(word)
        if i >= 0 and len(body) >= 10:
            return {'n': n, 'text': body[max(0, i - 5):max(0, i - 5) + 20]}
    n, t = next(iter(ev.items()))
    return {'n': n, 'text': t.split('\n', 1)[-1][:20]}


def fake_chat(seat, system, user, need):
    ev = blocks(user)
    name = (re.search(r'계정: (.+)', user) or [None, ''])[1]
    if seat == 'MAIN':
        return {'mode': 'finance', 'quotes': [quote(ev, '할부금융')], 'reason': '고객 금융'}, META
    if seat == 'CLASSIFY':
        return {'category': GOLD.get(name, '영업'), 'paragraphs': ['47'], 'quotes': [quote(ev)], 'reason': '시험'}, META
    if seat == 'AUDIT':
        return {'ok': True, 'problems': []}, META
    if name.startswith('외환'):
        return {'objection': 'mixed_source', 'alt_category': '재무', 'quotes': [quote(ev, '외환차익 | 기타수익')], 'reason': '사채 환산분'}, META
    return {'objection': 'none', 'alt_category': '', 'quotes': [], 'reason': ''}, META


class Demo(unittest.TestCase):
    def test_nurion_end_to_end(self):
        def no_autorag(*a, **k):
            raise RuntimeError('시험에서는 AutoRAG를 끈다')
        with mock.patch.object(qwen, 'ready', return_value=True), mock.patch('app.seats.chat_json', fake_chat), \
                mock.patch.object(corpus, 'refresh', return_value=(False, '시험')), mock.patch.object(retrieve, 'autorag', no_autorag), \
                tempfile.TemporaryDirectory() as tmp, mock.patch.object(convert, 'RESULTS', Path(tmp)):   # 실제 Qwen 결과 파일을 덮어쓰지 않게
            r = convert.convert('누리온로보틱스', 2025, 'CFS')
        self.assertEqual(r['main']['mode'], 'finance')
        self.assertTrue(r['shape_ok'])
        self.assertTrue(r['statement']['ok'], r['statement']['checks'])          # 3개년 세전이익·당기순이익 일치
        by = {l['name']: l['decision'] for l in r['lines']}
        self.assertEqual(len(by), 16)
        self.assertEqual(by['외환차익']['status'], '보류')                         # 원천 혼재 → 반증석이 보류로
        self.assertEqual(by['투자부동산 임대수익']['category'], '투자')            # 1차 매핑 초안의 오류를 따르지 않음
        self.assertEqual(by['사채 이자비용']['category'], '재무')
        kinds = {e['kind'] for l in r['lines'] for e in l['evidence']}
        self.assertEqual(kinds, {'기준서', '공시', '내부자료'})
        self.assertEqual(r['usage']['qwen']['fake-qwen']['calls'], 1 + 16 * 3)
        self.assertEqual(r['original'][0]['name'], '매출액 (주석 24)')                # 화면 왼쪽: 공시 그대로의 손익계산서
        self.assertEqual(r['unit'], '백만원')


    def test_accountant_splits_hold_line_and_record_is_reused(self):
        """회계사가 보류 줄(외환차익)을 감사조서 비율 85:15로 나눠 저장 → 3개년 표가 다시 맞고, 다음 변환은 그 기록을 바로 쓴다."""
        from app import review
        def no_autorag(*a, **k):
            raise RuntimeError('시험에서는 AutoRAG를 끈다')
        with mock.patch.object(qwen, 'ready', return_value=True), mock.patch('app.seats.chat_json', fake_chat), \
                mock.patch.object(corpus, 'refresh', return_value=(False, '시험')), mock.patch.object(retrieve, 'autorag', no_autorag), \
                tempfile.TemporaryDirectory() as tmp, mock.patch.object(convert, 'RESULTS', Path(tmp)), \
                mock.patch.object(review, 'path', lambda c: Path(tmp) / f'판단기록_{c}.md'):
            r = convert.convert('누리온로보틱스', 2025, 'CFS')
            fx = next(l for l in r['lines'] if l['name'] == '외환차익')
            with self.assertRaises(ValueError):
                convert.accept('누리온로보틱스', 2025, 'CFS', r['mode'], fx['order'], [{'category': '영업', 'share': 0.5}])
            r2 = convert.accept('누리온로보틱스', 2025, 'CFS', r['mode'], fx['order'],
                                [{'category': '영업', 'share': 0.85}, {'category': '재무', 'share': 0.15}], '감사조서 원천 분석')
            again = convert.convert('누리온로보틱스', 2025, 'CFS')
        self.assertTrue(r2['statement']['ok'], r2['statement']['checks'])
        d = next(l for l in r2['lines'] if l['name'] == '외환차익')['decision']
        self.assertEqual((d['status'], d['category'], d['ai']['status']), ('회계사 확정', '영업', '보류'))
        parts = [row for row in r2['statement']['rows'] if row.get('name', '').startswith('외환차익 —')]
        self.assertEqual([p['name'] for p in parts], ['외환차익 — 영업분 85%', '외환차익 — 재무분 15%'])
        self.assertEqual([sum(v) for v in zip(*[p['value'] for p in parts])], fx['value'])      # 조각 합 = 원래 금액(반올림 차이 없음)
        self.assertNotIn('외환차익', [x['name'] for x in r2['lines'] if x['decision']['status'] == '보류'])
        d2 = next(l for l in again['lines'] if l['name'] == '외환차익')
        self.assertEqual((d2['decision']['status'], d2['retrieval'].split(' ')[0]), ('회계사 확정', 'record'))
        self.assertTrue(again['statement']['ok'])
        self.assertEqual(again['usage']['qwen']['fake-qwen']['calls'], 1 + 15 * 3)                   # 기록된 줄은 좌석을 부르지 않음


if __name__ == '__main__':
    unittest.main()
