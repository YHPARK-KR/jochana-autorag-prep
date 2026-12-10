"""공시 수집. OpenDART 인증키가 있으면 OpenDART, 없으면 DART 홈페이지에서 받는다.
결과는 Filing(dict) 하나: 손익 줄(3개년 금액) + 검색용 공시 칸 텍스트. data/snapshots/ 에 저장해 두면 네트워크 없이 다시 쓴다."""
import html
import io
import json
import os
import re
import time
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import requests

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / 'data' / 'snapshots'
CACHE = ROOT / '.cache'
OD = 'https://opendart.fss.or.kr/api/'
WEB = 'https://dart.fss.or.kr'
# 검색에 쓸 공시 칸: 회사가 무엇으로 돈을 버는지(주된 사업활동)와 손익 계정의 원천을 말해 주는 곳
WANTED = re.compile(r'사업의 (개요|내용)|주요 제품|매출|경영진단|부문|주석')


class DartError(Exception):
    pass


class Polite(requests.Session):
    """요청 사이를 0.6초 이상 띄운다(DART 홈페이지는 1분 100회를 넘으면 IP를 막는다)."""
    gap = 0.6

    def request(self, *a, **kw):
        wait = getattr(self, '_last', 0) + self.gap - time.time()
        if wait > 0:
            time.sleep(wait)
        try:
            return super().request(*a, timeout=kw.pop('timeout', 60), **kw)
        finally:
            self._last = time.time()


S = Polite()
S.headers['User-Agent'] = 'Mozilla/5.0 k1118-copilot'


def key():
    return os.environ.get('OPENDART_API_KEY', '').strip()


def amount(s):
    """'1,234' '(1,234)' '-1234' '△1,234' → int, 빈칸·'-' → None"""
    s = (s or '').strip().replace(',', '').replace(' ', '')
    if s in ('', '-', '—'):
        return None
    neg = s.startswith(('(', '-', '△', '▲')) or s.endswith(')')
    s = s.strip('()-△▲')
    if not re.fullmatch(r'\d+(\.\d+)?', s):
        return None
    v = int(round(float(s)))
    return -v if neg else v


def text_of(markup):
    t = re.sub(r'<(br|/p|/tr|/td|/th|/title)[^>]*>', '\n', markup, flags=re.I)
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    lines = (' '.join(x.split()) for x in t.splitlines())
    return '\n'.join(x for x in lines if x)


# ---------------- OpenDART ----------------

def od(name, **params):
    r = S.get(OD + name, params={'crtfc_key': key(), **params})
    r.raise_for_status()
    if name.endswith('.json'):
        j = r.json()
        if j.get('status') not in ('000', None):
            raise DartError(f"OpenDART {name}: {j.get('status')} {j.get('message')}")
        return j
    return r.content


def od_corp(q):
    """회사명(공시 표기) 또는 종목코드 6자리 → (corp_code, corp_name). 회사 목록은 7일 보관."""
    f = CACHE / 'corpcode.json'
    if not f.exists() or time.time() - f.stat().st_mtime > 7 * 86400:
        z = zipfile.ZipFile(io.BytesIO(od('corpCode.xml')))
        root = ElementTree.fromstring(z.read(z.namelist()[0]))
        rows = [{k: (e.findtext(k) or '').strip() for k in ('corp_code', 'corp_name', 'stock_code')} for e in root]
        CACHE.mkdir(exist_ok=True)
        f.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
    rows = json.loads(f.read_text(encoding='utf-8'))
    q = q.strip()
    hit = [r for r in rows if q in (r['corp_name'], r['stock_code'])]
    hit.sort(key=lambda r: r['stock_code'] == '')          # 같은 이름이면 상장사 먼저
    if not hit:
        near = [r['corp_name'] for r in rows if q in r['corp_name']][:8]
        raise DartError(f'「{q}」를 찾지 못했습니다. 비슷한 이름: {", ".join(near) or "없음"}')
    return hit[0]['corp_code'], hit[0]['corp_name']


def od_report(corp_code, year):
    j = od('list.json', corp_code=corp_code, bgn_de=f'{year + 1}0101', end_de=f'{year + 1}1231',
           pblntf_detail_ty='A001', last_reprt_at='Y', page_count=100)
    for r in j.get('list', []):
        if f'({year}.12)' in r['report_nm']:
            return r['rcept_no']
    raise DartError(f'{year} 회계연도 사업보고서가 없습니다.')


