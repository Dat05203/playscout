# PlayScout

Tool tự quét Google Play mỗi sáng để tìm app mới tăng nhanh và đọc review 1 sao.
Kế hoạch: [PROPOSAL.md](PROPOSAL.md) · Kết quả thử: [spike/PHASE0_RESULTS.md](spike/PHASE0_RESULTS.md)

## Cài đặt trên máy mới

Cần Git và Python 3.10 trở lên.

1. `git clone https://github.com/Dat05203/playscout.git`
2. Tải `playscout-data.zip` ở mục [Releases](https://github.com/Dat05203/playscout/releases) vào thư mục `playscout`.
3. Trong thư mục đó chạy: `powershell -ExecutionPolicy Bypass -File setup.ps1`
4. Nháy đúp `run_dashboard.cmd`.

`.env` không có trên GitHub; `setup.ps1` tạo file mẫu, muốn dùng Claude API thì điền khóa mới vào đó.

Chuyển dữ liệu sang máy khác lần sau: `.venv\Scripts\python backup_data.py` rồi đưa file zip lên Releases.

## Chạy

```powershell
.venv\Scripts\python run_daily.py                                              # chạy đầy đủ
.venv\Scripts\python run_daily.py --max-keywords 5 --countries us --max-new 100 # chạy thử nhỏ
```

Dashboard: nháy đúp `run_dashboard.cmd` → mở http://localhost:8501

Các trang: Tổng quan · App mới nổi · Soft launch · Top chart (Google Play + App Store) · Ngách & đề xuất ·
Từ khóa · Nhà phát triển · Tra cứu · Chi tiết app · Theo dõi · Thẻ ý tưởng · Review Miner · Nghiên cứu ý tưởng ·
Tín hiệu · Cài đặt & nguồn · Hệ thống. Có giao diện sáng/tối (nút ở thanh bên).

Bấm vào tên app trong bảng → khung phân tích bên phải (chỉ số, tăng trưởng, điểm đau, đối thủ, brief).
Nút **Thêm vào thẻ ý tưởng + AI phân tích** tạo thẻ ý tưởng cho app đó.

Tự chạy 6h sáng: `powershell -ExecutionPolicy Bypass -File scheduler\register_task.ps1`

## Thẻ ý tưởng + AI

Mỗi thẻ (icon app, nhãn Game/App, trạng thái, xóa có xác nhận) có:

- **Phân tích AI** — kết luận, hướng làm, cải tiến, làm bản của mình (không sao chép tài sản), UI/UX,
  kiếm tiền, góc quảng cáo, ASO, rủi ro. Hai cách chạy:
  - tự động qua Claude API (`appai.py`, cần credit API trong Claude Console, khóa ở `.env`);
  - **dán tay qua claude.ai** (dùng gói claude.ai, không tốn credit API): Tạo prompt → dán vào claude.ai →
    dán JSON trả về → Lưu vào thẻ.
- **Mockup giao diện** — prompt dựng mockup HTML trên claude.ai, dán HTML về để xem ngay trên thẻ
  (nhúng trong khung tách biệt với dashboard) và tải file.
- Link thư viện quảng cáo công khai (Meta, TikTok, Google) đã điền sẵn tên app.

Khóa và cấu hình riêng: xem [SETUP_KEYS.md](SETUP_KEYS.md) và `.env.example`. **Không commit `.env`.**

## Các file

| File | Việc |
|---|---|
| `config.py` | Quốc gia, tốc độ, ngưỡng "app trẻ", giới hạn mở rộng |
| `seeds/keywords.txt` | Từ khóa hạt giống (`@vn` = chỉ tìm ở VN) |
| `collect.py` | Tìm kiếm → lấy chi tiết → mở rộng qua app liên quan / nhà phát triển |
| `net.py` | Giới hạn tốc độ chung, thử lại, tạm dừng khi bị Google hạn chế |
| `db.py` | SQLite: `apps`, `snapshots` (số liệu theo ngày), `related`, `search_hits`, `runs` |
| `run_daily.py` | Chạy một lượt + in top app trẻ |

## Quy tắc chụp số liệu

- App ra mắt ≤ 180 ngày (hoặc chưa rõ ngày ra mắt và mới thấy ≤ 30 ngày): **mỗi ngày**
- App cũ: **mỗi 7 ngày**
- Lượt cài lấy từ Play US (số toàn cầu); quốc gia chỉ dùng để tìm kiếm.

## Dashboard (bản 2, giao diện tối)

| Trang | Nội dung |
|---|---|
| Tổng quan | Top 10 app mới nổi (indie, ≤ 1 năm), top 10 ngách, cảnh báo app bất thường, thể loại đang nóng |
| App mới nổi | Điểm Mới nổi / Cơ hội (0–100), lọc indie, vừa sức MVP (≤ 6 tuần), ẩn app nghi chạy UA; doanh thu ước tính thô |
| Ngách & đề xuất | Ngách = thể loại + từ khóa chung trong tên app; điểm ngách, top 3 chiếm, studio lớn, độ khó, MVP; điểm đau từ review 1–2★ (nút thu review ngay); đề xuất ý tưởng viết theo luật |
| Từ khóa | Phân tích nhanh 1 từ khóa (15–30 giây), từ khóa mới xuất hiện (gợi ý tìm kiếm Play), từ khóa cơ hội |
| Tra cứu | Tìm app trong dữ liệu hoặc dán link / app id Play để lấy ngay |
| Hệ thống | Số liệu DB, lịch chạy, trạng thái khóa, các lượt quét, log |

Code: `analytics.py` (điểm từng app), `niches.py` (ngách + điểm đau + đề xuất), `kwscore.py` (từ khóa), `sources/playsuggest.py` (gợi ý tìm kiếm, chạy trong lượt hằng ngày).
Mọi con số "ước tính" (doanh thu, MVP, độ khó) là heuristic để xếp hạng, không phải số liệu thật.

## Bản v3 (giai đoạn 1 + 2)

- **Điểm Cơ hội** theo Master Plan (bản app/game riêng cờ "nặng"), có độ phủ + độ tin cậy; trọng số chỉnh ở trang **Cài đặt & nguồn**.
- **Bảng chi tiết bên phải** + **lọc nhanh** (Cơ hội vàng, Tăng nóng, Đại dương xanh, Vừa sức MVP, Soft launch, Nghiên cứu ngay, Lên hạng chart).
- **Review Miner** (dán link Play), **Brief MVP + prompt vibe code**, **Theo dõi** app/ngách.
- **Top chart**: Google Play (top free / grossing, 5 nước, 10 danh mục ở Mỹ) + App Store (RSS công khai), đổi hạng theo ngày.
  App lạ trong chart Play được tự thêm vào dữ liệu (tối đa 300/ngày).
- **Hit iPhone chưa có Android**: đối chiếu app trong chart App Store Mỹ với Google Play.
- **Google Trends** (bấm mới gọi, lưu 1 ngày) trong Nghiên cứu ý tưởng và trang Ngách.
- **Chi phí Claude**: ghi token/USD mỗi lần gọi, trần tháng (mặc định $5, cảnh báo 80%, dừng khi chạm trần).
- **Nhật ký nguồn**: mỗi bước của lượt chạy hằng ngày ghi trạng thái / số bản ghi / lỗi (trang Cài đặt & nguồn).
