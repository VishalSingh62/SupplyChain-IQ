/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        display: ["Plus Jakarta Sans", "Inter", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      colors: {
        navy: {
          950: "#060B18",
          900: "#0A1020",
          850: "#0D1526",
          800: "#111C33",
          700: "#192847",
        },
      },
      boxShadow: {
        card: "0 1px 2px rgba(2, 6, 23, 0.45), 0 10px 30px -15px rgba(2, 6, 23, 0.65)",
        glow: "0 0 24px -6px rgba(59, 130, 246, 0.35)",
      },
    },
  },
  plugins: [],
};
