import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "소리 도트 파닉스",
  description: "발음기호와 사운드 도트로 배우는 영어 파닉스",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-white text-slate-900 antialiased">{children}</body>
    </html>
  );
}
