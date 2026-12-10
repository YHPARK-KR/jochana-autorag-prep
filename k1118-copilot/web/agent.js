// 계정 상세(#detail)가 열릴 때마다 「AutoRAG Agent로 더 찾기」를 붙인다.
// /api/agent 가 autorag search(판단 모델 Qwen)의 진행·첫 답·검증 답을 SSE로 보낸다. 화면 스타일은 index.html 것을 그대로 쓴다.
(() => {
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const md = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\n/g, '<br>');

  function attach(el) {
    if (el.querySelector('.agent-box') || el.classList.contains('hidden')) return;
    const h = el.querySelector('h2'); if (!h) return;
    const account = h.childNodes[0].textContent.split('→')[0].trim();
    const status = (h.querySelector('.b') || {}).textContent || '';
    const now = (el.querySelector('p.mute') || {}).textContent?.match(/현행 ([^·]+)/)?.[1]?.trim() || '';
    const box = document.createElement('div');
    box.className = 'agent-box';
    box.innerHTML = `<h3>AutoRAG Agent로 더 찾기 <span class="mute">autorag search · 판단 모델 Qwen</span></h3>
      <p class="mute">${status.startsWith('확정') ? '확정된 계정도 다시 확인할 수 있습니다.' : '좌석 판정이 확정이 아니면 AutoRAG Agent가 검색어를 바꿔 가며 근거를 더 찾습니다.'} 1∼2분 걸립니다.</p>
      <div class="row"><button class="agent-go">AutoRAG Agent로 더 찾기</button><button class="sub agent-fresh hidden">다시 찾기</button><span class="mute agent-meta"></span></div>
      <pre class="agent-log" style="font:12px/1.6 var(--font-num);color:var(--mute);max-height:120px;overflow:auto;white-space:pre-wrap;margin:6px 0"></pre>
      <div class="agent-out"></div>`;
    el.insertBefore(box, el.querySelector('details'));
    box.querySelector('.agent-go').onclick = e => run(e.target, box, account, now, false);
    box.querySelector('.agent-fresh').onclick = () => run(box.querySelector('.agent-go'), box, account, now, true);
  }

  function run(btn, box, account, now, fresh) {
    btn.disabled = true;
    const log = box.querySelector('.agent-log'), out = box.querySelector('.agent-out'), meta = box.querySelector('.agent-meta');
    log.textContent = ''; out.innerHTML = '';
    const t0 = Date.now(); let last = '';
    const es = new EventSource('/api/agent?' + new URLSearchParams({account, now, company: (typeof R !== 'undefined' && R && R.company) || '', fresh}));
    es.onmessage = m => {
      const e = JSON.parse(m.data);
      if (e.type === 'start') {
        meta.textContent = `판단 모델 ${e.model}` + (e.cached ? ` · 저장된 답 (${e.cached}에 찾음)` : '');
        box.querySelector('.agent-fresh').classList.toggle('hidden', !e.cached);
      }
      else if (e.type === 'progress') {
        // 진행 문구는 글자 단위로 늘어나며 온다: 마지막 줄을 갈아 끼운다
        if (last && e.text.startsWith(last)) log.textContent = log.textContent.slice(0, -last.length - 1);
        log.textContent += e.text + '\n'; last = e.text; log.scrollTop = 1e9;
      } else if (e.type === 'preliminary' || e.type === 'final') {
        const sec = e.sec ?? Math.round((Date.now() - t0) / 1000);
        out.insertAdjacentHTML('beforeend', `<div class="ev"><b>${e.type === 'preliminary' ? '첫 답' : 'AutoRAG 원문 재검증'} · ${sec}초</b><br>${md(e.answer)}
          ${(e.results || []).length ? '<ul>' + e.results.map(r => `<li>[${r.n}] ${esc(r.section || r.title)} <span class="mute">${esc(r.source)}</span></li>`).join('') + '</ul>' : ''}</div>`);
      } else if (e.type === 'done') {
        es.close(); btn.disabled = false;
        meta.textContent += ` · ${e.sec ?? Math.round((Date.now() - t0) / 1000)}초 · ${e.ok ? '완료' : '실패 ' + (e.error || e.code || '')}`;
      }
    };
    es.onerror = () => { es.close(); btn.disabled = false; meta.textContent += ' · 연결 끊김'; };
  }

  // 결과를 다시 그리면 #detail 자체가 새로 만들어지므로 body 전체를 지켜본다
  new MutationObserver(() => { const el = document.querySelector('#detail'); if (el) attach(el); })
    .observe(document.body, {childList: true, subtree: true, attributes: true, attributeFilter: ['class']});
})();
