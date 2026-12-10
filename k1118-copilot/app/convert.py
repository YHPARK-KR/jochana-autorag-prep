"""변환 한 번: 수집 → 코퍼스·색인 → 주요 영업활동 → 계정별 검색·좌석·판정 → 3개년 손익계산서·검산 → results/에 저장."""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import corpus, dart, judge, qwen, retrieve, seats, statement

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / 'results'
MAIN_PARAS = ('49', 'B30', 'B31', 'B32', 'B33', 'B34', 'B36')
WORKERS = 4


def line_query(line, mode):
    hint = {'invest': ' 자산 투자 주요 영업활동', 'finance': ' 고객 금융 제공 주요 영업활동', 'both': ' 주요 영업활동 투자 금융'}.get(mode, '')
    acct = re.sub(r'^(ifrs-full|dart)_', '', line.get('account_id') or '')
    return f"{line['name']} {acct} 범주 분류 수익 비용 원천{hint}".strip()


def run_line(line, periods, mode, cdir, known):
    ev, method = retrieve.bundle(line_query(line, mode), cdir)
    cls, m1 = seats.classify(line, periods, mode, ev)
    with ThreadPoolExecutor(2) as ex:                       # 감사석·반증석은 동시에, 서로의 답은 모른다
        fa = ex.submit(seats.audit, line, cls, ev)
        fr = ex.submit(seats.refute, line, periods, mode, ev)
        (aud, m2), (ref, m3) = fa.result(), fr.result()
    dec = judge.decide(cls, aud, ref, ev, known, statement.bare(line['name']))
    return {'order': line['order'], 'name': line['name'], 'account_id': line.get('account_id'), 'value': line['value'],
            'above_op': line['above_op'], 'evidence': ev, 'retrieval': method, 'classify': cls, 'audit': aud, 'refute': ref,
            'decision': dec, 'models': {'분류석': m1, '감사석': m2, '반증석': m3}}


def usage(main, lines):
    """AutoRAG·Qwen을 실제로 몇 번 썼는지: 화면 맨 위와 결과 JSON에 남긴다."""
    retr, calls = {}, {}
    for method in [main['retrieval']] + [l['retrieval'] for l in lines]:
        k = method.split(' ')[0]
        retr[k] = retr.get(k, 0) + 1
    for meta in [main['model']] + [m for l in lines for m in l['models'].values()]:
        for t in meta.get('tries', []):
            c = calls.setdefault(t['model'], {'calls': 0, 'ok': 0, 'tokens': 0})
            c['calls'] += 1
            c['ok'] += bool(t.get('ok'))
            c['tokens'] += t.get('tokens') or 0
    return {'retrieval': retr, 'qwen': calls}


def original_of(shaped):
    """화면 왼쪽 「전환 전」 표: 공시된 손익계산서 줄 그대로."""
    return [{'order': l['order'], 'name': l['name'], 'kind': l['kind'], 'amounts': l['amounts']} for l in shaped['pl'] + shaped['oci']]


