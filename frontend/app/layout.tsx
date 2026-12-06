import type { Metadata } from "next";
import "./globals.css";
import "./suite.css";

// One Noto face per script (P38), loaded by the browser. They used to be
// self-hosted through next/font, but its build-time download failed now and
// then, which broke `docker compose build` on a fresh clone. Without internet the
// system fonts (Nirmala UI, Segoe UI, Roboto) still carry every script.
const FONTS =
  "https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;600&family=Noto+Sans+Devanagari:wght@400;600" +
  "&family=Noto+Sans+Telugu:wght@400;600&family=Noto+Sans+Tamil:wght@400;600&display=swap";

export const metadata: Metadata = {
  title: "KisanVaani",
  description: "Ask about prices, orders, loans, schemes and your crops, in your language.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link rel="stylesheet" href={FONTS} />
      </head>
      <body>{children}</body>
    </html>
  );
}
