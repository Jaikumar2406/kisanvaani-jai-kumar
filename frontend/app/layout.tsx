import type { Metadata } from "next";
import { Noto_Sans, Noto_Sans_Devanagari, Noto_Sans_Tamil, Noto_Sans_Telugu } from "next/font/google";
import "./globals.css";

// One Noto face per script (P38), self-hosted by Next at build time.
const latin = Noto_Sans({ subsets: ["latin"], weight: ["400", "600"], variable: "--font-latin", display: "swap" });
const devanagari = Noto_Sans_Devanagari({
  subsets: ["devanagari"],
  weight: ["400", "600"],
  variable: "--font-devanagari",
  display: "swap",
});
const telugu = Noto_Sans_Telugu({ subsets: ["telugu"], weight: ["400", "600"], variable: "--font-telugu", display: "swap" });
const tamil = Noto_Sans_Tamil({ subsets: ["tamil"], weight: ["400", "600"], variable: "--font-tamil", display: "swap" });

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
    <html lang="en" className={`${latin.variable} ${devanagari.variable} ${telugu.variable} ${tamil.variable}`}>
      <body>{children}</body>
    </html>
  );
}
