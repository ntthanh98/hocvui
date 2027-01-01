// Nhúng CSS Tailwind đã biên dịch (build/tailwind.css) vào index.html
// để ứng dụng vẫn là 1 file duy nhất, chạy được khi không có mạng.
// Cách dùng: npm run build:css
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const cssPath = join(root, 'build', 'tailwind.css');
const htmlPath = join(root, 'index.html');
const START = '/* @tailwind-inline:start */';
const END = '/* @tailwind-inline:end */';

if (!existsSync(cssPath)) {
  console.error('Chưa có build/tailwind.css — hãy chạy tailwindcss trước (npm run build:css).');
  process.exit(1);
}

const css = readFileSync(cssPath, 'utf8').trim();
const html = readFileSync(htmlPath, 'utf8');
const startIdx = html.indexOf(START);
const endIdx = html.indexOf(END);
if (startIdx === -1 || endIdx === -1 || endIdx < startIdx) {
  console.error('Không tìm thấy marker @tailwind-inline:start / @tailwind-inline:end trong index.html');
  process.exit(1);
}
if (css.includes('</style')) {
  console.error('CSS chứa chuỗi </style nên không thể nhúng trực tiếp.');
  process.exit(1);
}

const next = html.slice(0, startIdx + START.length) + '\n' + css + '\n' + html.slice(endIdx);
writeFileSync(htmlPath, next, 'utf8');
console.log(`Đã nhúng ${css.length} ký tự CSS vào index.html`);
