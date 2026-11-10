/** @type {import('tailwindcss').Config} */

export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,vue}"],
  theme: {
    container: {
      center: true,
    },
    extend: {
      colors: {
        // 矿脉背景
        ink: {
          900: '#0E0F0C',
          800: '#1A1C18',
          700: '#232520',
          600: '#33352E',
        },
        // 羊皮纸前景
        parchment: {
          DEFAULT: '#E8E4D8',
          dim: '#9A968A',
          faint: '#7A776C',
        },
        // 矿物强调色
        malachite: '#3D8B6E',
        hematite: '#B0473A',
        chalcopyrite: '#C9A24B',
        amethyst: '#7A5A8E',
      },
      fontFamily: {
        display: ['"Cormorant Garamond Variable"', 'serif'],
        sans: ['"Manrope Variable"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono Variable"', 'monospace'],
      },
      letterSpacing: {
        'wider-2': '0.18em',
      },
      keyframes: {
        'spin-slow': {
          '0%': { transform: 'rotate(0deg)' },
          '100%': { transform: 'rotate(360deg)' },
        },
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'shimmer': {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        'grow-up': {
          '0%': { transform: 'scaleY(0)', opacity: '0' },
          '100%': { transform: 'scaleY(1)', opacity: '1' },
        },
      },
      animation: {
        'spin-slow': 'spin-slow 60s linear infinite',
        'fade-up': 'fade-up 0.5s ease-out both',
        'shimmer': 'shimmer 2s linear infinite',
        'grow-up': 'grow-up 0.8s cubic-bezier(0.34, 1.56, 0.64, 1) both',
      },
    },
  },
  plugins: [],
};
