import sys
from playwright.sync_api import sync_playwright
V=sys.argv[1]
MARK=open(f'{V}/capture.py').read().split('MARK = r"""')[1].split('"""')[0]
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={'width':1536,'height':864}, device_scale_factor=1.25); pg=ctx.new_page()
    pg.goto('http://127.0.0.1:8811/'); pg.wait_for_timeout(1500); pg.add_script_tag(content=MARK)
    pg.select_option('#saved','누리온로보틱스_2025_CFS_finance.json'); pg.wait_for_timeout(2500)
    pg.evaluate("top_('#vs .legend',70)")
    pg.evaluate("mk('#vs .legend','1118호 다섯 범주 (보류는 회계사에게)',6)")
    pg.evaluate("{const L=document.querySelector('#vs .vs > div:nth-child(1)'); const rs=[...L.querySelectorAll('tr')]; const a=rs.find(t=>t.innerText.includes('할부금융 이자수익')); const c=rs.find(t=>t.innerText.includes('예금이자수익')); mk(a,'같은 이자수익: 고객 금융이 본업이면 영업',3); mk(c,'예금 이자는 투자',3);}")
    pg.wait_for_timeout(400); pg.screenshot(path=f'{V}/shots/s3app.png'); b.close()
