/**
 * Colours are CSS variables defined in src/index.css, with one value per theme. Components use the
 * normal classes (bg-white, text-slate-700…) and support dark mode without `dark:` variants.
 * A new shade must be added here and to both themes.
 */
const shades = (name, list) =>
  Object.fromEntries(list.map((shade) => [shade, `rgb(var(--${name}-${shade}) / <alpha-value>)`]));

// Links, icons and borders need a lighter blue on dark backgrounds than filled buttons do.
const brandInk = {
  ...shades('brand', [50, 100, 500]),
  600: 'rgb(var(--brand-ink-600) / <alpha-value>)',
  700: 'rgb(var(--brand-ink-700) / <alpha-value>)',
};

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        slate: shades('slate', [50, 100, 200, 300, 400, 500, 600, 700, 800, 900]),
        green: shades('green', [50, 100, 200, 700, 800]),
        amber: shades('amber', [50, 800]),
        red: shades('red', [50, 200, 500, 600, 700, 800]),
        brand: { ...shades('brand', [50, 100, 500]), 600: '#2853db', 700: '#2143b0' },
      },
      // `bg-white` is the surface of cards and controls; `text-white` stays white.
      backgroundColor: { white: 'rgb(var(--surface) / <alpha-value>)' },
      textColor: { brand: brandInk },
      borderColor: { brand: brandInk },
    },
  },
  plugins: [],
};