def split_statement(rows):
    """fnlttSinglAcntAll 행 → 손익(PL) 줄과 기타포괄(OCI) 줄. IS가 있으면 IS가 손익, CIS의 당기순이익 아래가 기타포괄.
    포괄손익계산서 하나만 있으면 당기순이익 줄에서 자른다."""
    def lines(rs, part):
        return [{'name': r['account_nm'].strip(), 'account_id': r.get('account_id', ''), 'part': part, 'order': i,
                 'amounts': [amount(r.get(k)) for k in ('thstrm_amount', 'frmtrm_amount', 'bfefrmtrm_amount')]}
                for i, r in enumerate(rs)]
    rows = sorted(rows, key=lambda r: int(r.get('ord') or 0))
    is_ = [r for r in rows if r['sj_div'] == 'IS']
    cis = [r for r in rows if r['sj_div'] == 'CIS']
    ids = [r.get('account_id') for r in (is_ or cis)]          # 손익이 실린 표 하나 안에서만 순서를 본다
    if 'ifrs-full_ProfitLoss' in ids and 'ifrs-full_ProfitLossBeforeTax' in ids and \
            ids.index('ifrs-full_ProfitLoss') < ids.index('ifrs-full_ProfitLossBeforeTax'):
        raise DartError('OpenDART 표 순서가 뒤섞여 있습니다(예: 키움증권 2025).')   # fetch가 DART 홈페이지로 다시 받는다
    cut = next((i for i, r in enumerate(cis) if is_net_income(r['account_nm'], r.get('account_id', ''))), None)
    if is_:
        return lines(is_, 'PL') + (lines(cis[cut + 1:], 'OCI') if cut is not None else [])
    if cut is None:
        raise DartError('손익계산서에서 당기순이익 줄을 찾지 못했습니다.')
    return lines(cis[:cut + 1], 'PL') + lines(cis[cut + 1:], 'OCI')


def is_net_income(name, account_id=''):
    n = re.sub(r'\s', '', name)
    return account_id == 'ifrs-full_ProfitLoss' or bool(re.fullmatch(r'(연결)?당기순(이익|손실|손익)(\(손실\))?', n))


def xml_sections(doc):
    """사업보고서 본문 XML → [(제목, 텍스트)]. TITLE 태그 사이를 한 칸으로 본다."""
    marks = list(re.finditer(r'<TITLE[^>]*>(.*?)</TITLE>', doc, re.S))
    out = []
    for m, nxt in zip(marks, marks[1:] + [None]):
        title = ' '.join(text_of(m.group(1)).split())
        if WANTED.search(title):
            out.append({'title': title, 'text': text_of(doc[m.end():nxt.start() if nxt else len(doc)])})
    return out


def from_opendart(company, year, fs):
    corp_code, corp_name = od_corp(company)
    rows = od('fnlttSinglAcntAll.json', corp_code=corp_code, bsns_year=year, reprt_code='11011', fs_div=fs)['list']
    rcept = od_report(corp_code, year)
    z = zipfile.ZipFile(io.BytesIO(od('document.xml', rcept_no=rcept)))
    main = max(z.namelist(), key=lambda n: (n.startswith(rcept) and n.count('_') == 0, z.getinfo(n).file_size))
    doc = z.read(main).decode('utf-8', 'replace')
    return {'corp_name': corp_name, 'year': year, 'fs': fs, 'source': 'opendart', 'rcept_no': rcept, 'unit': '원',
            'periods': [str(year), str(year - 1), str(year - 2)], 'lines': split_statement(rows),
            'sections': xml_sections(doc)}


# ---------------- DART 홈페이지 (키 없음) ----------------

def web_report(company, year):
    r = S.post(WEB + '/dsab007/detailSearch.ax', headers={'Referer': WEB + '/dsab007/main.do', 'X-Requested-With': 'XMLHttpRequest'},
               data={'currentPage': 1, 'maxResults': 50, 'maxLinks': 10, 'sort': 'date', 'series': 'desc', 'option': 'corp',
                     'textCrpNm': company.strip(), 'startDate': f'{year + 1}0101', 'endDate': f'{year + 1}1231', 'publicType': 'A001'})
    r.encoding = 'utf-8'
    found = []                                       # 최신순. 맨 위가 첨부만 고친 정정신고일 수 있다(삼성화재해상보험 2025)
    for row in re.findall(r'<tr>(.*?)</tr>', r.text, re.S):
        who = re.search(r'title="(.*?) 기업개황', row)
        link = re.search(r'rcpNo=(\d{14})"[^>]*>(.*?)</a>', row, re.S)
        if who and link and who.group(1) == company.strip() and f'({year}.12)' in text_of(link.group(2)):
            found.append((link.group(1), who.group(1)))
    if found:
        return found
    raise DartError(f'DART에서 「{company}」의 {year} 회계연도 사업보고서를 찾지 못했습니다(공시 표기 그대로, 예: 현대자동차).')


def web_toc(rcp):
    page = S.get(WEB + '/dsaf001/main.do', params={'rcpNo': rcp}).text
    keys = ('text', 'rcpNo', 'dcmNo', 'eleId', 'offset', 'length', 'dtd')
    nodes = []
    for block in re.split(r'var node\d+ = \{\};', page)[1:]:
        got = {k: re.search(rf"\['{k}'\]\s*=\s*\"(.*?)\";", block) for k in keys}
        if all(got.values()):
            nodes.append({k: html.unescape(v.group(1)).strip() for k, v in got.items()})
    if not nodes:
        raise DartError(f'접수번호 {rcp}의 목차를 읽지 못했습니다.')
    return nodes


