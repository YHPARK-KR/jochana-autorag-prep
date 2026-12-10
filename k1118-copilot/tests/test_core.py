"""오프라인 자가 검사(키·네트워크 불필요): python -m unittest discover tests"""
import json
import unittest
from pathlib import Path
from unittest import mock

from app import corpus, dart, judge, statement

ROOT = Path(__file__).resolve().parent.parent


def L(name, a, b=None, c=None, part='PL', aid=''):
    return {'name': name, 'account_id': aid, 'part': part, 'amounts': [a, b, c]}


def lines(*rows):
    out = [dict(r, order=i) for i, r in enumerate(rows)]
    return out


SAMPLE = lines(
    L('수익(매출액)', 1000, 900, 800), L('매출원가', 600, 550, 500), L('매출총이익', 400, 350, 300),
    L('판매비와관리비', 150, 140, 130), L('영업이익', 250, 210, 170), L('기타수익', 30, 20, 10), L('기타비용', 10, 5, 5),
    L('금융수익', 40, 30, 20), L('금융비용', 60, 50, 40), L('지분법이익', 5, 0, 5),
    L('법인세비용차감전순이익', 255, 205, 160), L('법인세비용', 55, 45, 30), L('당기순이익', 200, 160, 130),
    L('지배기업 소유주지분', 190, 150, 120), L('기본주당이익', 100, 80, 60),
    L('당기순이익', 200, 160, 130, part='OCI'), L('해외사업환산손익', 7, -3, 2, part='OCI'), L('총포괄이익', 207, 157, 132, part='OCI'))


class Shape(unittest.TestCase):
    def test_kinds_and_check(self):
        s = statement.shape(SAMPLE)
        kinds = {l['name']: l['kind'] for l in s['pl']}
        self.assertEqual(kinds['매출총이익'], 'subtotal')
        self.assertEqual(kinds['영업이익'], 'subtotal')
        self.assertEqual(kinds['법인세비용'], 'tax')
        self.assertEqual(kinds['기본주당이익'], 'after')
        self.assertEqual(sum(k == 'item' for k in kinds.values()), 8)
        self.assertTrue(s['ok'], s['check'])
        self.assertEqual(s['op']['name'], '영업이익')

    def test_sign_fixed_by_check(self):
        rows = [dict(r) for r in SAMPLE]
        rows[6] = dict(rows[6], amounts=[-10, -5, -5])                    # 비용 줄에 부호를 이미 붙여 공시한 서식
        s = statement.shape(rows)
        self.assertTrue(s['ok'], s['check'])
        self.assertTrue(any('기타비용' in n for n in s['notes']))

    def test_parent_rows_rolled_up(self):
        # LG 별도 2025 모양: 영업수익·영업비용·영업외손익이 아래 줄들의 합계, 「기타」는 부모(비용) 방향을 따른다
        s = statement.shape(lines(
            L('영업수익', 100, 90, 80), L('배당금수익', 60, 50, 40), L('임대수익', 40, 40, 40),
            L('영업비용', 30, 30, 30), L('인건비', 20, 20, 20), L('기타', 10, 10, 10), L('영업이익', 70, 60, 50),
            L('영업외손익', 5, -2, 3), L('금융수익', 8, 1, 4), L('금융비용', 3, 3, 1),
            L('법인세비용차감전순이익(주36)', 75, 58, 53), L('법인세비용', 15, 10, 10), L('당기순이익 (주36)', 60, 48, 43)))
        self.assertTrue(s['ok'], s['check'])
        kinds = {l['name']: l['kind'] for l in s['pl']}
        self.assertEqual([n for n, k in kinds.items() if k == 'item'], ['배당금수익', '임대수익', '인건비', '기타', '금융수익', '금융비용'])

    def test_signed_table(self):
        # NAVER 2025 모양: 비용이 이미 음수로 적힌 표
        s = statement.shape(lines(
            L('영업수익', 100, 90, 80), L('영업비용', -70, -60, -50), L('영업이익', 30, 30, 30), L('금융비용', -5, -4, -3),
            L('법인세비용차감전순이익', 25, 26, 27), L('법인세비용', -5, -6, -7), L('당기순이익', 20, 20, 20)))
        self.assertTrue(s['ok'], s['check'])
        self.assertEqual(next(l for l in s['pl'] if l['kind'] == 'tax')['value'], [-5, -6, -7])

    def test_check_fails_loudly(self):
        rows = [dict(r) for r in SAMPLE]
        rows[10] = dict(rows[10], amounts=[999, 205, 160])
        self.assertFalse(statement.shape(rows)['ok'])

    def test_statement_three_years_and_bridge(self):
        s = statement.shape(SAMPLE)
        o = {l['name']: l['order'] for l in s['pl']}
        cats = {o['수익(매출액)']: '영업', o['매출원가']: '영업', o['판매비와관리비']: '영업', o['기타수익']: '영업', o['기타비용']: '영업',
                o['금융수익']: '투자', o['금융비용']: '재무', o['지분법이익']: '투자'}
        st = statement.statement(s, cats)
        self.assertTrue(st['ok'], st['checks'])
        self.assertEqual(st['op'], [270, 225, 175])                       # 250+30−10, 210+20−5, 170+10−5
        self.assertEqual(len(st['checks']), 6)                             # 3개년 × (세전이익, 당기순이익)
        self.assertTrue(any(r['type'] == 'oci' and r['name'] == '해외사업환산손익' for r in st['rows']))
        b = statement.bridge(s, cats, st['op'])
        self.assertTrue(b['ok'])
        self.assertEqual({m['name'] for m in b['moves']}, {'기타수익', '기타비용'})

    def test_hold_bucket_keeps_totals(self):
        s = statement.shape(SAMPLE)
        cats = {l['order']: '보류' for l in s['pl'] if l['kind'] == 'item'}
        self.assertTrue(statement.statement(s, cats)['ok'])


