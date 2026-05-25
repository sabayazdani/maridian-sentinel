import type { Config } from "tailwindcss";

// Design tokens mirror :root in docs/fgf-sentinel-briefing.html (lines 12-46).
// Change one, change both — the briefing is the visual source of truth.
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#f5f5f3",
        "bg-subtle": "#ebeae4",
        card: "#ffffff",
        ink: "#1a1a18",
        muted: "#5f5e5a",
        "muted-soft": "#888780",
        "muted-softer": "#b4b2a9",
        line: "rgba(0,0,0,0.08)",
        "line-strong": "rgba(0,0,0,0.16)",
        rule: "rgba(0,0,0,0.12)",
        accent: {
          DEFAULT: "#8b3a1a",
          soft: "#f3e7df",
        },
        blue: { 50: "#e6f1fb", 300: "#85b7eb", 700: "#0c447c" },
        green: { 50: "#eaf3de", 300: "#97c459", 700: "#27500a" },
        amber: { 50: "#faeeda", 300: "#ef9f27", 700: "#633806" },
        red: { 50: "#fcebeb", 300: "#f09595", 700: "#a32d2d" },
      },
      fontFamily: {
        // Geist + Geist Mono come from the `geist` package (Vercel) and expose
        // --font-geist-sans / --font-geist-mono. Fraunces is loaded via
        // next/font/google in app/layout.tsx and exposes --font-display.
        sans: [
          "var(--font-geist-sans)",
          "-apple-system",
          "BlinkMacSystemFont",
          "sans-serif",
        ],
        display: [
          "var(--font-display)",
          "Georgia",
          "Times New Roman",
          "serif",
        ],
        mono: [
          "var(--font-geist-mono)",
          "SF Mono",
          "ui-monospace",
          "monospace",
        ],
      },
    },
  },
  plugins: [],
};

export default config;
