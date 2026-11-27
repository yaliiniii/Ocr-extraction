/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          yellow: '#FACC15',
          golden: '#EAB308',
          bg: '#FFFBEB',
          white: '#FFFFFF',
          text: '#1F2937',
          muted: '#6B7280',
          border: '#FDE68A',
          success: '#16A34A',
          error: '#DC2626',
        }
      }
    },
  },
  plugins: [],
}
