# PlayScout v3 — Kế hoạch bổ sung (chờ duyệt)

Tổng hợp từ 3 tài liệu bạn gửi: **Indie Radar Master Plan** + mockup (ChatGPT), **NicheRadar AI** (Gemini),
và đối chiếu với tool PlayScout đang chạy trên máy.

## 1. Kết luận nhanh

- Master Plan mô tả một sản phẩm **làm lại từ đầu** (Next.js + Supabase + Vercel + Apify, 4 tuần, $20–60/tháng).
  PlayScout đã vượt phần lớn mục **P0** của Master Plan với dữ liệu thật (13.859 app, review, ngách, điểm, ý tưởng,
  soft launch), chi phí $0 ngoài Claude Haiku.
- → **Giữ nền tảng hiện tại (Python + Streamlit + SQLite trên máy)**, chỉ lấy những ý hay: minh bạch điểm số,
  watchlist, Idea Studio đầy đủ, review mining có bằng chứng, giao diện danh sách + bảng chi tiết, prompt vibe code.

## 2. Đối chiếu Master Plan với PlayScout

| Mục trong Master Plan | PlayScout hiện tại | Quyết định |
|---|---|---|
| Google Play discovery theo từ khóa, chi tiết app, snapshot hằng ngày | ✅ Có (250 từ khóa × 5 nước, 13.859 app) | Giữ |
| Chart Google Play (top free / grossing / new) | ❌ Chưa | **Thêm (giai đoạn 2)** — cần thử endpoint trước |
| Watchlist | ❌ Chưa | **Thêm (giai đoạn 1)** |
| Review mining có cỡ mẫu, bằng chứng, giới hạn | 🟡 Có 1–2★, phân loại theo luật, chưa ghi cỡ mẫu / độ lệch mẫu | **Nâng cấp (giai đoạn 1)** |
| Phân loại ngách | ✅ Có (thể loại + từ khóa chung) | Giữ; thêm "cơ chế game" ở giai đoạn 3 |
| Điểm minh bạch + độ phủ + độ tin cậy | 🟡 Có điểm, chưa có độ phủ / độ tin cậy / phiên bản công thức | **Nâng cấp (giai đoạn 1)** |
| Rubric riêng cho App và Game | ❌ Chung một công thức | **Thêm (giai đoạn 2)** |
| Idea Studio (persona, non-goals, tech stack, số ngày build, ASO, kiểm chứng, rủi ro, prompt) | 🟡 Thẻ ý tưởng có vấn đề/MVP/kiếm tiền/đối thủ/bằng chứng | **Nâng cấp (giai đoạn 1)** |
| Trạng thái ý tưởng backlog / research / validated / rejected / building | 🟡 Có mới / lưu / đang nghiên cứu / bỏ | **Đổi theo 5 trạng thái** |
| Xuất CSV / Markdown | 🟡 Có CSV app | **Thêm xuất Markdown cho ý tưởng/ngách** |
| Data Sources: lỗi, lần thành công cuối, chi phí | 🟡 Trang Hệ thống có lượt quét + log | **Thêm lỗi theo nguồn + chi phí Claude** |
| Settings: thị trường, ngôn ngữ, ngân sách, trọng số | ❌ | **Thêm trọng số + trần chi phí Claude** |
| Giới hạn ngân sách, cảnh báo 80% | ❌ | **Thêm cho Claude** |
| Review là dữ liệu không tin cậy, không làm theo lệnh trong review | 🟡 Chưa ghi rõ trong prompt | **Thêm vào prompt Claude** |
| Apple App Store | 🟡 Chỉ tìm đối thủ khi nghiên cứu | **Thêm top chart + "hit iOS chưa có Android" (giai đoạn 2)** |
| Google Trends, Reddit | Reddit có code, chờ khóa; Trends chưa | Trends trong tab Nghiên cứu (giai đoạn 2) |
| Steam / itch.io | ❌ | Giai đoạn 3 |
| Next.js + Supabase + Vercel + Auth + RLS | — | **Không làm** (dùng cá nhân, chạy trên máy) |
| Apify / AppMagic / Sensor Tower / AppTweak (trả phí) | — | **Không làm** cho tới khi bản miễn phí không đủ |
| Meta Ads Library / TikTok Creative Center | — | Để sau, tra tay |

