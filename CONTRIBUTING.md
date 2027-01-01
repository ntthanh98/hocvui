# Hướng dẫn đóng góp (Contributing)

Cảm ơn bạn đã quan tâm và muốn cải thiện **Bé Học Nhân Chia**!

## Cách gửi đóng góp

1. **Fork** repository này về tài khoản GitHub của bạn.
2. Tạo nhánh mới cho tính năng hoặc bản sửa lỗi:
   ```bash
   git checkout -b feat/ten-tinh-nang
   ```
3. Chỉnh sửa trực tiếp trong file `index.html` và kiểm tra kỹ trên trình duyệt (đặc biệt trên cả màn hình điện thoại và máy tính).
4. Commit thay đổi rõ ràng rồi đẩy lên nhánh của bạn:
   ```bash
   git commit -m "feat: mô tả ngắn gọn thay đổi"
   git push origin feat/ten-tinh-nang
   ```
5. Mở một **Pull Request** mô tả những gì đã sửa/thêm và cách kiểm thử.

## Quy ước nhỏ

- Giữ giao diện **đơn giản, chữ to, thân thiện với trẻ tiểu học**.
- Không dùng `alert()`, `confirm()` hoặc `prompt()` — luôn dùng hộp thoại ngay trong trang.
- Mọi dữ liệu lưu trữ dùng `localStorage` phải bọc trong `try/catch` và kiểm tra dữ liệu đầu vào.
- Không thêm lại `<script>`/`<link>` trỏ ra CDN: ứng dụng phải chạy được khi không có mạng.

## Kiểm thử & build CSS

Chạy bộ kiểm thử end-to-end trước khi gửi Pull Request (cần Python 3.10+ và Node.js 18+ để kiểm tra cú pháp JS tĩnh):

```bash
pip install playwright
python -m playwright install chromium
python tests/test_hocvui.py
```

Khi thêm/đổi class Tailwind trong `index.html`, biên dịch lại CSS đã nhúng sẵn:

```bash
npm install
npm run build:css
```
