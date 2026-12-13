# PlayScout — Tool soi Google Play để tìm ý tưởng app

> Mục tiêu: mỗi sáng tự động trả lời 3 câu hỏi
> 1. **App nào mới ra mà tăng nhanh?** (ví dụ: "VedaSky AI Astrology: 1,6 triệu lượt cài sau 73 ngày")
> 2. **Ngách nào người dùng đang bực mình, và bực chuyện gì?** (ví dụ: "AI tạo ảnh: 67% review 1–2 sao chê quảng cáo")
> 3. **Từ 1 + 2 → ngách nào đáng làm?** (nhu cầu cao + đối thủ làm dở)

---

## 1. Nguồn dữ liệu (miễn phí)

| Dữ liệu | Lấy từ đâu | Ghi chú |
|---|---|---|
| Thông tin app: lượt cài, ngày ra mắt, điểm, số lượt đánh giá, phân bố sao, thể loại, nhà phát triển, có quảng cáo/IAP | Thư viện `google-play-scraper` (Python, đọc trang Play Store) | Có `realInstalls` (số gần đúng, không chỉ mốc "1M+") và `released` |
| Danh sách app | `search()` theo từ khóa, `similar()` (app tương tự), trang nhà phát triển | Play đã bỏ bảng "Top mới" nên phải tự gom danh sách |
| Review | `reviews()` sắp xếp mới nhất, lọc 1–2 sao | Lấy dần từng ngày, không cần tải lại |
| Phân loại lời phàn nàn | Claude Haiku (gọi theo lô = rẻ) | Gắn nhãn: quảng cáo, paywall, lỗi/crash, AI kém, đăng nhập… |

**Mấu chốt:** Google không cho xem "lượt cài hôm nay". Tool tự **chụp số liệu mỗi ngày** rồi lấy hiệu số → ra tốc độ tăng. Càng chạy lâu dữ liệu càng giá trị.

## 2. Cách tìm app "mới mà tăng nhanh"

**Bước A — Gom danh sách (vài nghìn app):**
- ~200–300 từ khóa hạt giống (AI photo, astrology, cleaner, VPN, translator, obby, brainrot, sticker, wallpaper…) × vài quốc gia (US, VN, IN, BR, ID).
- Mở rộng: với mỗi app đang lên → lấy `similar()` và các app khác của cùng nhà phát triển (lan 1–2 bậc).
- Chỉ giữ lại app **ra mắt ≤ 180 ngày** để theo dõi hằng ngày; app cũ chỉ quét hằng tuần làm "mốc so sánh ngách".

**Bước B — Chụp số liệu hằng ngày** vào bảng `snapshots(app_id, ngày, installs, ratings, score, histogram)`.

**Bước C — Chấm điểm "bứt phá":**
- `cài_mỗi_ngày_từ_lúc_ra = installs / số_ngày_tuổi` → "1,6 triệu / 73 ngày ≈ 22k/ngày".
- `tốc_độ_7_ngày = (installs hôm nay − 7 ngày trước) / 7`.
- `gia_tốc = tốc độ 7 ngày này / tốc độ 7 ngày trước` (> 1 là đang tăng tốc).
- Khi số cài bị làm tròn, dùng **số lượt đánh giá tăng thêm** làm thước đo phụ (tỷ lệ đánh giá/lượt cài khá ổn định).
- Xếp hạng → **Top mới nổi** mỗi ngày.

## 3. Cách đọc review 1 sao

1. Với app top mới nổi + app lớn trong cùng ngách: lấy 200–500 review mới nhất, giữ 1–2 sao.
2. Claude Haiku gắn nhãn mỗi review (một review có thể nhiều nhãn) theo bộ nhãn cố định:
   `quảng_cáo · paywall/đăng_ký · lỗi/crash · AI_kém_chất_lượng · chậm · đăng_nhập · mất_dữ_liệu · quyền_riêng_tư · thiếu_tính_năng · khác`
   kèm 1 câu tóm tắt "người dùng muốn gì".
3. Gộp theo ngách: `% review 1–2 sao chê X`, có trọng số theo lượt "hữu ích" và độ mới.
4. Trích 3–5 câu tiêu biểu cho mỗi vấn đề để đọc nhanh.

## 4. Gom thành "ngách" và chấm điểm cơ hội

