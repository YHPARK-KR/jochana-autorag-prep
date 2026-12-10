"""변환 한 번: 수집 → 코퍼스·색인 → 주요 영업활동 → 계정별 검색·좌석·판정 → 3개년 손익계산서·검산 → results/에 저장."""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import corpus, dart, judge, qwen, retrieve, review, seats, statement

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
    if isinstance(aud.get('problems'), str):                # 지적을 문자열 하나로 주는 답(실제 Qwen): 화면이 목록으로 읽는다
        aud['problems'] = [aud['problems']]
    dec = judge.decide(cls, aud, ref, ev, known, statement.bare(line['name']))
    return {'order': line['order'], 'name': line['name'], 'account_id': line.get('account_id'), 'value': line['value'],
            'above_op': line['above_op'], 'evidence': ev, 'retrieval': method, 'classify': cls, 'audit': aud, 'refute': ref,
            'decision': dec, 'models': {'분류석': m1, '감사석': m2, '반증석': m3}}


def accountant(parts, note, year_rec, year, ai=None):
    """회계사 판단 → 판정. 같은 회계연도 판단이면 확정, 이전 연도 판단을 가져온 것이면 비율 재확인이 필요해 검토."""
    major = max(parts, key=lambda p: p['share'])['category']
    same = year_rec == year
    d = {'category': major, 'status': '회계사 확정' if same else '검토 필요', 'grounded': True,
         'reasons': [f"회계사 판단{'' if same else f'({year_rec} 기록, 올해 비율 재확인)'}: {review.describe(parts)}" + (f' — {note}' if note else '')]}
    if len(parts) > 1:
        d['split'] = parts
    if ai:
        d['ai'] = {'category': ai.get('category'), 'status': ai.get('status')}
    return d


def from_record(line, rec, year, company):
    """판단 기록이 있는 계정: 좌석을 부르지 않고 그 판단을 쓴다(근거는 기록 줄)."""
    ev = [{'n': 1, 'kind': '내부자료', 'client': True, 'ref': f'회계사 판단 기록 — {company}', 'text': rec['row'],
           'source': review.path(company).name, 'method': 'record'}]
    return {'order': line['order'], 'name': line['name'], 'account_id': line.get('account_id'), 'value': line['value'],
            'above_op': line['above_op'], 'evidence': ev, 'retrieval': 'record (회계사 판단 기록)',
            'classify': {'category': max(rec['parts'], key=lambda p: p['share'])['category'], 'quotes': [], 'reason': '회계사 판단 기록'},
            'audit': {}, 'refute': {}, 'decision': accountant(rec['parts'], rec['note'], rec['year'], year),
            'models': {k: {'model': '회계사 판단 기록', 'tries': []} for k in ('분류석', '감사석', '반증석')}}


def finish(shaped, lines):
    """판정 → (원천별로 나눈 줄 반영) 3개년 손익계산서·차이표."""
    cats = {r['order']: r['decision']['category'] for r in lines}
    splits = {r['order']: r['decision']['split'] for r in lines if r['decision'].get('split')}
    sp, cats = statement.apply_splits(shaped, cats, splits)
    st = statement.statement(sp, cats)
    return st, statement.bridge(sp, cats, st['op'])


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


def result_path(company, year, fs, mode):
    return RESULTS / f'{corpus.safe(company)}_{year}_{fs}_{mode}.json'


def accept(company, year, fs, mode, order, parts, note=''):
    """회계사가 화면에서 한 계정을 확정(한 범주 100% 또는 원천별 비율). 판단 기록을 남기고 3개년 손익계산서를 다시 계산해 저장한다."""
    parts = review.check_parts(parts)
    if fs not in ('CFS', 'OFS') or mode not in judge.MODES:
        raise ValueError('재무제표 구분이나 모드 값이 올바르지 않습니다.')
    p = result_path(company, year, fs, mode)
    if p.parent != RESULTS or dart.snap_path(company, year, fs).parent != dart.SNAP:     # 경로 밖 파일을 열지 않는다
        raise ValueError('회사명이 올바르지 않습니다.')
    if not p.exists():
        raise FileNotFoundError(p.name)
    r = json.loads(p.read_text(encoding='utf-8'))
    line = next((l for l in r['lines'] if l['order'] == order), None)
    if line is None:
        raise ValueError(f'{order}번 줄이 결과에 없습니다.')
    snap = dart.snap_path(company, year, fs)
    if not snap.exists():
        raise FileNotFoundError(snap.name)
    review.save(company, fs, year, line['name'], parts, note)
    line['decision'] = accountant(parts, note, year, year, ai=line['decision'].get('ai') or line['decision'])
    shaped = statement.shape(json.loads(snap.read_text(encoding='utf-8'))['lines'])
    r['statement'], r['bridge'] = finish(shaped, r['lines'])
    r.setdefault('original', original_of(shaped))
    p.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
    return r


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

    records = review.load(f['corp_name'], fs)
    lines = [from_record(l, records[statement.bare(l['name'])], year, f['corp_name']) for l in items if statement.bare(l['name']) in records]
    if lines:
        progress('stage', f'회계사 판단 기록 {len(lines)}줄을 그대로 씀(좌석 호출 없음)')
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = [ex.submit(run_line, l, f['periods'], used, cdir, known) for l in items if statement.bare(l['name']) not in records]
        for fu in futs:
            r = fu.result()
            lines.append(r)
            progress('line', {'name': r['name'], 'category': r['decision']['category'], 'status': r['decision']['status'],
                              'done': len(lines), 'total': len(items), 'retrieval': r['retrieval'].split(' ')[0],
                              'models': [m['model'] for m in r['models'].values()]})
    lines.sort(key=lambda r: r['order'])
    st, br = finish(shaped, lines)
    original = original_of(shaped)
    result = {'usage': usage(main, lines), 'original': original, 'company': f['corp_name'], 'year': year, 'fs': fs, 'periods': f['periods'], 'source': f.get('source_note') or f['source'],
              'rcept_no': f.get('rcept_no'), 'unit': f.get('unit'), 'mode': used, 'main': main, 'shape_ok': shaped['ok'], 'shape_check': shaped['check'],
              'shape_notes': shaped['notes'], 'statement': st, 'bridge': br, 'lines': lines,
              'seconds': round(time.time() - t0, 1), 'created': time.strftime('%Y-%m-%d %H:%M')}
    RESULTS.mkdir(exist_ok=True)
    out = result_path(f['corp_name'], year, fs, used)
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
