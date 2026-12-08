/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        plum: {
          950: '#17111D',
          900: '#21152B',
          850: '#261D2D',
          800: '#31233B',
          700: '#493155',
          600: '#5E3B65',
          500: '#704477',
          400: '#94679B',
          300: '#B895BD',
          200: '#DEC9E1',
        },
        champagne: {
          50: '#FBF7F0',
          100: '#F5EBD9',
          200: '#EBD6B4',
          300: '#E0BE8B',
          400: '#D6AE72',
          500: '#C4944E',
          600: '#A37738',
        },
        ivory: {
          50: '#FFFFFF',
          100: '#F6F0E8',
          200: '#ECE2D4',
          300: '#DDD0BE',
        },
        ink: {
          900: '#29212D',
          700: '#493E4F',
          500: '#817887',
          400: '#A199A7',
        },
        status: {
          success: '#397C60',
          error: '#C65B65',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['Plus Jakarta Sans', 'Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 3px rgba(33, 21, 43, 0.06), 0 8px 24px -12px rgba(33, 21, 43, 0.08)',
        'card-dark': '0 4px 20px -6px rgba(10, 6, 14, 0.55)',
        elevated: '0 12px 32px -12px rgba(33, 21, 43, 0.16)',
      },
    },
  },
  plugins: [],
};