def web_section(node):
    r = S.get(WEB + '/report/viewer.do', params={k: node[k] for k in ('rcpNo', 'dcmNo', 'eleId', 'offset', 'length', 'dtd')})
    r.encoding = 'utf-8'
    return r.text


def table_lines(page):
    """손익계산서 화면 HTML → 줄 목록. 이름 칸 다음 숫자 칸 셋(당기·전기·전전기)을 읽는다.
    shortcut: 숫자 칸 위치를 '처음 나오는 숫자 칸 3개'로 본다. 주석 번호 칸·분기 누적 칸이 있는 서식이면 틀릴 수 있다 → 합계 검산이 잡는다."""
    out = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', page, re.S | re.I):
        cells = [text_of(c) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', tr, re.S | re.I)]
        if len(cells) < 2 or not cells[0] or amount(cells[0]) is not None:
            continue
        nums = [amount(c) for c in cells[1:] if amount(c) is not None or c.strip() in ('', '-')]
        if any(v is not None for v in nums):
            name = re.sub(r'\(주석\s*[\d,\s]+\)|\s+', ' ', cells[0]).strip()
            out.append({'name': name, 'account_id': '', 'amounts': (nums + [None] * 3)[:3]})
    return out


def from_web(company, year, fs):
    pre = '연결 ' if fs == 'CFS' else ''
    def find(*titles):
        for t in titles:
            for n in nodes:
                if re.sub(r'^[\dIVX]+[-.)\s]*\d*[.)]?\s*', '', n['text']).replace(' ', '') == t.replace(' ', ''):
                    return n
    for rcp, corp_name in web_report(company, year):
        nodes = web_toc(rcp)
        is_node = find(f'{pre}손익계산서')
        cis_node = find(f'{pre}포괄손익계산서')
        if is_node or cis_node:
            break
    else:
        raise DartError('목차에서 손익계산서를 찾지 못했습니다.')
    page = web_section(is_node or cis_node)
    pl = table_lines(page)
    unit = re.search(r'단위\s*[:：]\s*([^)\s]+)', text_of(page))
    cut = next((i for i, l in enumerate(pl) if is_net_income(l['name'])), None)
    oci = []
    if is_node and cis_node:
        c = table_lines(web_section(cis_node))
        k = next((i for i, l in enumerate(c) if is_net_income(l['name'])), None)
        oci = c[k + 1:] if k is not None else []
    elif cut is not None:
        pl, oci = pl[:cut + 1], pl[cut + 1:]
    lines = [dict(l, part='PL', order=i) for i, l in enumerate(pl)] + [dict(l, part='OCI', order=i) for i, l in enumerate(oci)]
    notes_kw = '연결재무제표 주석' if fs == 'CFS' else '재무제표 주석'
    sections = [{'title': n['text'], 'text': text_of(web_section(n))} for n in nodes
                if WANTED.search(n['text']) and ('주석' not in n['text'] or notes_kw in n['text'].replace(' ', '').replace('재무제표주석', '재무제표 주석'))]
    return {'corp_name': corp_name, 'year': year, 'fs': fs, 'source': 'dart_web', 'rcept_no': rcp, 'unit': unit.group(1) if unit else None,
            'periods': [str(year), str(year - 1), str(year - 2)], 'lines': lines, 'sections': sections}


# ---------------- 입구 ----------------

def snap_path(company, year, fs):
    return SNAP / f'{company.strip()}_{year}_{fs}.json'


def fetch(company, year, fs='CFS', refresh=False):
    """저장본이 있으면 그것(네트워크 없음), 없으면 DART 홈페이지, 실패하면(키가 있을 때) OpenDART."""
    p = snap_path(company, year, fs)
    if p.exists() and not refresh:
        return dict(json.loads(p.read_text(encoding='utf-8')), source_note='저장본')
    # DART 홈페이지 표가 먼저다: 2025 사업보고서부터 OpenDART fnlttSinglAcntAll의 ord가 표 순서가 아니라(계정 ID 순) 대부분 다시 받게 된다
    try:
        f = from_web(company, year, fs)
    except (DartError, requests.RequestException):
        if not key():
            raise
        f = from_opendart(company, year, fs)
    if not any(l['part'] == 'PL' for l in f['lines']):
        raise DartError('손익계산서 줄을 읽지 못했습니다.')
    SNAP.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(f, ensure_ascii=False, indent=1), encoding='utf-8')
    return f


def suggest(q):
    """회사명 자동완성(DART 홈페이지, 키 불필요)."""
    if len(q.strip()) < 2:
        return []
    try:
        return S.get(WEB + '/auto/autoCompleteCrp.ax', params={'keyword': q.strip()}, timeout=15).json()[:15]
    except (requests.RequestException, ValueError):
        return []
