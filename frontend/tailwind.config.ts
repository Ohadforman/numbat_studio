import type { Config } from "tailwindcss";

export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["IBM Plex Sans", "Avenir Next", "Segoe UI", "sans-serif"],
        display: ["Sora", "IBM Plex Sans", "sans-serif"],
        mono: ["IBM Plex Mono", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        glow: "0 20px 80px rgba(15, 23, 42, 0.32)",
        insetSoft: "inset 0 1px 0 rgba(255,255,255,0.1)",
      },
      colors: {
        accent: {
          50: "#eff8ff",
          100: "#dbefff",
          300: "#7fd1ff",
          500: "#28b4ff",
          700: "#0b6bd3",
        },
      },
      animation: {
        float: "float 7s ease-in-out infinite",
        pulsegrid: "pulsegrid 12s ease-in-out infinite",
      },
      keyframes: {
        float: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-10px)" },
        },
        pulsegrid: {
          "0%, 100%": { opacity: "0.35" },
          "50%": { opacity: "0.6" },
        },
      },
    },
  },
  plugins: [],
} satisfies Config;
