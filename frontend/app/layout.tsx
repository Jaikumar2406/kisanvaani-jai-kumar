import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "KisanVaani",
  description: "Ask about crop prices and your orders, in your language.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
