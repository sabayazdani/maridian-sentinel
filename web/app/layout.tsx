import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "FGF Sentinel",
  description: "Agentic decision layer for in-factory defect handling.",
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