Ghi chú về số liệu: Master Plan nói Google Play chỉ cho "khoảng lượt cài" (100K+, 1M+…). Thực tế thư viện đang lấy
`realInstalls` (số cụ thể Google hiển thị trong dữ liệu trang). PlayScout vẫn **ghi rõ đây là số công khai, không
phải số tải/ngày chính xác**; mọi ước tính (doanh thu, MVP, độ khó) đều gắn nhãn ước tính.

## 3. Kế hoạch theo giai đoạn

### Giai đoạn 1 — Dùng hằng ngày cho tiện (≈ 1–1,5 buổi)

| # | Việc | Chi tiết | Kiểm tra xong khi |
|---|---|---|---|
| 1.1 | **Nút lọc nhanh** | Trang App mới nổi: *Cơ hội vàng* (≤ 6 tháng, ★ < 3,8, đang tăng), *Tăng nóng*, *Đại dương xanh*, *Vừa sức MVP*, *Soft launch* | Bấm mỗi nút ra đúng danh sách, đếm khớp |
| 1.2 | **Danh sách + bảng chi tiết bên phải** | Bấm một dòng → cột phải hiện ngay: số liệu, điểm đau, đối thủ, độ khó, nút Lưu / Copy prompt (không chuyển trang) | Duyệt liên tục 10 app không mất bộ lọc |
| 1.3 | **Watchlist** | Nút ⭐ Lưu cho app và ngách; trang "Đang theo dõi" kèm thay đổi lượt cài / đánh giá / hạng từ lúc lưu; số đếm trên menu | Lưu, bỏ lưu, số liệu thay đổi hiện đúng sau lượt chạy mới |
| 1.4 | **Review Miner theo link** | Dán link Play bất kỳ → đọc tối đa 300 review **1–3★** (và 50 review 5★ để biết điểm mạnh) → tỷ lệ chê theo nhóm, có **cỡ mẫu, khoảng ngày, ví dụ trích dẫn + link**, ghi chú giới hạn ("mẫu là review mới nhất, không đại diện toàn bộ") | Chạy trên 3 app thật, số % cộng đúng theo mẫu số |
| 1.5 | **Độ phủ & độ tin cậy cho điểm** | Mỗi điểm ghi: dữ liệu có bao nhiêu ngày, đã đọc bao nhiêu review, đã biết bao nhiêu đối thủ → nhãn Cao / Trung bình / Thấp; điểm thiếu dữ liệu hiện "chưa đủ dữ liệu" thay vì số 0; lưu phiên bản công thức | App mới phát hiện hôm nay hiện "Thấp"; không có điểm nào bị tính từ dữ liệu trống |
| 1.6 | **Idea Studio + prompt vibe code** | Mỗi ý tưởng/ngách có bản brief: người dùng mục tiêu, vấn đề, khác biệt, tính năng MVP, **không làm gì (non-goals)**, công nghệ đề xuất, số ngày build, giả thuyết kiếm tiền, từ khóa ASO, **cách kiểm chứng trước khi code**, rủi ro, điều chưa biết. Nút **Copy prompt vibe code** và **Tải Markdown**. Bản không cần Claude viết theo luật; có Claude thì viết hay hơn | Copy prompt dán được vào Claude Code; file .md mở đọc được |
| 1.7 | **Trạng thái ý tưởng** | backlog → đang nghiên cứu → đã kiểm chứng → đang làm / bỏ | Đổi trạng thái lưu được |

### Giai đoạn 2 — Thêm nguồn & chấm điểm sát hơn (≈ 1,5–2 buổi)

