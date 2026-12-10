import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { AutoRagCliResponse, AutoRagHttpResponse, type Passage } from "@/lib/schemas";
import { guideSections, loadWords } from "@/lib/data";

export type RetrievalSource = "autorag-http" | "autorag-cli" | "mock";
export type Retrieval = { passages: Passage[]; source: RetrievalSource };

export interface Retriever {
  retrieve(query: string, topK: number): Promise<Passage[]>;
}

// AutoRAG API 서버 (autorag run_api): POST /v1/retrieve
const httpRetriever: Retriever = {
  async retrieve(query, topK) {
    const base = process.env.AUTORAG_API_URL!.replace(/\/$/, "");
    const res = await fetch(`${base}/v1/retrieve`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(process.env.AUTORAG_API_KEY ? { Authorization: `Bearer ${process.env.AUTORAG_API_KEY}` } : {}),
      },
      body: JSON.stringify({ query, top_k: topK }),
      signal: AbortSignal.timeout(15_000),
    });
    if (!res.ok) throw new Error(`AutoRAG HTTP ${res.status}`);
    const data = AutoRagHttpResponse.parse(await res.json());
    return data.passages.map((p) => ({ content: p.content, source: p.doc_id ?? "autorag", score: p.score }));
  },
};

// `autorag lite retrieve <q> --top-k k --json` (jochana/retrieve.py 와 같은 방식)
const cliRetriever: Retriever = {
  async retrieve(query, topK) {
    const { stdout } = await promisify(execFile)("autorag", ["lite", "retrieve", query, "--top-k", String(topK), "--json"], {
      cwd: process.env.AUTORAG_WORKSPACE || process.cwd(),
      timeout: 60_000,
    });
    const data = AutoRagCliResponse.parse(JSON.parse(stdout));
    return data.results.map((r) => ({ content: r.content, source: r.source ?? "autorag", score: r.score }));
  },
};

// 로컬 테스트용: 가이드 섹션과 단어 줄에서 검색어 토큰이 몇 번 나오는지로 점수를 매긴다
export const mockRetriever: Retriever = {
  async retrieve(query, topK) {
    const docs: Passage[] = [
      ...guideSections().map((g) => ({ content: g.text, source: "korean_ipa_guide.md" })),
      ...loadWords().map((w) => ({ content: JSON.stringify(w), source: "g2p_phonics_db.jsonl" })),
    ];
    const tokens = query.toLowerCase().split(/\s+/).filter(Boolean);
    return docs
      .map((d) => ({ ...d, score: tokens.reduce((n, t) => n + d.content.toLowerCase().split(t).length - 1, 0) }))
      .filter((d) => d.score > 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, topK);
  },
};

function mode(): RetrievalSource {
  const m = process.env.AUTORAG_MODE;
  if (m === "http") return "autorag-http";
  if (m === "cli") return "autorag-cli";
  if (m === "mock") return "mock";
  return process.env.AUTORAG_API_URL ? "autorag-http" : "mock";
}

export async function retrieve(query: string, topK = 6): Promise<Retrieval> {
  const source = mode();
  if (source !== "mock") {
    try {
      const r = source === "autorag-http" ? httpRetriever : cliRetriever;
      return { passages: await r.retrieve(query, topK), source };
    } catch (e) {
      console.warn(`[autorag] ${source} 실패, mock으로 대체:`, (e as Error).message);
    }
  }
  return { passages: await mockRetriever.retrieve(query, topK), source: "mock" };
}
