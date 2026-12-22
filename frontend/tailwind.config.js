/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        sand: {
          50: '#fbf7f0',
          100: '#f4efe6',
          200: '#e7d8c1',
          800: '#3f2e1f',
          900: '#2a1d13',
        },
        clay: {
          600: '#b45309',
          700: '#9a3412',
        },
      },
    },
  },
  plugins: [],
}
