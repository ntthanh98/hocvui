const fs = require('node:fs');
const path = require('node:path');

// Quét index.html nhưng bỏ khối CSS đã biên dịch sẵn (tránh giữ lại class cũ không còn dùng).
const htmlPath = path.join(__dirname, 'index.html');
const html = fs.readFileSync(htmlPath, 'utf8')
  .replace(/<style id="tailwind-build">[\s\S]*?<\/style>/, '')
  .replace(/<script>\s*\/\*! canvas-confetti[\s\S]*?<\/script>/, '');

/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [{ raw: html, extension: 'html' }],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Segoe UI"', 'Roboto', 'Inter', '"Helvetica Neue"', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
