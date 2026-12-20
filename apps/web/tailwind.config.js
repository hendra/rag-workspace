/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ['class'],
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: '#0f766e', foreground: '#ffffff', muted: '#ccfbf1' },
      },
    },
  },
  plugins: [],
}
