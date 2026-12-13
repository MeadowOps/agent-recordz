import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AgentRecordz — Loom for AI Agents",
  description:
    "Record, replay, and share AI agent browser sessions with a Loom-style visual player.",
  openGraph: {
    title: "AgentRecordz",
    description: "Loom for AI Agents — visual replays of your AI agent sessions.",
    siteName: "AgentRecordz",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-al-bg text-al-text antialiased min-h-screen">
        {children}
      </body>
    </html>
  );
}