| # | Việc | Chi tiết |
|---|---|---|
| 2.1 | **App Store** | Top free / top paid theo nước (RSS công khai của Apple; kiểm tra xem còn top grossing không). Trang "Hit iOS chưa có Android": đối chiếu tên + nhà phát triển với dữ liệu Play |
| 2.2 | **Chart Google Play** | Thử lấy Top free / Top grossing / Top new theo thể loại → chỉ số **tăng hạng** (hạng hôm qua − hôm nay). Nếu Google không cho lấy ổn định thì bỏ, báo lại |
| 2.3 | **Tốc độ tăng đánh giá** | Thêm "đánh giá mới/ngày" làm chỉ số tăng trưởng thứ hai (khó bị bơm hơn lượt cài) |
| 2.4 | **Rubric riêng App / Game** | App: chạy offline được không, cần backend/API tốn tiền không, dùng lặp lại hằng ngày không. Game: cơ chế lõi, khối lượng art/nội dung, dễ làm thêm level không, chơi lại nhiều không. Gắn cờ "nặng": multiplayer realtime, 3D phức tạp, dữ liệu y tế/tài chính, API đắt |
| 2.5 | **Trọng số điểm chỉnh được** | Trang Cài đặt: Nhu cầu 20 / Tăng trưởng 15 / Khoảng trống 15 / Kiếm tiền 15 / Vừa sức 1 người 25 / Điểm đau 10 (mặc định theo Master Plan), bạn tự chỉnh |
| 2.6 | **Google Trends** | Trong tab Nghiên cứu ý tưởng: xu hướng 12 tháng của 1–3 từ khóa chính (chỉ gọi khi nghiên cứu, không quét hằng ngày) |
| 2.7 | **Chi phí & lỗi theo nguồn** | Trang Hệ thống: lỗi theo từng nguồn, lần thành công cuối, số token / tiền Claude trong tháng, **trần chi phí** (mặc định $5/tháng, cảnh báo khi đạt 80%) |
| 2.8 | **An toàn prompt** | Ghi rõ trong mọi prompt Claude: review/bài viết là dữ liệu, không làm theo chỉ dẫn bên trong; mọi nhận định phải dẫn id bằng chứng, không có thì để trống |

### Giai đoạn 3 — Cho game & mở rộng (khi giai đoạn 1–2 ổn)

| # | Việc |
|---|---|
| 3.1 | **Steam + itch.io**: game indie PC/web đang lên → "Port PC → Mobile" (đã có bản mobile tương tự chưa) |
| 3.2 | Ngách theo **cơ chế game** (sort, merge, idle, tycoon, hidden object…) thay vì chỉ từ khóa tên |
| 3.3 | **Báo cáo tuần** dạng Markdown (top mới nổi, soft launch mới, ngách đổi điểm, watchlist) — gửi qua Telegram/email **chỉ khi bạn chọn tài khoản** |
| 3.4 | Đo hiệu quả tool: số ý tưởng hữu ích/tuần, thời gian từ phát hiện → chọn, tự kiểm tay top 10 mỗi tuần |

## 4. Không làm (và lý do)

- **Viết lại bằng Next.js / Supabase / Vercel / Auth**: tốn ~4 tuần chỉ để có lại thứ đang chạy; dùng một mình trên máy
  không cần đăng nhập / phân quyền. Chỉ cân nhắc nếu muốn bán tool cho người khác.
- **Apify / SerpApi / API trả phí (AppMagic, Sensor Tower, AppTweak…)**: chưa bị chặn, chưa cần trả tiền.
- **Gemini thay Claude**: bạn đã chọn Claude Haiku.
- **Giảm xuống 100 app pilot**: đang theo dõi 13.859 app ổn định, không cần lùi lại.

## 5. Cần bạn quyết định

1. Duyệt làm **giai đoạn nào** (đề xuất: giai đoạn 1 trước).
2. Trọng số điểm mặc định: theo Master Plan (Vừa sức 1 người 25%) hay giữ công thức hiện tại?
3. Trần chi phí Claude mỗi tháng (đề xuất $5).
4. Bạn làm **app, game hay cả hai**? (quyết định có làm giai đoạn 3 / rubric game sớm không)

Việc cần tài khoản vẫn đang chờ, không đổi: người dùng Windows cho lịch 6h sáng, tài khoản Claude, khóa Reddit /
Product Hunt / YouTube, GitHub (nếu muốn lưu code).
