// 계정 상세(#detail)에 「회계사 판단」 칸을 붙인다: 한 범주로 확정하거나, 보류 줄을 원천별 비율로 나눠 각 범주에 배분.
// 저장하면 /api/accept 가 판단 기록(corpus/firm/판단기록_회사.md)을 남기고 3개년 손익계산서를 다시 계산해 돌려준다. 스타일은 index.html 것을 그대로 쓴다.
(() => {
  const CATS = ['영업', '투자', '재무'];
  const base = window.detail;

  // 처음 보여 줄 비율: 이미 나눈 판단 → 그대로, 반증석이 다른 범주를 댄 보류 줄 → AI 제안/대안 반반, 그 밖 → AI 범주 100%
  function initial(l) {
    const d = l.decision, s = {영업: 0, 투자: 0, 재무: 0};
    if (d.split) { d.split.forEach(p => s[p.category] = Math.round(p.share * 100)); return s; }
    const main = CATS.includes(d.category) ? d.category : CATS.includes(d.proposed) ? d.proposed : CATS.includes(l.classify.category) ? l.classify.category : '영업';
    const alt = CATS.includes(d.alt) && d.alt !== main ? d.alt : null;
    if (alt && d.status === '보류') { s[main] = 50; s[alt] = 50; } else s[main] = 100;
    return s;
  }

  window.detail = o => {
    base(o);
    const l = R.lines.find(x => x.order === o), el = document.querySelector('#detail');
    if (!l || el.querySelector('.review-box')) return;
    const s = initial(l), done = l.decision.status === '회계사 확정';
    const box = document.createElement('div');
    box.className = 'review-box';
    box.innerHTML = `<h3>회계사 판단 <span class="mute">${done ? '확정됨 · 고치면 다시 계산' : '범주를 확정하거나, 원천이 섞인 줄은 감사조서 비율로 나눕니다'}</span></h3>
      <div class="row">${CATS.map(c => `<label>${chip(c)} <input type="number" min="0" max="100" step="1" value="${s[c]}" data-c="${c}" style="width:5em" aria-label="${c} 비율(%)"> %</label>`).join(' ')}</div>
      <div class="row"><input class="review-note" placeholder="근거 메모 (예: 감사조서 손익 원천 분석, 외화사채분 15%)" style="flex:1;min-width:16em" aria-label="근거 메모">
        <button class="review-go">판단 저장하고 다시 계산</button><span class="mute review-msg" role="status"></span></div>
      <p class="mute">저장하면 판단 기록이 법인 내부자료로 남고, 다음 변환에서 이 계정은 그 판단을 근거로 바로 씁니다.</p>`;
    el.insertBefore(box, el.querySelector('h3'));
    const msg = box.querySelector('.review-msg');
    box.querySelector('.review-go').onclick = async e => {
      const parts = [...box.querySelectorAll('input[data-c]')].map(i => ({category: i.dataset.c, share: (+i.value || 0) / 100})).filter(p => p.share > 0);
      const sum = Math.round(parts.reduce((a, p) => a + p.share, 0) * 100);
      if (sum !== 100) { msg.textContent = `비율 합이 ${sum}%입니다. 100%로 맞춰 주세요.`; return; }
      e.target.disabled = true; msg.textContent = '저장하고 다시 계산하는 중…';
      const res = await fetch('/api/accept', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({company: R.company, year: R.year, fs: R.fs, mode: R.mode, order: o, parts, note: box.querySelector('.review-note').value})});
      if (!res.ok) { msg.textContent = '저장 실패: ' + ((await res.json().catch(() => ({}))).detail || res.status); e.target.disabled = false; return; }
      const y = YEAR; show(await res.json()); YEAR = y; renderVs(); window.detail(o);
    };
  };
})();