EV = [{'n': 1, 'kind': '기준서', 'ref': '문단 53', 'text': '다음 자산에서 생기는 수익·비용은 투자 범주에 분류한다: (b) 현금및현금성자산'},
      {'n': 2, 'kind': '공시', 'ref': '주석 25', 'text': '금융수익은 예금이자수익 1,200백만원으로 구성됩니다.'}]
KNOWN = {'53', 'B48', '56'}


class Judge(unittest.TestCase):
    def cls(self, **kw):
        return dict({'category': '투자', 'paragraphs': ['53(b)'], 'reason': '',
                     'quotes': [{'n': 1, 'text': '투자 범주에 분류한다'}, {'n': 2, 'text': '예금이자수익 1,200백만원'}]}, **kw)

    def test_confirmed(self):
        d = judge.decide(self.cls(), {'ok': True}, {'objection': 'none'}, EV, KNOWN)
        self.assertEqual((d['status'], d['category']), ('확정', '투자'))

    def test_fake_quote_is_ungrounded(self):
        d = judge.decide(self.cls(quotes=[{'n': 2, 'text': '이자수익은 영업 범주에 분류한다'}]), {'ok': True}, {}, EV, KNOWN)
        self.assertEqual((d['status'], d['category']), ('근거 없음', '보류'))

    def test_wrong_number_real_quote_is_fixed(self):
        q = [{'n': 2, 'text': '투자 범주에 분류한다'}, {'n': 1, 'text': '예금이자수익 1,200백만원'}]
        d = judge.decide(self.cls(quotes=q), {'ok': True}, {'objection': 'none'}, EV, KNOWN)
        self.assertEqual((d['status'], [x['n'] for x in q]), ('확정', [1, 2]))

    def test_unknown_paragraph_is_ungrounded(self):
        d = judge.decide(self.cls(paragraphs=['53', 'B999']), {'ok': True}, {}, EV, KNOWN)
        self.assertEqual(d['status'], '근거 없음')

    def test_mixed_source_goes_to_hold(self):
        ref = {'objection': 'mixed_source', 'alt_category': '재무', 'quotes': [{'n': 2, 'text': '예금이자수익 1,200백만원'}], 'reason': '원천이 섞임'}
        d = judge.decide(self.cls(), {'ok': True}, ref, EV, KNOWN)
        self.assertEqual((d['status'], d['category'], d['proposed']), ('보류', '보류', '투자'))

    def test_mixed_source_without_other_category_is_review(self):
        ref = {'objection': 'mixed_source', 'alt_category': '투자', 'quotes': [{'n': 2, 'text': '예금이자수익 1,200백만원'}], 'reason': '원천이 섞임'}
        d = judge.decide(self.cls(), {'ok': True}, ref, EV, KNOWN)
        self.assertEqual((d['status'], d['category']), ('검토 필요', '투자'))

    def test_mixed_source_quoting_only_standard_is_review(self):
        ref = {'objection': 'mixed_source', 'alt_category': '재무', 'quotes': [{'n': 1, 'text': '투자 범주에 분류한다'}], 'reason': '그럴 수 있음'}
        d = judge.decide(self.cls(), {'ok': True}, ref, EV, KNOWN)
        self.assertEqual(d['status'], '검토 필요')

    def test_mixed_source_quoting_only_generic_firm_rule_is_review(self):
        ev = EV + [{'n': 3, 'kind': '내부자료', 'ref': '방법론', 'client': False, 'text': '한 줄에 원천이 섞여 있으면 보류로 둔다'}]
        ref = {'objection': 'mixed_source', 'alt_category': '재무', 'quotes': [{'n': 3, 'text': '원천이 섞여 있으면 보류로 둔다'}], 'reason': ''}
        self.assertEqual(judge.decide(self.cls(), {'ok': True}, ref, ev, KNOWN)['status'], '검토 필요')
        ev[2]['client'] = True                                   # 이 회사 조서면 사실로 본다
        self.assertEqual(judge.decide(self.cls(), {'ok': True}, ref, ev, KNOWN)['status'], '보류')
        self.assertEqual(judge.decide(self.cls(), {'ok': True}, ref, ev, KNOWN, '외환차익')['status'], '검토 필요')   # 이 계정 이름이 없는 회사 사실

    def test_audit_problem_as_string(self):
        d = judge.decide(self.cls(), {'ok': False, 'problems': '인용이 잘림'}, {'objection': 'none'}, EV, KNOWN)
        self.assertEqual(d['reasons'], ['감사석: 인용이 잘림'])

    def test_other_client_firm_doc(self):
        from app import retrieve
        self.assertTrue(retrieve.other_client('# 계정 매핑표 — 누리온로보틱스(가상) 2025', '현대자동차'))
        self.assertFalse(retrieve.other_client('# 계정 매핑표 — 누리온로보틱스(가상) 2025', '누리온로보틱스'))
        self.assertFalse(retrieve.other_client('# 기술검토 메모 — 외환차이의 범주', '현대자동차'))

    def test_objection_without_real_quote_is_ignored(self):
        ref = {'objection': 'other_category', 'alt_category': '영업', 'quotes': [{'n': 1, 'text': '영업 범주에 분류한다'}]}
        self.assertEqual(judge.decide(self.cls(), {'ok': True}, ref, EV, KNOWN)['status'], '확정')

    def test_valid_objection_needs_review(self):
        ref = {'objection': 'other_category', 'alt_category': '영업', 'quotes': [{'n': 2, 'text': '예금이자수익 1,200백만원'}], 'reason': ''}
        d = judge.decide(self.cls(), {'ok': True}, ref, EV, KNOWN)
        self.assertEqual((d['status'], d['alt']), ('검토 필요', '영업'))

    def test_main_business_mode(self):
        self.assertEqual(judge.decide_mode({'mode': 'finance', 'quotes': [{'n': 2, 'text': '예금이자수익'}]}, EV)['mode'], 'finance')
        self.assertEqual(judge.decide_mode({'mode': 'finance', 'quotes': [{'n': 2, 'text': '대출이 주된 사업이다'}]}, EV)['mode'], 'none')


