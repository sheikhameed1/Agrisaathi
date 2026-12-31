/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        cream: {
          50: "#FCFAF5",
          100: "#F7F3EA",
          200: "#EDE7D9",
        },
        soil: {
          50: "#FAF7F0",
          100: "#EFEAE0",
          200: "#E3DCD0",
          700: "#54493C",
          800: "#372F26",
          900: "#1F241C",
        },
        leaf: {
          50: "#EEF6EF",
          100: "#D9ECDC",
          500: "#248042",
          600: "#1C6B37",
          700: "#16572C",
          800: "#124523",
        },
        saffron: {
          50: "#FFF4EC",
          100: "#FFE3CE",
          200: "#FBC7A0",
          500: "#EE7422",
          600: "#DC6014",
          700: "#B84C0C",
        },
        harvest: {
          50: "#FFF6EA",
          100: "#FFE6C6",
          600: "#C86414",
          700: "#9E4B0B",
        },
      },
      fontFamily: {
        sans: ["'Noto Sans Devanagari'", "'Inter'", "system-ui", "sans-serif"],
      },
      boxShadow: {
        soft: "0 2px 14px rgba(31, 36, 28, 0.06)",
        card: "0 6px 24px rgba(31, 36, 28, 0.07)",
        orangeGlow: "0 0 0 10px rgba(238, 116, 34, 0.16), 0 8px 20px rgba(220, 96, 20, 0.30)",
      },
    },
  },
  plugins: [],
};
