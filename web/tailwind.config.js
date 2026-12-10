/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        lantern: {
          50: '#fffbeb',
          100: '#fef3c7',
          200: '#fde68a',
          300: '#fcd34d',
          400: '#fbbf24',
          500: '#f59e0b',
          600: '#d97706',
          700: '#b45309',
          800: '#92400e',
          900: '#78350f',
        },
        casefile: {
          50: '#f8f7f4',
          100: '#efede7',
          200: '#ddd9ce',
          300: '#c7c0b0',
          400: '#a89f8c',
          500: '#8d836f',
          600: '#716857',
          700: '#5a5245',
          800: '#494339',
          900: '#1c1917',
        },
        ink: {
          DEFAULT: '#18181b',
          muted: '#52525b',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        serif: ['Georgia', 'Cambria', 'serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
}
