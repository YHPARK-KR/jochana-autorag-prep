// Qwen API 연결 띠: 연결 상태·좌석별 모델·키 입력 창·연결 시험·실시간 호출 기록. 값은 web/DESIGN.md 토큰(var)만 쓴다.
(() => {
  const css = `
.qw{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:20px}
@media (max-width:900px){.qw{grid-template-columns:minmax(0,1fr)}}
.qw h2{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.qw-st{font-size:12px;font-weight:600;padding:2px 8px;border-radius:var(--r-sheet)}
.qw-st.on{background:var(--ok-soft);color:var(--ok)}.qw-st.off{background:var(--bad-soft);color:var(--bad)}
.qw dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:4px 16px;margin:0 0 12px;font-size:13px}
.qw dt{color:var(--mute)}.qw dd{margin:0;font-family:var(--font-num);font-size:13px;overflow-wrap:anywhere}
.qw-seats{width:100%;font-size:13px;margin-bottom:12px}.qw-seats td{padding:4px 8px}.qw-seats td:last-child{font-family:var(--font-num)}
.qw-sum{font-size:13px;color:var(--mute);margin:0 0 8px}.qw-sum b{font-family:var(--font-num);color:var(--ink)}
.qw-log{list-style:none;margin:0;padding:0;border-top:1px solid var(--ink);max-height:236px;overflow:auto}
.qw-log li{display:grid;grid-template-columns:64px minmax(0,1fr) auto;gap:8px;padding:6px 0;border-bottom:1px solid var(--line);font-size:13px}
.qw-log li.new{background:var(--acc-soft)}
.qw-log .t,.qw-log .m{font-family:var(--font-num);font-size:12px;color:var(--mute)}.qw-log .m{text-align:right;white-space:nowrap}
.qw-log .bad{color:var(--bad)}.qw-log .run{color:var(--warn)}
.qw-reply{font-size:13px;background:var(--bg);border-radius:var(--r-sheet);padding:8px 12px;margin:8px 0 0}
dialog.qw-dlg{border:0;border-radius:var(--r-sheet);padding:20px;max-width:min(92vw,480px);width:100%;background:var(--card);color:var(--ink);box-shadow:var(--shadow-sheet)}
dialog.qw-dlg::backdrop{background:color-mix(in srgb,var(--ink) 45%,transparent)}
dialog.qw-dlg form{display:block}dialog.qw-dlg label{display:flex;width:100%}
dialog.qw-dlg h3{margin:0 0 12px;font-size:17px}dialog.qw-dlg label{margin-bottom:12px}dialog.qw-dlg input{width:100%;font-family:var(--font-num)}
dialog.qw-dlg .row{justify-content:flex-end}`;
  document.head.insertAdjacentHTML('beforeend', `<style>${css}</style>`);
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const anchor = document.querySelector('main > section.card');
  const card = document.createElement('section');
  card.className = 'card';
  card.innerHTML = `<div class="qw">
    <div><h2>Qwen API 연결 <span class="qw-st off">확인 중</span></h2>
      <dl><dt>주소</dt><dd class="qw-host">-</dd><dt>방식</dt><dd class="qw-api">-</dd><dt>API 키</dt><dd class="qw-key">-</dd></dl>
      <table class="qw-seats"><tbody></tbody></table>
      <div class="row"><button class="sub qw-open">API 키 입력</button><button class="qw-ping">연결 시험</button></div>
      <div class="qw-out"></div></div>
    <div><h2>실시간 호출 기록</h2>
      <p class="qw-sum">이 서버가 지금까지 부른 횟수: Qwen <b class="qw-n">0</b>회, <b class="qw-tok">0</b>토큰, AutoRAG Agent <b class="qw-ag">0</b>회</p>
      <ol class="qw-log"><li><span class="t"></span><span class="mute">아직 호출이 없습니다. 변환이나 연결 시험을 누르면 여기에 한 줄씩 쌓입니다.</span><span></span></li></ol></div>
  </div>
  <dialog class="qw-dlg"><form method="dialog">
    <h3>Qwen API 키 입력</h3>
    <label>API 키<input class="qw-k" type="password" autocomplete="off" placeholder="sk-..." required></label>
    <label>주소(비우면 지금 주소 그대로)<input class="qw-b" type="url" placeholder="https://.../compatible-mode/v1"></label>
    <p class="mute" style="margin:0 0 12px">키는 이 서버 메모리에만 두고 파일에 쓰지 않습니다. 저장하면 바로 연결 시험을 합니다.</p>
    <div class="row"><button class="sub" value="cancel" formnovalidate>닫기</button><button class="qw-save" value="save">저장하고 시험</button></div>
  </form></dialog>`;
  anchor.after(card);
  const $ = s => card.querySelector(s);

  function show(s) {
    $('.qw-st').className = 'qw-st ' + (s.ready ? 'on' : 'off');
    $('.qw-st').textContent = s.ready ? '연결됨' : '키 없음';
    $('.qw-host').textContent = s.base_host; $('.qw-api').textContent = s.api; $('.qw-key').textContent = s.key || '없음';
    $('.qw-seats tbody').innerHTML = s.seats.map(x => `<tr><td>${esc(x.seat)}</td><td>${esc(x.model)}</td></tr>`).join('');
  }
  function result(r) {
    show(r);
    $('.qw-out').innerHTML = r.ok
      ? `<div class="qw-reply"><b>${esc(r.model)}</b> 응답 ${(r.ms / 1000).toFixed(1)}초, ${r.tokens ?? '-'}토큰<br>${esc(r.reply)}</div>`
      : `<div class="qw-reply bad">연결 실패: ${esc(r.error || r.detail)}</div>`;
    poll();
  }
  async function post(url, body) {
    const res = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: body ? JSON.stringify(body) : undefined});
    const j = await res.json();
    return res.ok ? j : {ok: false, error: j.detail, ...(await (await fetch('/api/qwen/status')).json())};
  }
  $('.qw-ping').onclick = async e => {
    e.target.disabled = true; $('.qw-out').innerHTML = '<div class="qw-reply mute">Qwen에 실제로 묻는 중…</div>';
    try { result(await post('/api/qwen/ping')); } finally { e.target.disabled = false; }
  };
  const dlg = $('.qw-dlg');
  $('.qw-open').onclick = () => { $('.qw-k').value = ''; dlg.showModal(); $('.qw-k').focus(); };
  dlg.addEventListener('close', async () => {
    if (dlg.returnValue !== 'save' || !$('.qw-k').value.trim()) return;
    $('.qw-out').innerHTML = '<div class="qw-reply mute">새 키로 연결 시험 중…</div>';
    result(await post('/api/qwen/key', {key: $('.qw-k').value, base_url: $('.qw-b').value}));
    $('.qw-k').value = '';
  });

  let last = 0, n = 0, tok = 0, ag = 0, first = true;
  async function poll() {
    try {
      const calls = await (await fetch('/api/qwen/calls?after=' + last)).json();
      if (!calls.length) return;
      const log = $('.qw-log');
      if (first) { log.innerHTML = ''; first = false; }
      log.querySelectorAll('li.new').forEach(li => li.classList.remove('new'));
      for (const c of calls) {
        last = c.id;
        const isAgent = c.seat.startsWith('AutoRAG');
        if (c.ok !== null) { if (isAgent) ag++; else { n++; tok += c.tokens || 0; } }
        const state = c.ok === null ? '<span class="run">진행 중</span>' : c.ok ? `${(c.ms / 1000).toFixed(1)}초${c.tokens ? `, ${c.tokens.toLocaleString()}토큰` : ''}` : `<span class="bad">실패 ${esc(c.error || '')}</span>`;
        log.insertAdjacentHTML('afterbegin', `<li class="new"><span class="t">${esc(c.at)}</span><span>${esc(c.seat)} <span class="mute">${esc(c.model)}</span></span><span class="m">${state}</span></li>`);
      }
      while (log.children.length > 60) log.lastElementChild.remove();
      $('.qw-n').textContent = n.toLocaleString(); $('.qw-tok').textContent = tok.toLocaleString(); $('.qw-ag').textContent = ag;
    } catch (_) { /* 서버 재시작 중이면 다음 차례에 */ }
  }
  fetch('/api/qwen/status').then(r => r.json()).then(show);
  setInterval(poll, 1500); poll();
})();
