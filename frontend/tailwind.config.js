/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#090b10",
          900: "#0d1118",
          850: "#111722",
          800: "#151c29",
          700: "#1d2635",
          600: "#2a3547",
        },
        accent: {
          DEFAULT: "#5b8cff",
          soft: "#8fb0ff",
          dark: "#2f5bd0",
        },
        mint: "#34d399",
        amber: "#fbbf24",
        coral: "#f87171",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      boxShadow: {
        panel: "0 1px 0 rgba(255,255,255,0.03) inset, 0 20px 50px -30px rgba(0,0,0,0.9)",
      },
    },
  },
  plugins: [],
};