def convert(company, year, fs='CFS', mode=None, refresh=False, progress=lambda kind, data: None):
    if not qwen.ready():
        raise RuntimeError('QWEN_API_KEY가 없습니다. .env를 확인하세요.')
    t0 = time.time()
    progress('stage', f'공시 받는 중 ({"OpenDART" if dart.key() else "DART 홈페이지"}, 저장본이 있으면 저장본)')
    f = dart.fetch(company, year, fs, refresh=refresh)
    shaped = statement.shape(f['lines'])
    items = [l for l in shaped['pl'] if l['kind'] == 'item']
    progress('stage', f'{f["corp_name"]} {year} {"연결" if fs == "CFS" else "별도"}: 손익 줄 {len(shaped["pl"])}개 중 분류 대상 {len(items)}개, '
                      f'원자료 검산 {"통과" if shaped["ok"] else "실패"}')
    n = corpus.write_company(f)
    progress('stage', f'AutoRAG 색인 갱신 (공시 칸 {n}개 + 기준서 + 내부자료)')
    ok, msg = corpus.refresh()
    progress('stage', 'AutoRAG 색인 완료' if ok else f'AutoRAG 색인 실패 → 키워드 검색으로 대체: {msg[-200:]}')
    cdir = corpus.company_dir(f)
    known = set(corpus.standard())

    ev, method = retrieve.bundle('주요 사업 매출 구성 영업부문 이자수익 투자수익 금융 제공 고객 대출 보험 투자부동산', cdir,
                                 k_std=3, k_doc=6, must=MAIN_PARAS)
    ans, meta = seats.main_business(f['corp_name'], ev)
    main = dict(judge.decide_mode(ans, ev), answer=ans, evidence=ev, model=meta, retrieval=method)
    used = mode or main['mode']
    progress('main', {'suggested': main['mode'], 'used': used, 'status': main['status'], 'reasons': main['reasons']})

    lines = []
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = [ex.submit(run_line, l, f['periods'], used, cdir, known) for l in items]
        for fu in futs:
            r = fu.result()
            lines.append(r)
            progress('line', {'name': r['name'], 'category': r['decision']['category'], 'status': r['decision']['status'],
                              'done': len(lines), 'total': len(items), 'retrieval': r['retrieval'].split(' ')[0],
                              'models': [m['model'] for m in r['models'].values()]})
    lines.sort(key=lambda r: r['order'])
    cats = {r['order']: r['decision']['category'] for r in lines}
    st = statement.statement(shaped, cats)
    br = statement.bridge(shaped, cats, st['op'])
    original = original_of(shaped)
    result = {'usage': usage(main, lines), 'original': original, 'company': f['corp_name'], 'year': year, 'fs': fs, 'periods': f['periods'], 'source': f.get('source_note') or f['source'],
              'rcept_no': f.get('rcept_no'), 'unit': f.get('unit'), 'mode': used, 'main': main, 'shape_ok': shaped['ok'], 'shape_check': shaped['check'],
              'shape_notes': shaped['notes'], 'statement': st, 'bridge': br, 'lines': lines,
              'seconds': round(time.time() - t0, 1), 'created': time.strftime('%Y-%m-%d %H:%M')}
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f'{corpus.safe(f["corp_name"])}_{year}_{fs}_{used}.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    result['file'] = out.name
    progress('done', out.name)
    return result


def main(argv=None):
    import argparse
    from .env import load
    load()
    a = argparse.ArgumentParser(description='K-IFRS 1118호 3개년 손익계산서 초안')
    a.add_argument('company')
    a.add_argument('year', type=int)
    a.add_argument('--separate', action='store_true', help='별도재무제표(기본: 연결)')
    a.add_argument('--mode', choices=judge.MODES, help='주요 영업활동 전제(없으면 모델 제안값)')
    a.add_argument('--refresh', action='store_true', help='저장본을 무시하고 다시 받기')
    a.add_argument('--fetch-only', action='store_true', help='공시만 받아 data/snapshots/에 저장(Qwen 불필요)')
    x = a.parse_args(argv)
    fs = 'OFS' if x.separate else 'CFS'
    if x.fetch_only:
        f = dart.fetch(x.company, x.year, fs, refresh=x.refresh)
        s = statement.shape(f['lines'])
        print(f['corp_name'], f['source'], '손익 줄', len(s['pl']), '분류 대상', sum(l['kind'] == 'item' for l in s['pl']),
              '검산', '통과' if s['ok'] else '실패', s['check'], *s['notes'], sep='\n')
        return
    r = convert(x.company, x.year, fs, x.mode, x.refresh, progress=lambda k, d: print(f'[{k}]', d))
    print('결과:', r['file'], '검산', '통과' if r['statement']['ok'] else '실패')


if __name__ == '__main__':
    main()
