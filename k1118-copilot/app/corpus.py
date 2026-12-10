"""AutoRAG 코퍼스. 세 갈래를 파일로 떨구면 AutoRAG가 파싱·청킹·색인을 한다.
  corpus/standard/  기준서 문단 하나 = 파일 하나 (data/standard_paras.md에서 만든다)
  corpus/company/   회사별 공시 칸 (변환할 때 만든다)
  corpus/firm/      회계법인 자체 자료: 감사조서, 회계정책, 계정 명세 등 (사람이 넣는다)
AutoRAG 설정은 프로젝트 안 autorag/config.json(AUTORAG_CONFIG)이라 이 PC의 다른 색인을 건드리지 않는다."""
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / 'corpus'
AR = ROOT / 'autorag'
CONFIG = AR / 'config.json'
CHUNK = 4000


def standard():
    """문단 번호 → 요지 텍스트."""
    src = (ROOT / 'data' / 'standard_paras.md').read_text(encoding='utf-8')
    src = re.sub(r'<!--.*?-->', '', src, flags=re.S)
    return {m.group(1): m.group(2).strip() for m in re.finditer(r'^### (B?\d+)\n(.*?)(?=^### |\Z)', src, re.M | re.S)}


def write_standard():
    d = CORPUS / 'standard'
    d.mkdir(parents=True, exist_ok=True)
    for p, text in standard().items():
        f = d / f'para_{p}.md'
        body = f'# IFRS 18 문단 {p} (K-IFRS 1118호 {p}문단)\n\n{text}\n'
        if not f.exists() or f.read_text(encoding='utf-8') != body:
            f.write_text(body, encoding='utf-8')


def safe(s):
    return re.sub(r'[\\/:*?"<>|\s]+', '_', s).strip('_')[:60]


def pieces(text):
    """긴 칸(주석 전체 등)을 주석 제목 줄(「12. 금융수익」) 경계로, 그래도 길면 글자 수로 나눈다."""
    parts, cur = [], []
    for line in text.splitlines():
        if re.match(r'^\d{1,2}\.\s*\S', line) and sum(map(len, cur)) > 500:
            parts.append('\n'.join(cur))
            cur = []
        cur.append(line)
    parts.append('\n'.join(cur))
    out = []
    for p in parts:
        out += [p[i:i + CHUNK] for i in range(0, len(p), CHUNK)] or ['']
    return [p for p in out if p.strip()]


def company_dir(f):
    return CORPUS / 'company' / safe(f'{f["corp_name"]}_{f["year"]}_{f["fs"]}')


def write_company(f):
    d = company_dir(f)
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    head = f'{f["corp_name"]} {f["year"]} 사업보고서 ({"연결" if f["fs"] == "CFS" else "별도"})'
    k = 0
    for s in f['sections']:
        for i, p in enumerate(pieces(s['text'])):
            k += 1
            title = s['title'] + (f' ({i + 1})' if i else '')
            (d / f'{k:03d}_{safe(s["title"])}.md').write_text(f'# {head} - {title}\n\n{p}\n', encoding='utf-8')
    return k


def env():
    return dict(os.environ, AUTORAG_CONFIG=str(CONFIG))


def autorag_bin():
    # 프로젝트 안 설치(npm install)를 먼저 본다: Microsoft Store 파이썬은 AppData의 전역 npm 설치를 보지 못한다
    return shutil.which('autorag', path=str(ROOT / 'node_modules' / '.bin')) or shutil.which('autorag')


def run(*args, timeout=600):
    exe = autorag_bin()
    if not exe:
        return False, 'autorag CLI가 없습니다(npm i -g @autorag/librarian).'
    r = subprocess.run([exe, *args], cwd=ROOT, env=env(), capture_output=True, text=True, encoding='utf-8', timeout=timeout)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def refresh():
    """프로젝트 전용 설정이 없으면 만들고, 증분 색인을 돌린다. (성공 여부, 메시지)"""
    (CORPUS / 'firm').mkdir(parents=True, exist_ok=True)
    write_standard()
    if not CONFIG.exists():
        AR.mkdir(exist_ok=True)
        ok, msg = run('lite', 'init', '--search-paths', str(CORPUS), '--workspace', str(AR / 'ws'), '--memory-path', str(AR / 'memory.json'))
        if not ok:
            return False, msg
    return run('lite', 'refresh')
