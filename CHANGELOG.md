# Lịch sử phiên bản (Changelog)

## [1.0.1] - 2027-01-01
### Đã sửa
- **Chạy offline, không phụ thuộc CDN:** biên dịch sẵn Tailwind CSS 3.4.17 và nhúng canvas-confetti 1.9.3 vào `index.html`; giao diện và pháo giấy hoạt động khi không có mạng.
- **Khóa/mở bảng đúng lộ trình:**
  - Quiz "Cả hai" chỉ sinh câu hỏi từ những bảng đã mở khóa theo từng phép (không còn câu chia khi bảng chia còn khóa).
  - Nút "Kiểm tra bảng trước" ở thẻ bảng khóa chỉ dẫn tới bảng kế tiếp hợp lệ đang mở, không còn đi tắt qua chuỗi khóa.
  - Bảng đã vượt qua luôn được giữ mở khi đổi lộ trình (Tuần tự ↔ Theo cặp); phần chọn bảng của quiz được làm mới ngay.
  - Báo lỗi chọn bảng không còn xóa mất các bảng bé đã chọn; thông báo lỗi cũ tự ẩn khi lựa chọn hợp lệ.
  - Gợi ý khi chưa mở khóa bảng chia lấy đúng bảng cần kiểm tra theo lộ trình hiện tại (ví dụ Tuần tự: Bảng nhân 9); khi bảng chia đã mở mà bé bỏ chọn hết thì báo chọn bảng thay vì báo "chưa mở khóa".
  - Thông báo kết quả không còn báo "đã mở khóa" cho bảng đã mở trước đó.
  - Bài "Ôn lại câu bé hay sai" chỉ lấy câu thuộc bảng đã mở khóa, không đưa câu của bảng còn khóa; số câu trên nút khớp với số câu thực tế.
- **Nhận dạng giọng nói:** hiểu đúng câu trả lời dạng số 0–999, phép tính đọc bằng lời có "bằng/là" (ví dụ "bảy nhân tám bằng năm mươi sáu" → 56, "mười hai chia ba là bốn" → 4), hoặc đọc liền đáp án số (ví dụ "bảy nhân tám 56", "7 x 9 63"), kể cả khi chỉ đọc đáp án kèm từ đệm ("70 xong" — chữ "xong" không bị nhầm là phép nhân); nếu bé mới đọc phép tính mà chưa đọc đáp án ("bảy nhân tám", "7 x 8") thì nhắc đọc lại thay vì chấm sai.
- **Thú cưng:**
  - Thống nhất tốc độ hồi sức khi ngủ (60 năng lượng/phút, có giường 90/phút) dù đang mở tab hay đóng tab; chỉ tính khi ở tab Thú cưng.
  - Mọi thao tác cho ăn / chơi / đi ngủ đều tính bù thời gian đã trôi qua trước khi thay đổi chỉ số, không mất hao hụt hay hồi sức khi tab bị treo lâu.
  - `PET_UNLOCK_STARS` mặc định trở lại **10** như thiết kế.
  - Sửa emoji đèn ngủ trong phòng và cửa hàng.
- **Đặt lại dữ liệu:** đồng bộ lại toàn bộ trạng thái giao diện (quiz, cộng trừ, bộ lọc bảng, chế độ che đáp án, tab tiến độ, màn hình thú cưng); dừng micro và bộ đếm thú cưng.
- **Giao diện & accessibility:**
  - Nút "Ôn lại N câu bé hay sai" hiển thị đúng số câu thực tế sẽ làm theo số câu đã chọn.
  - Hàng sao đánh giá hiển thị đủ 3 ô (★/☆).
  - Hộp thoại có `role="dialog"`, `aria-modal`, đóng bằng `Esc`, giữ focus bên trong và trả focus về nút mở (kể cả trên Safari/iOS không tự focus nút khi bấm); bổ sung `aria-label` cho nút biểu tượng, `aria-pressed` cho nút âm thanh.
  - Thêm `meta description`, favicon và phím tắt bài học không chạy khi hộp thoại đang mở.
- **Dữ liệu lưu trữ:** làm sạch số sao, số câu đã làm, chuỗi ngày (không âm, là số nguyên) và ngày học gần nhất (bỏ ngày sai định dạng) khi tải; xóa chỉ thị `sourceMappingURL` sót lại trong bundle nhúng.
- **Tài liệu & hạ tầng:** thêm workflow GitHub Pages thật (`.github/workflows/deploy-pages.yml`), `.gitignore`, cấu hình build Tailwind (`package.json`, `tailwind.config.js`, `src/tailwind.css`, `scripts/inline-css.mjs`) và bộ kiểm thử Playwright (`tests/test_hocvui.py`); ghi rõ yêu cầu Node.js 18+ cho kiểm tra cú pháp JS tĩnh và build CSS.

## [1.0.0] - 2027-01-01
### Đã thêm
- Màn hình chào mừng & nhập tên bé (tự động lưu và chào khi quay lại).
- Bảng nhân và bảng chia 2–9 với chế độ **Che đáp án**, đọc thành tiếng tiếng Việt và **mẹo nhớ nhanh** cho từng bảng.
- Cơ chế **khóa mở từng bảng** theo 2 lộ trình (*Tuần tự* hoặc *Theo cặp Nhân ↔ Chia*), yêu cầu đạt **8/10** để mở bảng tiếp theo.
- Mục **Cộng & Trừ 3 chữ số** hiển thị dạng **đặt tính thẳng hàng** (Không nhớ / Có nhớ / Trộn lẫn).
- Bài kiểm tra trắc nghiệm hỗ trợ phím tắt (`1–4`, `Enter`), **ưu tiên ôn lại câu hay sai** và nhận diện **giọng nói tiếng Việt**.
- Hộp thoại **Hướng dẫn & Cách dạy bé** (`?`).
- Hệ thống **nhận & nuôi thú cưng** (Gấu Bông, Cáo Cam, Thỏ Trắng): di chuyển trong phòng, đói bụng, đi ngủ, mua đồ đạc, tiến hóa 4 cấp và chạy sang cổ vũ khi làm bài kiểm tra.
- Đóng gói sẵn cấu hình **GitHub Pages** (`.github/workflows/deploy-pages.yml`).
