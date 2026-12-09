/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#020617",
          900: "#0a1a33",
          800: "#111827",
        },
      },
      fontFamily: {
        sans: ["Roboto", "Open Sans", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