class Data(unittest.TestCase):
    def test_amount(self):
        self.assertEqual([dart.amount(x) for x in ('1,234', '(1,234)', '-1234', '△5', '', '-', '12.6')], [1234, -1234, -1234, -5, None, None, 13])

    def test_standard_corpus(self):
        std = corpus.standard()
        self.assertIn('53', std)
        self.assertIn('B75', std)
        self.assertEqual(len(std), 22 + 47)                               # 47~68, B30~B76

    def test_opendart_split(self):
        rows = [{'sj_div': 'IS', 'account_nm': '매출액', 'thstrm_amount': '100', 'frmtrm_amount': '90', 'bfefrmtrm_amount': ''},
                {'sj_div': 'IS', 'account_nm': '당기순이익', 'thstrm_amount': '10', 'frmtrm_amount': '9', 'bfefrmtrm_amount': '8'},
                {'sj_div': 'CIS', 'account_nm': '당기순이익', 'thstrm_amount': '10', 'frmtrm_amount': '9', 'bfefrmtrm_amount': '8'},
                {'sj_div': 'CIS', 'account_nm': '해외사업환산손익', 'thstrm_amount': '-3', 'frmtrm_amount': '2', 'bfefrmtrm_amount': '1'}]
        out = dart.split_statement(rows)
        self.assertEqual([(l['part'], l['name']) for l in out], [('PL', '매출액'), ('PL', '당기순이익'), ('OCI', '해외사업환산손익')])
        self.assertEqual(out[0]['amounts'], [100, 90, None])

    def test_web_table(self):
        page = ('<table><tr><th>과목</th><th>주석</th><th>제 3 기</th><th>제 2 기</th><th>제 1 기</th></tr>'
                '<tr><td>매출액 (주석 5)</td><td>1,000</td><td>900</td><td>800</td></tr>'
                '<tr><td>매출원가</td><td>(600)</td><td>(550)</td><td>-</td></tr></table>')
        out = dart.table_lines(page)
        self.assertEqual([(l['name'], l['amounts']) for l in out], [('매출액', [1000, 900, 800]), ('매출원가', [-600, -550, None])])

    def test_snapshots_shape(self):
        """저장해 둔 실제 공시(있으면)마다 3개년 원자료 검산이 통과해야 한다."""
        for p in (ROOT / 'data' / 'snapshots').glob('*.json'):
            with self.subTest(p.name):
                s = statement.shape(json.loads(p.read_text(encoding='utf-8'))['lines'])
                self.assertTrue(s['ok'], s['check'])


