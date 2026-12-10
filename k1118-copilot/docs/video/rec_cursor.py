import sys, time, glob, shutil
from playwright.sync_api import sync_playwright
V=sys.argv[1]; MODE=sys.argv[2]
MARK=open(f'{V}/capture.py').read().split('MARK = r"""')[1].split('"""')[0]
CURSOR = r"""
window.addEventListener('DOMContentLoaded', () => {
  const c = document.createElement('div'); c.id='vcur';
  c.innerHTML = '<svg width="30" height="30" viewBox="0 0 24 24"><path d="M3 2l7.5 19 2.6-7.4L20.5 11z" fill="#14110f" stroke="#fffdfa" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  Object.assign(c.style,{position:'fixed',left:'0',top:'0',zIndex:100000,pointerEvents:'none',transform:'translate(-3px,-2px)'});
  document.body.appendChild(c);
  document.addEventListener('mousemove', e => { c.style.left=e.clientX+'px'; c.style.top=e.clientY+'px'; }, true);
  document.addEventListener('mousedown', e => {
    const r=document.createElement('div');
    Object.assign(r.style,{position:'fixed',left:(e.clientX-18)+'px',top:(e.clientY-18)+'px',width:'36px',height:'36px',borderRadius:'50%',border:'3px solid #e3262d',zIndex:99999,pointerEvents:'none',transition:'transform .45s, opacity .45s'});
    document.body.appendChild(r); requestAnimationFrame(()=>{r.style.transform='scale(1.8)';r.style.opacity='0'}); setTimeout(()=>r.remove(),500);
  }, true);
});
"""
def center(pg, sel=None, handle=None):
    el = handle or pg.locator(sel).first
    bb = el.bounding_box(); return bb['x']+bb['width']/2, bb['y']+bb['height']/2
def go(pg, sel=None, handle=None, click=True, steps=30):
    if sel: pg.locator(sel).first.scroll_into_view_if_needed()
    x,y = center(pg, sel, handle); pg.mouse.move(x,y,steps=steps); pg.wait_for_timeout(250)
    if click: pg.mouse.click(x,y)
def wheel(pg, dy, n=8):
    for _ in range(n): pg.mouse.wheel(0, dy/n); pg.wait_for_timeout(60)
with sync_playwright() as p:
    b=p.chromium.launch()
    ctx=b.new_context(viewport={'width':1536,'height':864}, device_scale_factor=1.25, record_video_dir=f'{V}/rec_{MODE}', record_video_size={'width':1920,'height':1080})
    T0=time.time(); ctx.add_init_script(CURSOR)
    mark=lambda n: print('MARK', n, round(time.time()-T0,2), flush=True)
    pg=ctx.new_page(); pg.goto('http://127.0.0.1:8811/'); pg.wait_for_timeout(1200); pg.add_script_tag(content=MARK)
    pg.mouse.move(700,300)
    if MODE=='live':
        go(pg,'#company'); pg.keyboard.type('누리온로보틱스', delay=110); pg.keyboard.press('Tab'); pg.wait_for_timeout(300)
        go(pg,'#mode'); pg.select_option('#mode','finance'); pg.wait_for_timeout(500)
        go(pg,'#go'); t0=time.time(); mark('load_start'); pg.wait_for_timeout(1200)
        h=pg.evaluate_handle("[...document.querySelectorAll('h2,h3')].find(e=>e.innerText.includes('실시간 호출 기록')).parentElement")
        go(pg, handle=h.as_element(), click=False, steps=40)
        pg.evaluate("{const h=[...document.querySelectorAll('h2,h3')].find(e=>e.innerText.includes('실시간 호출 기록')); mk(h.parentElement,'Qwen 호출이 실시간으로 쌓임')}")
        k=0
        while not pg.query_selector('#out .banner') and time.time()-t0<300:
            pg.wait_for_timeout(2000); k+=1
            if k==8: pg.evaluate('clr()'); wheel(pg, 420); go(pg,'#log',click=False,steps=30)
        mark('load_end'); print('run sec', round(time.time()-t0))
        pg.evaluate('clr()'); pg.wait_for_timeout(800)
        y=pg.evaluate("document.querySelector('#vs').getBoundingClientRect().top"); wheel(pg, y-40, 14); pg.wait_for_timeout(600)
        rows=pg.query_selector_all('#vs .vs > div:nth-child(2) tr[data-o]')
        for r in rows[:4]: go(pg, handle=r, click=False, steps=18); pg.wait_for_timeout(500)
        pg.wait_for_timeout(1000)
    else:
        go(pg,'#saved',click=False); pg.select_option('#saved','현대자동차_2025_CFS_finance.json'); pg.wait_for_timeout(2000)
        row=pg.evaluate_handle("[...document.querySelectorAll('tr')].reverse().find(t=>t.innerText.trim().startsWith('금융수익'))").as_element()
        y=row.bounding_box()['y']; wheel(pg, y-300, 16); pg.wait_for_timeout(500)
        row.scroll_into_view_if_needed(); go(pg, handle=row); pg.wait_for_timeout(1200)
        if not pg.query_selector('#detail .agent-box'): row.click(); pg.wait_for_timeout(1200)
        y=pg.evaluate("document.querySelector('.agent-box').getBoundingClientRect().top"); wheel(pg, y-60, 10); pg.wait_for_timeout(500)
        go(pg,'.agent-go'); pg.wait_for_function("document.querySelector('.agent-meta').textContent.includes('완료')", timeout=60000); pg.wait_for_timeout(1200)
        go(pg,'.agent-fresh'); t0=time.time(); mark('load_start'); pg.wait_for_timeout(500)
        pg.evaluate("mk('.agent-box','AutoRAG Agent 실제 호출 (autorag search, 판단 모델 Qwen)',6)")
        go(pg,'.agent-log',click=False,steps=30)
        m=''
        while time.time()-t0<420:
            pg.wait_for_timeout(3000); pg.evaluate("clr(); mk('.agent-box','AutoRAG Agent 실제 호출 (autorag search, 판단 모델 Qwen)',6)")
            m=pg.evaluate("document.querySelector('.agent-meta').textContent")
            if '완료' in m or '실패' in m or '끊김' in m: break
        mark('load_end'); print('meta', m, 'sec', round(time.time()-t0))
        go(pg,'.agent-out',click=False,steps=30); pg.wait_for_timeout(2500)
    pg.screenshot(path=f'{V}/shots/{MODE}_cur_end.png')
    pg.close(); ctx.close(); b.close()
    shutil.copy(sorted(glob.glob(f'{V}/rec_{MODE}/*.webm'))[-1], f'{V}/{MODE}_cur.webm'); print('saved')
