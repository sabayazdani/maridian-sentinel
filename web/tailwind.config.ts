import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Placeholder tokens — Matin will fill these from the mockups in E5-T1
        bg: "#f5f1ea",
        card: "#ffffff",
        ink: "#1a1a1a",
        muted: "#6b6b6b",
        accent: "#c2410c",
      },
      fontFamily: {
        // Placeholder — Matin wires real Google Fonts in E5-T1
        sans: ["system-ui", "sans-serif"],
        mono: ["ui-monospace", "monospace"],
        display: ["Georgia", "serif"],
      },
    },
  },
  plugins: [],
};

export default config;
