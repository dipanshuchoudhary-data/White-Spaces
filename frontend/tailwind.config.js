/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#FAF9F6",
        surface: "#FFFFFF",
        ink: {
          DEFAULT: "#0F172A",
          secondary: "#475569",
          muted: "#94A3B8",
        },
        hairline: "#E2E8F0",
        emerald: {
          accent: "#047857",
          soft: "#ECFDF5",
        },
        amber: {
          accent: "#B45309",
          soft: "#FFFBEB",
        },
        crimson: {
          accent: "#BE123C",
          soft: "#FFF1F2",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(15, 23, 42, 0.04)",
        drawer: "-8px 0 32px rgba(15, 23, 42, 0.08)",
      },
    },
  },
  plugins: [],
};
