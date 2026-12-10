import OpenAI from "openai";
import type { z } from "zod";

let client: OpenAI | null | undefined;
function getClient(): OpenAI | null {
  if (client === undefined) {
    const apiKey = process.env.QWEN_API_KEY;
    client = apiKey
      ? new OpenAI({ apiKey, baseURL: process.env.QWEN_BASE_URL || "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", timeout: 60_000 })
      : null;
  }
  return client;
}

export const qwenEnabled = () => getClient() !== null;

function parseJson<T>(schema: z.ZodType<T>, text: string): { data?: T; error?: string } {
  const m = text.match(/\{[\s\S]*\}/);
  if (!m) return { error: "JSON 객체가 없음" };
  try {
    const r = schema.safeParse(JSON.parse(m[0]));
    return r.success ? { data: r.data } : { error: r.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; ") };
  } catch {
    return { error: "JSON 파싱 실패" };
  }
}

/** qwen-plus 등 텍스트 모델에서 스키마에 맞는 JSON 하나를 받는다. 키가 없거나 2번 다 실패하면 null. */
export async function chatJson<T>(schema: z.ZodType<T>, system: string, user: string): Promise<T | null> {
  const c = getClient();
  if (!c) return null;
  let prompt = user;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const r = await c.chat.completions.create({
        model: process.env.QWEN_TEXT_MODEL || "qwen-plus",
        messages: [
          { role: "system", content: system },
          { role: "user", content: prompt },
        ],
        response_format: { type: "json_object" },
        temperature: attempt === 0 ? 0.2 : 0.5,
        // @ts-expect-error DashScope 전용 파라미터
        enable_thinking: false,
      });
      const { data, error } = parseJson(schema, r.choices[0]?.message.content ?? "");
      if (data) return data;
      prompt = `${user}\n\n이전 답이 스키마에 맞지 않았어요(${error}). 지정한 JSON 형식으로만 다시 답하세요.`;
    } catch (e) {
      console.warn("[qwen] text 호출 실패:", (e as Error).message);
      return null;
    }
  }
  return null;
}

/** Qwen-Omni 계열에 wav 오디오를 보내 JSON을 받는다. compatible-mode의 Omni는 스트리밍만 지원한다. */
export async function audioJson<T>(schema: z.ZodType<T>, wavBase64: string, prompt: string): Promise<T | null> {
  const c = getClient();
  if (!c) return null;
  try {
    const stream = await c.chat.completions.create({
      model: process.env.QWEN_AUDIO_MODEL || "qwen3.8-omni-flash",
      messages: [
        {
          role: "user",
          content: [
            { type: "input_audio", input_audio: { data: `data:;base64,${wavBase64}`, format: "wav" } },
            { type: "text", text: prompt },
          ],
        },
      ],
      modalities: ["text"],
      stream: true,
    });
    let text = "";
    for await (const chunk of stream) text += chunk.choices[0]?.delta?.content ?? "";
    const { data, error } = parseJson(schema, text);
    if (!data) console.warn("[qwen] audio 응답이 스키마와 다름:", error);
    return data ?? null;
  } catch (e) {
    console.warn("[qwen] audio 호출 실패:", (e as Error).message);
    return null;
  }
}
