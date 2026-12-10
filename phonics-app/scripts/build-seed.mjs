// 단어표 → data/g2p_phonics_db.jsonl 생성 + 검증 (철자 이어붙이면 단어, 음소는 커리큘럼 목록 안)
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const dataDir = fileURLToPath(new URL("../data/", import.meta.url));
const curriculum = JSON.parse(readFileSync(dataDir + "phonics_curriculum.json", "utf8"));
const known = new Set(curriculum.phonemes.map((p) => p.ipa));
const focus = new Set(curriculum.focus_phonemes);

// 단어 | 철자:음소 … | 레벨 | 뜻
const TABLE = `
sat|s:s a:æ t:t|1|앉았다
mat|m:m a:æ t:t|1|매트
cat|c:k a:æ t:t|1|고양이
hat|h:h a:æ t:t|1|모자
pat|p:p a:æ t:t|1|토닥이다
map|m:m a:æ p:p|1|지도
cap|c:k a:æ p:p|1|모자(캡)
tap|t:t a:æ p:p|1|톡 두드리다
nap|n:n a:æ p:p|1|낮잠
man|m:m a:æ n:n|1|남자
can|c:k a:æ n:n|1|캔, 할 수 있다
pan|p:p a:æ n:n|1|프라이팬
bag|b:b a:æ g:g|1|가방
sit|s:s i:ɪ t:t|2|앉다
pit|p:p i:ɪ t:t|2|구덩이
tin|t:t i:ɪ n:n|2|양철
pin|p:p i:ɪ n:n|2|핀
big|b:b i:ɪ g:g|2|큰
dig|d:d i:ɪ g:g|2|파다
fin|f:f i:ɪ n:n|2|지느러미
hit|h:h i:ɪ t:t|2|치다
lip|l:l i:ɪ p:p|2|입술
rip|r:r i:ɪ p:p|2|찢다
kid|k:k i:ɪ d:d|2|아이
ship|sh:ʃ i:ɪ p:p|3|배
shin|sh:ʃ i:ɪ n:n|3|정강이
fish|f:f i:ɪ sh:ʃ|3|물고기
dish|d:d i:ɪ sh:ʃ|3|접시
wish|w:w i:ɪ sh:ʃ|3|소원
cash|c:k a:æ sh:ʃ|3|현금
mash|m:m a:æ sh:ʃ|3|으깨다
shed|sh:ʃ e:ɛ d:d|3|헛간
shut|sh:ʃ u:ʌ t:t|3|닫다
shop|sh:ʃ o:ɑ p:p|3|가게
thin|th:θ i:ɪ n:n|4|얇은
thick|th:θ i:ɪ ck:k|4|두꺼운
bath|b:b a:æ th:θ|4|목욕
math|m:m a:æ th:θ|4|수학
path|p:p a:æ th:θ|4|길
moth|m:m o:ɔ th:θ|4|나방
rat|r:r a:æ t:t|5|쥐
ran|r:r a:æ n:n|5|달렸다
red|r:r e:ɛ d:d|5|빨간
run|r:r u:ʌ n:n|5|달리다
rag|r:r a:æ g:g|5|걸레
lap|l:l a:æ p:p|5|무릎
lid|l:l i:ɪ d:d|5|뚜껑
lit|l:l i:ɪ t:t|5|불 켜진
lab|l:l a:æ b:b|5|실험실
let|l:l e:ɛ t:t|5|~하게 하다
`;

const errors = [];
const rows = TABLE.trim().split("\n").map((line, i) => {
  const [word, segs, level, meaning] = line.split("|");
  const segments = segs.split(" ").map((s) => {
    const [grapheme, phoneme] = s.split(":");
    return { grapheme, phoneme };
  });
  if (segments.map((s) => s.grapheme).join("") !== word) errors.push(`${word}: 철자 조각이 단어와 다름`);
  for (const s of segments) if (!known.has(s.phoneme)) errors.push(`${word}: 모르는 음소 ${s.phoneme}`);
  const phonemes = segments.map((s) => s.phoneme);
  return {
    id: `w${String(i + 1).padStart(3, "0")}`,
    word,
    level: Number(level),
    ipa: `/${phonemes.join("")}/`,
    segments,
    focus_phonemes: [...new Set(phonemes.filter((p) => focus.has(p)))],
    meaning_ko: meaning,
  };
});

if (new Set(rows.map((r) => r.word)).size !== rows.length) errors.push("중복 단어");
if (rows.length !== 50) errors.push(`단어 수 ${rows.length} (50이어야 함)`);
if (errors.length) {
  console.error(errors.join("\n"));
  process.exit(1);
}
writeFileSync(dataDir + "g2p_phonics_db.jsonl", rows.map((r) => JSON.stringify(r)).join("\n") + "\n");
console.log(`g2p_phonics_db.jsonl: ${rows.length}개 단어, 검증 통과`);