- Ngách = thể loại Play + nhãn chi tiết do LLM đọc mô tả app (vd "AI tạo ảnh", "chiêm tinh AI", "game obby/brainrot").
- **Điểm cơ hội ngách** ≈ `Nhu cầu` (tổng tốc độ cài các app mới trong ngách) × `Bất mãn` (% review 1–2 sao, vấn đề lặp lại) × `Cửa còn mở` (không bị 1 app chiếm hết; có app mới vẫn lên được).
- Kết quả đọc được kiểu: *"Ngách AI tạo ảnh: nhu cầu cao, 67% review xấu là vì quảng cáo → làm bản ít quảng cáo, thu tiền bằng gói đăng ký."*

## 5. Kiến trúc đề xuất

```
playscout/
  seeds/keywords.yaml        # từ khóa + quốc gia
  collect/discover.py        # search + similar + developer → danh sách app
  collect/snapshot.py        # chụp số liệu hằng ngày
  collect/reviews.py         # lấy review 1–2 sao mới
  analyze/breakout.py        # chấm điểm bứt phá
  analyze/complaints.py      # Claude Haiku gắn nhãn review
  analyze/niches.py          # gom ngách + điểm cơ hội
  report/daily_brief.py      # bản tin sáng (Telegram / file HTML)
  app.py                     # dashboard Streamlit
  data/playscout.db          # SQLite (đủ cho vài chục nghìn app)
```

- **Ngôn ngữ:** Python (thư viện scraper tốt nhất ở Python).
- **Lưu trữ:** SQLite; sau này cần thì chuyển BigQuery.
- **Lịch chạy:** Windows Task Scheduler trên máy bạn lúc 6h sáng, hoặc GitHub Actions (miễn phí, không cần bật máy; DB lưu trong repo hoặc Google Sheets).
- **Đầu ra:** tin nhắn Telegram mỗi sáng (giống đoạn bạn dán) + dashboard để lọc theo ngách/quốc gia.
- **Chi phí:** scraper 0đ; Claude Haiku cho vài nghìn review/ngày chỉ vài chục cent đến vài USD/tháng (dùng Batch API để rẻ hơn).

## 6. Lộ trình

| Giai đoạn | Thời gian | Kết quả |
|---|---|---|
| **0. Thử nghiệm** | 1 ngày | Script nhỏ kiểm tra scraper còn trả `realInstalls`, `released`, review cho US/VN; đo tốc độ, giới hạn chặn |
| **1. Thu thập** | 3–4 ngày | Bộ từ khóa, gom ~3–5k app, chụp số liệu hằng ngày vào SQLite, chạy theo lịch |
| **2. Bứt phá** | 2 ngày | Bảng Top mới nổi (cần ≥ 7 ngày dữ liệu cho tốc độ; ngày đầu dùng installs/tuổi) |
| **3. Review** | 3 ngày | Lấy review 1–2 sao, gắn nhãn bằng Claude, thống kê % theo ngách |
| **4. Ngách + báo cáo** | 3 ngày | Điểm cơ hội, bản tin Telegram sáng, dashboard Streamlit |
| **5. Mở rộng (tùy)** | sau | App Store (API iTunes), Google Trends, theo dõi từ khóa TikTok, cảnh báo khi app vượt ngưỡng |

Tổng: khoảng **2 tuần** để có bản dùng được hằng ngày.

## 7. Rủi ro và cách xử lý

- **Google đổi giao diện → scraper hỏng:** cố định phiên bản thư viện, có bước kiểm tra sức khỏe mỗi sáng, báo lỗi qua Telegram.
- **Bị chặn khi quét nhiều:** giới hạn ~1 yêu cầu/giây, chia quốc gia ra nhiều giờ; vài nghìn app vẫn xong trong ~1 giờ.
- **Điều khoản của Google:** chỉ đọc dữ liệu công khai, tốc độ thấp, dùng cá nhân, không bán lại dữ liệu.
- **Số liệu thiếu/làm tròn:** một số app không có ngày ra mắt hoặc số cài chính xác → dùng ngày thấy lần đầu và tốc độ tăng đánh giá thay thế.
- **Lệch về game:** chấm điểm tách riêng App và Game.

## 8. Cần bạn chốt

1. Thị trường nào ưu tiên? (gợi ý: US + VN + IN)
2. Chạy trên máy bạn hay GitHub Actions?
3. Nhận bản tin qua Telegram hay chỉ cần dashboard?
4. Chỉ app, chỉ game, hay cả hai?
