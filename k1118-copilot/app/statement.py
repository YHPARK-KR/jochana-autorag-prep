"""손익 줄의 성격(분류 대상·소계·법인세…)과 부호를 정하고, 범주가 정해지면 3개년 IFRS 18 손익계산서와 영업이익 차이표를 만든다.
모델을 쓰지 않는다. 숫자는 전부 여기서 계산하고 보고 금액과 대조한다."""
import re

CATS = ['영업', '투자', '재무', '보류']
TOL = 2          # 공시 숫자는 단위 반올림으로 1~2 어긋난다


def bare(name):
    n = re.sub(r'\s|\(주석?[\d,\s]*\)', '', name)
    return re.sub(r'^([ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+|[IVX]+|\d+|[가-하])\.|^\(\d+\)', '', n)   # 「Ⅳ.」「(1)」「1.」 같은 번호 머리(신한지주 2025)


def is_subtotal(name, account_id=''):
    n = bare(name)
    if account_id in ('ifrs-full_GrossProfit', 'dart_OperatingIncomeLoss', 'ifrs-full_ProfitLossBeforeTax',
                      'ifrs-full_ProfitLossFromContinuingOperations', 'ifrs-full_ProfitLoss'):
        return True
    return bool(re.search(r'^(매출총|총영업|순영업|영업|계속영업|당기순)(이익|손실|손익)|차감전|^순\S*(이익|손익|손실)(\(손실\))?$', n))


def is_op_profit(name, account_id=''):
    return account_id == 'dart_OperatingIncomeLoss' or bool(re.fullmatch(r'(순|총)?영업(이익|손실|손익)(\(손실\))?', bare(name)))


def is_pretax(name, account_id=''):
    return account_id == 'ifrs-full_ProfitLossBeforeTax' or '차감전' in bare(name)


def is_net(name, account_id=''):
    return account_id == 'ifrs-full_ProfitLoss' or bool(re.fullmatch(r'(연결)?(계속영업)?당기순(이익|손실|손익)(\(손실\))?', bare(name)))


def is_expense(name):
    n = bare(name)
    # 「지분법이익(손실)」「기타이익(손실)」은 이익 쪽 이름이다(LG전자·한국전력공사 2025)
    return bool(re.search(r'원가|비용|손실|판매비|관리비|상각비|차손', n)) and not re.search(r'손익|이익\(손실\)|수익\(비용\)', n)


def near(parent, kids):
    tol = TOL + len(kids)
    return any(parent) and all(p is None or abs(sum(k or 0 for k in ks) - p) <= tol for p, ks in zip(parent, zip(*kids)))


def rollups(rows):
    """「영업수익 = 바로 아래 줄들의 합」 같은 부모 줄을 아래에서 위로 찾아 소계로 뺀다(안쪽 부모부터).
    자식 합이 부호 포함으로 맞으면 그대로, 금액 합만 맞으면 자식을 부모와 같은 방향(수익/비용)으로 본다."""
    notes = []
    for i in range(len(rows) - 1, -1, -1):
        p, kids = rows[i], []
        if p['kind'] != 'item':
            continue
        for c in rows[i + 1:]:
            if c.get('rolled'):
                continue
            if c['kind'] != 'item':
                break
            kids.append(c)
            if len(kids) < 2 and c['amounts'] != p['amounts']:       # 자식 하나면 금액이 똑같을 때만(SK텔레콤 2025 「영업수익」 = 「매출액」)
                continue
            same = near(p['amounts'], [k['amounts'] for k in kids])
            if near(p['value'], [k['value'] for k in kids]) or same:
                if not near(p['value'], [k['value'] for k in kids]):
                    sign = -1 if any((v or 0) < 0 for v in p['value']) and all((v or 0) <= 0 for v in p['value']) else 1
                    for k in kids:
                        k['value'] = [None if a is None else sign * a for a in k['amounts']]
                p['kind'], p['rolled'] = 'subtotal', True
                notes.append(f'「{p["name"]}」는 아래 {len(kids)}줄의 합계라 분류에서 뺐습니다.')
                break
    return notes


