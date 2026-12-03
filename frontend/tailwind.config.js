/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    "./index.html",
    "./src/**/*.{vue,js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        app: {
          canvas: 'var(--app-canvas)',
          card: 'var(--app-card)',
          cardSubtle: 'var(--app-card-subtle)',
          text: 'var(--app-text)',
          muted: 'var(--app-muted)',
          hint: 'var(--app-hint)',
          border: 'var(--app-border)',
          accent: '#2563eb',
          accentLight: '#3b82f6',
          danger: '#ef4444',
          warning: '#f59e0b',
          success: '#10b981',
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', 'sans-serif'],
        mono: ['"SF Mono"', 'Menlo', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
};
