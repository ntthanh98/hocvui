# ⭐ Bé Học Nhân Chia — Ứng Dụng Học Toán Tiểu Học

Ứng dụng web tương tác giúp học sinh tiểu học **học thuộc bảng nhân, bảng chia (2–9)**, luyện **cộng trừ 3 chữ số đặt tính thẳng hàng**, làm **bài kiểm tra vượt ải** và **nuôi thú cưng ảo** để tạo động lực học mỗi ngày.

Chạy trực tiếp trên trình duyệt — **không cần cài đặt, không cần backend, không cần tài khoản**.

## ✨ Tính năng chính

- **Màn hình chào mừng & cá nhân hóa:** Nhập tên bé một lần, ứng dụng tự nhớ tên để chào hỏi, khen thưởng và hiển thị tiến độ riêng.
- **Khóa lộ trình từng bảng (2–9):**
  - Mặc định mở **Bảng nhân 2**. Bé làm bài kiểm tra 10 câu đạt từ **8/10 (80%)** để tự động mở khóa bảng tiếp theo.
  - Hỗ trợ **2 lộ trình** (chọn trong mục **Tiến độ**):
    1. *Tuần tự:* Nhân 2 → 9, sau đó Chia 2 → 9.
    2. *Theo cặp Nhân ↔ Chia:* Nhân 2 → Chia 2 → Nhân 3 → Chia 3…
- **Học trực quan & mẹo ghi nhớ:**
  - Chế độ **Che đáp án** để bé tự nhẩm rồi chạm từng dòng kiểm tra.
  - **Đọc thành tiếng tiếng Việt** cho từng phép tính (`speechSynthesis`).
  - **Mẹo nhớ nhanh** riêng cho từng bảng (Nhân 2–9 & Chia 2–9).
- **Cộng & Trừ 3 chữ số (`+/-`):**
  - Hiển thị kiểu **đặt tính thẳng hàng** (trăm / chục / đơn vị).
  - Chọn được phép Cộng, Trừ, hoặc Cả hai; độ khó **Không nhớ / Có nhớ / Trộn lẫn**.
- **Bài kiểm tra thông minh:**
  - Tự động lưu lịch sử trên thiết bị (`localStorage`), thống kê tỷ lệ đúng và gắn sao từng bảng.
  - **Ôn tập thông minh:** ghi nhận các phép tính bé hay nhầm (`wrongPool`) và ưu tiên trộn lại trong các bài kiểm tra sau.
  - Hỗ trợ **nút micro đọc đáp án** tiếng Việt (Web Speech API) cùng 4 đáp án chọn nhanh (phím `1–4` và `Enter`).
- **Hướng dẫn & Cách dạy bé:** Nút `?` ở thanh đầu trang gồm cả hướng dẫn sử dụng lẫn gợi ý phương pháp đồng hành cùng bé cho phụ huynh/ông bà.
- **Nhận & nuôi thú cưng:** Chọn 1 trong 3 bạn (*Gấu Bông, Cáo Cam, Thỏ Trắng*) biết tự đi dạo, đói bụng, đi ngủ (phòng tự đổi sang nền đêm), mua đồ đạc trang trí, tiến hóa 4 cấp và chạy sang cổ vũ bé khi làm bài kiểm tra.

## 🚀 Cách sử dụng / Đưa lên GitHub Pages

### Chạy ngay trên máy
Tải mã nguồn về và mở trực tiếp file `index.html` bằng trình duyệt (**Google Chrome** hoặc **Microsoft Edge** để hỗ trợ tốt nhất giọng đọc và micro).

### Triển khai miễn phí bằng GitHub Pages
1. Tạo repository mới trên GitHub và đẩy toàn bộ các file trong thư mục này lên nhánh `main`.
2. Vào **Settings → Pages**.
3. Tại mục **Build and deployment**, chọn **Source: GitHub Actions** (file `.github/workflows/deploy-pages.yml` đã cấu hình sẵn) hoặc **Deploy from a branch → `main` / `(root)`**.
4. Chờ khoảng 1 phút để nhận đường dẫn web `https://<ten-tai-khoan>.github.io/<ten-repo>/`.

## 🎙️ Lưu ý về tính năng đọc đáp án bằng giọng nói