def shape(lines):
    """PL 줄마다 kind를 붙인다: item(분류 대상) / subtotal / tax / disc / net / after(지배·비지배 귀속, 주당이익).
    item에는 value(손익에 더하는 방향의 부호, 3개년)를 붙이고 세전이익과 기간마다 검산한다. 맞지 않으면 줄 하나의 부호 뒤집기,
    그다음 줄 하나를 소계로 빼기를 차례로 시험해 모든 기간이 맞는 경우만 받아들인다."""
    pl = [dict(l) for l in lines if l['part'] == 'PL']
    pre = next((i for i, l in enumerate(pl) if is_pretax(l['name'], l['account_id'])), None)
    net = next((i for i, l in enumerate(pl) if is_net(l['name'], l['account_id'])), None)
    if pre is None or net is None:
        raise ValueError('손익계산서에서 법인세비용차감전순이익 또는 당기순이익 줄을 찾지 못했습니다.')
    # 표에 따라 비용을 음수로 적어 둔다(NAVER·POSCO홀딩스 2025): 비용 이름 줄 대부분이 음수면 금액 부호를 그대로 쓴다
    exp = [l for l in pl[:pre] if is_expense(l['name']) and any(l['amounts'])]
    signed = bool(exp) and sum(all((a or 0) <= 0 for a in l['amounts']) for l in exp) * 2 > len(exp)
    for i, l in enumerate(pl):
        n = bare(l['name'])
        if i == pre or i == net:
            l['kind'] = 'subtotal'
        elif i > net:
            l['kind'] = 'after'
        elif i > pre:
            l['kind'] = 'disc' if '중단영업' in n else 'tax' if '법인세' in n else 'subtotal'
        else:
            l['kind'] = 'subtotal' if is_subtotal(l['name'], l['account_id']) else 'item'
        # 「중단영업당기순손실」을 이미 음수로 적은 표(현대자동차 2025)는 그대로 둔다
        already = l['kind'] == 'disc' and all((a or 0) <= 0 for a in l['amounts'])
        sign = -1 if is_expense(l['name']) and not signed and not already else 1
        l['value'] = [None if a is None else sign * a for a in l['amounts']]
    notes = rollups(pl[:pre])
    target = pl[pre]['amounts']
    items = [l for l in pl if l['kind'] == 'item']

    def ok(rows):
        return all(t is None or abs(sum(l['value'][k] or 0 for l in rows) - t) <= TOL for k, t in enumerate(target))

    def flip(l):
        l['value'] = [None if v is None else -v for v in l['value']]
    if not ok(items):
        for l in items:
            flip(l)
            if ok(items):
                notes.append(f'「{l["name"]}」 부호를 이름이 아니라 세전이익 검산으로 정했습니다.')
                break
            flip(l)
        else:
            for l in items:
                if ok([x for x in items if x is not l]):
                    l['kind'] = 'subtotal'
                    items.remove(l)
                    notes.append(f'「{l["name"]}」는 다른 줄의 합계로 보고 분류에서 뺐습니다(세전이익 검산).')
                    break
    check = [{'period': k, 'reported': t, 'sum': sum(l['value'][k] or 0 for l in items)} for k, t in enumerate(target)]
    for c in check:
        c['ok'] = c['reported'] is None or abs(c['sum'] - c['reported']) <= TOL
    op = next((l for l in pl if l['kind'] == 'subtotal' and is_op_profit(l['name'], l['account_id'])), None)
    for l in pl:
        l['above_op'] = op is not None and l['order'] < op['order']
    if op is not None and not any(l['above_op'] for l in items):
        # 금융지주처럼 영업이익이 맨 위에 합계로 오는 표: 그 아래에서 합이 영업이익과 맞는 줄들이 현행 영업이익 안이다
        run = []
        for l in items:
            if l['order'] < op['order']:
                continue
            run.append(l)
            if near(op['amounts'], [x['value'] for x in run]):
                for x in run:
                    x['above_op'] = True
                break
    for t in [l for l in pl if l['kind'] == 'tax'][:1]:       # 법인세만 양수로 적은 표(신한지주 2025): 당기순이익 검산으로 부호를 정한다
        tv = [sum(l['value'][k] or 0 for l in pl if l['kind'] in ('tax', 'disc')) for k in range(len(target))]
        if all(pl[pre]['amounts'][k] is None or pl[net]['amounts'][k] is None or
               abs(pl[pre]['amounts'][k] - tv[k] - pl[net]['amounts'][k]) <= TOL for k in range(len(target))) and any(tv):
            t['value'] = [None if v is None else -v for v in t['value']]
    # 단일 포괄손익계산서를 웹 표에서 읽으면 OCI가 PL 뒤에 붙어 온다: 순이익 뒤 「기타포괄」부터 주당이익 전까지를 OCI로 옮긴다
    tail = pl[net + 1:]
    start = next((i for i, l in enumerate(tail) if bare(l['name']).startswith('기타포괄')), None)
    moved = [] if start is None else [l for l in tail[start:] if '주당' not in bare(l['name'])]
    pl = [l for l in pl if l not in moved]
    oci = [dict(l, kind='oci') for l in moved + [l for l in lines if l['part'] == 'OCI']]
    return {'pl': pl, 'oci': oci, 'pretax': pl[pre], 'net': pl[net], 'op': op, 'check': check,
            'ok': all(c['ok'] for c in check), 'notes': notes}


def total(rows, k):
    vals = [r['value'][k] for r in rows if r['value'][k] is not None]
    return sum(vals) if vals else None


