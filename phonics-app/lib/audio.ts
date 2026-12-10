"use client";

const missing = new Set<string>();

export function speak(text: string, rate = 0.8): Promise<void> {
  return new Promise((resolve) => {
    if (typeof speechSynthesis === "undefined") return resolve();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "en-US";
    u.rate = rate;
    u.onend = u.onerror = () => resolve();
    speechSynthesis.speak(u);
  });
}

/**
 * 음소 하나를 재생한다. public/phonemes/{slug}.mp3 가 있으면 그 녹음을 쓴다.
 * shortcut: 녹음 파일이 없으면 TTS로 say 힌트("sss", "a, apple")를 읽어 순수 음가와 다르다, 실제 학습용이면 음소 녹음 mp3를 채운다.
 */
export function playPhoneme(slug: string, say: string): Promise<void> {
  if (missing.has(slug)) return speak(say, 0.7);
  return new Promise((resolve) => {
    const audio = new Audio(`/phonemes/${slug}.mp3`);
    audio.onended = () => resolve();
    let fellBack = false;
    // 파일이 없으면 onerror와 play() 거절이 둘 다 오므로 한 번만 대체 재생한다
    const fallback = () => {
      if (fellBack) return;
      fellBack = true;
      missing.add(slug);
      speak(say, 0.7).then(resolve);
    };
    audio.onerror = fallback;
    audio.play().catch(fallback);
  });
}