- Sử dụng **Web Speech API** có sẵn trên trình duyệt (`lang = 'vi-VN'`).
- Hoạt động ổn định nhất trên **Chrome** hoặc **Edge** (cần kết nối Internet và bấm **Cho phép (Allow)** quyền micro).
- Khi chạy ở môi trường chặn micro hoặc trên trình duyệt chưa hỗ trợ, bé vẫn sử dụng **4 nút đáp án lớn** và nút **loa đọc câu hỏi** bình thường.

## ⚙️ Cấu hình mở khóa thú cưng

Trong `index.html`, biến `PET_UNLOCK_STARS` mặc định là **`10`** — bé cần tích lũy đủ 10 sao để mở khóa khu vườn thú cưng. Khi muốn thử nghiệm nhanh mà không cần học, bạn có thể đổi tạm thành **`0`**:

```js
const PET_UNLOCK_STARS = 0; // thử nghiệm: mở khóa thú cưng ngay
```

## 📁 Cấu trúc thư mục

```text
hocvui/
├── index.html                        # Toàn bộ ứng dụng (HTML + CSS Tailwind & canvas-confetti nhúng sẵn + JS)
├── README.md                         # Tài liệu hướng dẫn sử dụng & triển khai
├── CONTRIBUTING.md                   # Hướng dẫn đóng góp & mở rộng tính năng
├── CHANGELOG.md                      # Lịch sử phiên bản
├── LICENSE                           # Giấy phép MIT
├── package.json                      # Lệnh build lại CSS Tailwind (không bắt buộc để chạy app)
├── package-lock.json                 # Khóa phiên bản Tailwind cho build CSS
├── tailwind.config.js                # Cấu hình Tailwind CSS (quét class trong index.html)
├── src/
│   └── tailwind.css                  # Nguồn CSS Tailwind (@tailwind base / components / utilities)
├── scripts/
│   └── inline-css.mjs                # Nhúng CSS đã build vào index.html
├── tests/
│   └── test_hocvui.py                # Bộ kiểm thử E2E bằng Playwright
├── .gitignore                        # Bỏ qua file tạm hệ thống / IDE / build
└── .github/
    └── workflows/
        └── deploy-pages.yml          # Tự động deploy lên GitHub Pages
```

## 🧪 Kiểm thử

Ứng dụng có bộ kiểm thử end-to-end (Playwright) bao phủ màn hình chào mừng, học bảng, khóa/mở lộ trình, quiz, micro, cộng trừ 3 chữ số, thú cưng, đặt lại dữ liệu và accessibility. Cần **Python 3.10+**, **Node.js 18+** (để kiểm tra cú pháp JavaScript tĩnh) và Playwright:

```bash
pip install playwright
python -m playwright install chromium
python tests/test_hocvui.py
```

Khi sửa/thêm class Tailwind trong `index.html`, hãy biên dịch lại CSS nhúng sẵn (không dùng CDN, cần Node.js 18+):

```bash
npm install
npm run build:css
```

## 🛠️ Công nghệ sử dụng

- HTML5, CSS3 & Vanilla JavaScript (1 file độc lập `index.html`, chạy được khi không có mạng)
- [Tailwind CSS 3.4.17](https://tailwindcss.com/) (biên dịch sẵn và nhúng trong `index.html`, không phụ thuộc CDN)
- [canvas-confetti 1.9.3](https://github.com/catdad/canvas-confetti) (nhúng sẵn, giấy phép ISC)
- Web Audio API, Web Speech API (`speechSynthesis` & `SpeechRecognition`) và `localStorage`

## 🗺️ Lộ trình nâng cấp tiếp theo

- [ ] Nâng cấp phần **Cộng, Trừ, Nhân, Chia 4 chữ số** (chế độ Nâng cao).
- [ ] Thay thế SVG thú cưng bằng bộ hình từ các repo mã nguồn mở như [microsoft/fluentui-emoji](https://github.com/microsoft/fluentui-emoji) hoặc [hfg-gmuend/openmoji](https://github.com/hfg-gmuend/openmoji).
- [ ] Xuất báo cáo tiến độ học tập cho phụ huynh.

## 📄 Giấy phép

Dự án phát hành theo giấy phép **MIT** — xem chi tiết tại file [LICENSE](LICENSE).
