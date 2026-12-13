/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // AgentRecordz dark theme palette
        "al-bg":        "#0f0f13",
        "al-surface":   "#1a1a24",
        "al-border":    "#2a2a3a",
        "al-accent":    "#7c6df0",
        "al-accent-dim":"#4a3fa0",
        "al-text":      "#e8e8f0",
        "al-muted":     "#888898",
        "al-success":   "#4ade80",
        "al-warning":   "#facc15",
        "al-error":     "#f87171",
      },
      animation: {
        "cursor-pulse": "cursorPulse 1.2s ease-out infinite",
        "fade-in":      "fadeIn 0.2s ease-out",
        "slide-in":     "slideIn 0.25s ease-out",
      },
      keyframes: {
        cursorPulse: {
          "0%":   { transform: "translate(-50%, -50%) scale(1)",   opacity: "1" },
          "70%":  { transform: "translate(-50%, -50%) scale(1.8)", opacity: "0.3" },
          "100%": { transform: "translate(-50%, -50%) scale(2.2)", opacity: "0" },
        },
        fadeIn:  { from: { opacity: "0" }, to: { opacity: "1" } },
        slideIn: { from: { transform: "translateX(16px)", opacity: "0" }, to: { transform: "translateX(0)", opacity: "1" } },
      },
      fontFamily: {
        sans: ["-apple-system", "BlinkMacSystemFont", '"Segoe UI"', "Roboto", "sans-serif"],
        mono: ['"JetBrains Mono"', '"Fira Code"', "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
