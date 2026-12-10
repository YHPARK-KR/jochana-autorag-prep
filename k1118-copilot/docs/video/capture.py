import sys, subprocess, time, shutil, glob
from playwright.sync_api import sync_playwright
V=sys.argv[1]; what=sys.argv[2:]
REPO='/Users/yh/Projects/jochana-autorag-prep/k1118-copilot'
URL='http://127.0.0.1:8811/'
MARK = r"""
window.mk = (el, label, pad=8) => {
  if (typeof el === 'string') el = document.querySelector(el);
  const r = el.getBoundingClientRect();
  const d = document.createElement('div'); d.className='vbox';
  Object.assign(d.style,{position:'absolute',left:(r.left+scrollX-pad)+'px',top:(r.top+scrollY-pad)+'px',width:(r.width+pad*2)+'px',height:(r.height+pad*2)+'px',border:'4px solid #e3262d',zIndex:9999,pointerEvents:'none',boxSizing:'border-box'});
  const t = document.createElement('div'); t.textContent=label;
  Object.assign(t.style,{position:'absolute',left:'-4px',top:'-34px',background:'#e3262d',color:'#fffdfa',font:'700 17px Pretendard,sans-serif',padding:'4px 10px',whiteSpace:'nowrap'});
  d.appendChild(t); document.body.appendChild(d);
};
window.clr = () => document.querySelectorAll('.vbox').forEach(e=>e.remove());
window.byText = (sel, txt) => [...document.querySelectorAll(sel)].find(e => e.innerText.includes(txt));
window.top_ = (el, off=60) => { if (typeof el==='string') el=document.querySelector(el); window.scrollTo(0, el.getBoundingClientRect().top+scrollY-off); };
"""
def restore():
    subprocess.run(['git','-C',REPO,'checkout','--','results/누리온로보틱스_2025_CFS_finance.json'])
