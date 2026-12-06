import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "NEXUS AI | Incident intelligence",
  description:
    "AI DevOps platform: incidents, RAG over runbooks, ML severity prediction and observability.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
