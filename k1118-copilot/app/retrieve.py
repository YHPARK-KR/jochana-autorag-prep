"""근거 검색. 기본은 AutoRAG(`autorag lite retrieve --json`), AutoRAG가 없거나 실패하면 같은 코퍼스 파일을 글자 2-gram으로 찾는다.
결과는 번호 매긴 근거 묶음: [{n, kind(기준서·공시·내부자료), ref, text, source, method}]"""
import json
import re
from pathlib import Path

from . import corpus

KINDS = {'standard': '기준서', 'company': '공시', 'firm': '내부자료'}


def kind_of(path):
    parts = Path(path.replace('\\', '/')).parts
    for k in KINDS:
        if k in parts:
            return k
    return None


def clean(content):
    lines = content.splitlines()
    if lines and lines[0].startswith('files/'):        # AutoRAG가 붙이는 가상 경로 줄
        lines = lines[1:]
    return '\n'.join(lines).strip()


def ref_of(kind, text, path):
    first = text.splitlines()[0].lstrip('# ').strip() if text else Path(path).stem
    m = re.search(r'문단 (B?\d+)', first) if kind == 'standard' else None
    return f'문단 {m.group(1)}' if m else first[:80]


def autorag(query, k):
    ok, out = corpus.run('lite', 'retrieve', query, '--top-k', str(k), '--json', timeout=120)
    if not ok:
        raise RuntimeError(out[-300:])
    data = json.loads(out[out.index('{'):])
    if not data.get('ok', True):
        raise RuntimeError(str(data.get('diagnostics'))[:300])
    return [{'source': r['source'], 'text': clean(r.get('content', '')), 'method': 'autorag'} for r in data.get('results', [])]


def grams(s):
    s = re.sub(r'\s', '', s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def keyword(query, k, scope=None):
    """shortcut: 글자 2-gram 겹침 점수. AutoRAG가 없을 때만 쓰는 대체 경로다."""
    q = grams(query)
    hits = []
    for f in corpus.CORPUS.rglob('*.md'):
        if scope and kind_of(str(f)) not in scope:
            continue
        t = f.read_text(encoding='utf-8', errors='replace')
        score = len(q & grams(t)) / (len(q) or 1)
        hits.append((score, str(f), t))
    hits.sort(key=lambda h: -h[0])
    return [{'source': s, 'text': t.strip(), 'method': 'keyword'} for _, s, t in hits[:k]]


def bundle(query, company_dir=None, k_std=5, k_doc=5, k_firm=3, must=()):
    """기준서·이 회사 공시·내부자료를 따로 정해진 수만큼 모아 번호를 매긴다. must: 꼭 넣을 기준서 문단 번호."""
    try:
        raw, method = autorag(query, 30), 'autorag'
    except Exception as e:                                       # AutoRAG가 없거나 색인 전: 대체 경로
        raw, method = keyword(query, 30), f'keyword ({str(e)[:80]})'
    want = {'standard': k_std, 'company': k_doc, 'firm': k_firm}
    got = {k: [] for k in want}
    for r in raw:
        kd = kind_of(r['source'])
        if kd == 'company' and company_dir and Path(company_dir).name not in r['source'].replace('\\', '/'):
            continue                                             # 다른 회사 공시는 뺀다
        if kd in got and len(got[kd]) < want[kd]:
            got[kd].append(r)
    if company_dir and len(got['company']) < k_doc:              # 이 회사 공시가 모자라면 그 폴더만 다시 찾는다
        seen = {r['source'] for r in got['company']}
        for r in keyword(query, 40, scope={'company'}):
            if Path(company_dir).name in r['source'].replace('\\', '/') and r['source'] not in seen and len(got['company']) < k_doc:
                got['company'].append(r)
    std = corpus.standard()
    have = {ref_of('standard', r['text'], r['source']) for r in got['standard']}
    for p in must:
        if f'문단 {p}' not in have and p in std:
            got['standard'].append({'source': f'corpus/standard/para_{p}.md', 'method': 'required',
                                    'text': f'# IFRS 18 문단 {p} (K-IFRS 1118호 {p}문단)\n\n{std[p]}'})
    out = []
    for kd in ('standard', 'company', 'firm'):
        for r in got[kd]:
            out.append({'n': len(out) + 1, 'kind': KINDS[kd], 'ref': ref_of(kd, r['text'], r['source']),
                        'text': r['text'][:1500], 'source': Path(r['source']).name, 'method': r['method']})
    return out, method