with sync_playwright() as p:
    b=p.chromium.launch()
    if 'cards' in what:
        pg=b.new_page(viewport={'width':1920,'height':1080})
        for s in ['s1','s2','s3','s4','s9']:
            pg.goto(f'file://{REPO}/docs/video/cards.html#{s}'); pg.reload(); pg.wait_for_timeout(1500)
            pg.screenshot(path=f'{V}/shots/{s}.png')
        pg.close()
    if 'live' in what:
        ctx=b.new_context(viewport={'width':1920,'height':1080}, record_video_dir=f'{V}/rec', record_video_size={'width':1920,'height':1080})
        pg=ctx.new_page(); pg.goto(URL); pg.wait_for_timeout(2000); pg.add_script_tag(content=MARK)
        pg.evaluate("window.scrollTo(0,200)"); pg.wait_for_timeout(500)
        pg.fill('#company','누리온로보틱스')
        pg.select_option('#mode','finance'); pg.wait_for_timeout(600)
        pg.evaluate("mk('#f','회사 이름, 연도, 연결·별도만 넣고 변환')"); pg.wait_for_timeout(1800)
        pg.evaluate("clr()"); t0=time.time(); pg.click('#go'); pg.wait_for_timeout(1500)
        pg.evaluate("{const h=[...document.querySelectorAll('h2,h3')].find(e=>e.innerText.includes('실시간 호출 기록')); mk(h.parentElement,'Qwen 호출이 실시간으로 쌓임')}")
        try:
            pg.wait_for_selector('#out .banner', timeout=300000)
        except Exception as e: print('timeout', e)
        print('run sec', round(time.time()-t0))
        pg.wait_for_timeout(1200); pg.evaluate("clr(); document.querySelector('#vs').scrollIntoView({behavior:'smooth'})"); pg.wait_for_timeout(3000)
        pg.screenshot(path=f'{V}/shots/live_end.png')
        pg.close(); ctx.close()
        vids=sorted(glob.glob(f'{V}/rec/*.webm')); shutil.copy(vids[-1], f'{V}/live.webm')
        restore()
    if 'stills' in what:
        restore()
        ctx=b.new_context(viewport={'width':1536,'height':864}, device_scale_factor=1.25)
        pg=ctx.new_page(); pg.goto(URL); pg.wait_for_timeout(2000); pg.add_script_tag(content=MARK)
        # s5 Qwen 연결
        pg.evaluate("top_(byText('section.card','Qwen API 연결'),24)")
        pg.evaluate("mk('.qw-seats','Qwen 모델 7자리, 검색 임베딩까지 Qwen API')")
        pg.evaluate("{const h=[...document.querySelectorAll('h2,h3')].find(e=>e.innerText.includes('실시간 호출 기록')); mk(h.parentElement,'실시간 호출 기록')}")
        pg.wait_for_timeout(400); pg.screenshot(path=f'{V}/shots/s5.png'); pg.evaluate('clr()')
        pg.select_option('#saved','누리온로보틱스_2025_CFS_finance.json'); pg.wait_for_timeout(2500)
        pg.evaluate("top_('#vs .vs',110)")
        pg.evaluate("mk('#vs .vs > div:nth-child(2)','전환 후: 1118호 다섯 범주로 다시 짠 손익계산서',6)")
        pg.wait_for_timeout(400); pg.screenshot(path=f'{V}/shots/s7a.png'); pg.evaluate('clr()')
        pg.evaluate("top_('.banner',150)")
        pg.evaluate("mk('.banner','3개년 모두 세전이익·당기순이익 공시 금액과 일치')")
        pg.evaluate("{const e=[...document.querySelectorAll('section.card *')].find(e=>e.children.length===0&&e.innerText.includes('줄 판정')); let c=e; for(let i=0;i<2;i++) c=c.parentElement; mk(c,'정답표 16줄 모두 일치, 근거 없음 0건')}")
        pg.wait_for_timeout(400); pg.screenshot(path=f'{V}/shots/s7b.png'); pg.evaluate('clr()')
        pg.evaluate("top_(byText('section.card','회계사 판단 필요'),24)")
        pg.evaluate("{const li=[...document.querySelectorAll('ol.todo li')].find(e=>e.innerText.startsWith('외환차익')); mk(li,'성격이 섞인 계정은 보류, 원천별로 나눠 회계사가 확정')}")
        pg.wait_for_timeout(400); pg.screenshot(path=f'{V}/shots/s8a.png'); pg.evaluate('clr()')
        pg.select_option('#saved','현대자동차_2025_CFS_finance.json'); pg.wait_for_timeout(2500)
        row=pg.evaluate_handle("[...document.querySelectorAll('tr')].reverse().find(t=>t.innerText.trim().startsWith('금융수익'))")
        row.as_element().click(); pg.wait_for_timeout(1500)
        pg.click('.agent-go'); 
        pg.wait_for_function("document.querySelector('.agent-meta')?.textContent.includes('완료')||document.querySelector('.agent-meta')?.textContent.includes('실패')", timeout=360000)
        pg.evaluate("top_('.agent-box',60)")
        pg.evaluate("mk('.agent-box','AutoRAG Agent: 검색어를 바꿔 가며 근거를 더 찾음 (판단 모델 Qwen)',6)")
        pg.wait_for_timeout(400); pg.screenshot(path=f'{V}/shots/s8b.png'); pg.evaluate('clr()')
        pg.evaluate("top_('#detail',60)")
        pg.evaluate("{const h=[...document.querySelectorAll('#detail h3, #detail h4, #detail b, #detail strong')].find(e=>e.innerText.includes('회계사 판단')); let c=h.parentElement; mk(c,'회계사가 범주 확정, 판단은 다음 변환에 재사용',6)}")
        pg.wait_for_timeout(400); pg.screenshot(path=f'{V}/shots/s8c.png')
        print(pg.evaluate("document.querySelector('.agent-meta').textContent"))
        ctx.close()
    b.close()
