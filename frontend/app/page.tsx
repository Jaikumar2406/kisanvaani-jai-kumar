import type { Metadata } from "next";

import Landing from "./landing";

export const metadata: Metadata = {
  title: "KisanVaani — The Farmer's Voice, Answered",
  description: "A voice assistant for farmers: ask in your own language, hear a short, safe answer with its source.",
};

const FONTS =
  "https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap";

export default function Home() {
  return (
    <>
      {/* The landing page's own faces; React places these in the document head. */}
      <link rel="preconnect" href="https://fonts.googleapis.com" />
      <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
      <link rel="stylesheet" href={FONTS} precedence="default" />
      <Landing />
    </>
  );
}