class Retrieval(unittest.TestCase):
    def test_bundle_falls_back_and_keeps_required(self):
        from app import retrieve
        corpus.write_standard()
        with mock.patch.object(retrieve, 'autorag', side_effect=RuntimeError('no autorag')):
            ev, method = retrieve.bundle('파생상품 위험회피 손익', must=('49',))
        self.assertTrue(method.startswith('keyword'))
        refs = [e['ref'] for e in ev]
        self.assertIn('문단 49', refs)
        self.assertEqual([e['n'] for e in ev], list(range(1, len(ev) + 1)))


if __name__ == '__main__':
    unittest.main()


class Server(unittest.TestCase):
    def test_old_result_gets_original_from_snapshot(self):
        import tempfile
        from app import convert, server
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(convert, 'RESULTS', Path(tmp)):
            (Path(tmp) / 'old.json').write_text(json.dumps({'company': '누리온로보틱스', 'year': 2025, 'fs': 'CFS'}), encoding='utf-8')
            r = server.result('old.json')
        self.assertEqual((r['original'][0]['name'], r['unit']), ('매출액 (주석 24)', '백만원'))


class Hyundai(unittest.TestCase):
    def test_disc_loss_already_negative(self):
        p = Path(__file__).resolve().parent.parent / 'data' / 'snapshots' / '현대자동차_2025_CFS.json'
        if not p.exists():
            self.skipTest('저장본 없음')
        s = statement.shape(json.loads(p.read_text(encoding='utf-8'))['lines'])
        st = statement.statement(s, {l['order']: '영업' for l in s['pl'] if l['kind'] == 'item'})
        self.assertTrue(st['ok'], [c for c in st['checks'] if not c['ok']])