def statement(shaped, cats):
    """cats: 줄 order → 범주(영업·투자·재무·보류). 3개년 IFRS 18 손익계산서 줄 목록과 기간별 검산을 돌려준다."""
    pl = shaped['pl']
    by = {c: [l for l in pl if l['kind'] == 'item' and cats.get(l['order']) == c] for c in CATS}
    tax = [l for l in pl if l['kind'] == 'tax']
    disc = [l for l in pl if l['kind'] == 'disc']
    n = len(shaped['pretax']['amounts'])
    rows = []

    def block(title, items):
        if items:
            rows.append({'type': 'head', 'name': title})
            rows.extend({'type': 'item', 'name': l['name'], 'order': l['order'], 'cat': cats.get(l['order'], l['kind']), 'value': l['value']} for l in items)

    def sub(name, groups, note=''):
        vals = [sum(total(g, k) or 0 for g in groups) for k in range(n)]
        rows.append({'type': 'sub', 'name': name, 'value': vals, 'note': note})
        return vals
    block('영업 범주', by['영업'])
    op = sub('영업손익', [by['영업']])
    block('투자 범주', by['투자'])
    sub('재무손익 및 법인세 차감 전 손익', [by['영업'], by['투자']],
        '보류 금액 제외' if by['보류'] else '')
    block('재무 범주', by['재무'])
    block('보류 (공시만으로 범주를 정할 수 없음)', by['보류'])
    pre = sub('법인세비용차감전순손익', [by[c] for c in CATS])
    block('법인세 범주', tax)
    block('중단영업 범주', disc)
    net = sub('당기순손익', [by[c] for c in CATS] + [tax, disc])
    if shaped['oci']:
        rows.append({'type': 'head', 'name': '기타포괄손익 (1118호로 바뀌지 않음, 공시 그대로)'})
        rows += [{'type': 'oci', 'name': l['name'], 'value': l['amounts']} for l in shaped['oci']]
    checks = []
    for k in range(n):
        for label, got, want in (('세전이익', pre[k], shaped['pretax']['amounts'][k]), ('당기순이익', net[k], shaped['net']['amounts'][k])):
            if want is not None:
                checks.append({'period': k, 'what': label, 'computed': got, 'reported': want, 'ok': abs(got - want) <= TOL})
    return {'rows': rows, 'checks': checks, 'ok': all(c['ok'] for c in checks), 'op': op}


def bridge(shaped, cats, new_op):
    """현행 영업이익 → 1118호 영업손익 차이표(기간별). 현행 영업이익 줄이 없으면 None."""
    op = shaped['op']
    if op is None:
        return None
    items = [l for l in shaped['pl'] if l['kind'] == 'item']
    moves = []
    for l in items:
        now_op = cats.get(l['order']) == '영업'
        if now_op and not l['above_op']:
            moves.append({'name': l['name'], 'dir': '영업으로 들어옴', 'cat': '영업', 'value': l['value']})
        elif not now_op and l['above_op']:
            moves.append({'name': l['name'], 'dir': f'{cats.get(l["order"])}(으)로 나감', 'cat': cats.get(l['order']),
                          'value': [None if v is None else -v for v in l['value']]})
    n = len(op['amounts'])
    end = [(op['amounts'][k] or 0) + sum(m['value'][k] or 0 for m in moves) for k in range(n)]
    return {'start': op['amounts'], 'start_name': op['name'], 'moves': moves, 'end': end,
            'ok': all(abs(end[k] - new_op[k]) <= TOL for k in range(n))}


def apply_splits(shaped, cats, splits):
    """splits: 줄 order → [{'category', 'share'}]. 회계사가 원천별로 나눈 줄을 범주별 조각 줄로 바꾼 shaped·cats를 돌려준다.
    shortcut: 3개년에 같은 비율을 쓴다(감사조서가 연도별 비율 차이 ±2%p로 본 경우). 연도마다 비율이 크게 다르면 기간별 비율로 바꾼다."""
    if not splits:
        return shaped, cats
    pl, cats = [], dict(cats)
    for l in shaped['pl']:
        parts = splits.get(l['order']) if l['kind'] == 'item' else None
        if not parts:
            pl.append(l)
            continue
        left = list(l['value'])
        for i, p in enumerate(parts):
            last = i == len(parts) - 1
            v = left if last else [None if a is None else round(a * p['share']) for a in l['value']]
            if not last:
                left = [None if a is None else a - b for a, b in zip(left, v)]
            o = l['order'] + (i + 1) / 10
            pl.append(dict(l, order=o, name=f"{l['name']} — {p['category']}분 {p['share']:.0%}", value=v, part_of=l['order']))
            cats[o] = p['category']
    return dict(shaped, pl=pl), cats
