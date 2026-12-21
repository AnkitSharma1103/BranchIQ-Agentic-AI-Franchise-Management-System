export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        primary: '#0D9488', secondary: '#14B8A6', navy: '#0B1B3A',
        canvas: '#F4F7FA', ink: '#0B1B3A', muted: '#64748B', line: '#E2E8F0',
        success: '#16A34A', warning: '#F59E0B', danger: '#EF4444',
      },
      fontFamily: { sans: ['Inter', 'system-ui', 'sans-serif'] },
      boxShadow: { card: '0 1px 2px rgba(11,27,58,.04), 0 4px 16px rgba(11,27,58,.05)' },
    },
  },
  plugins: [],
}
