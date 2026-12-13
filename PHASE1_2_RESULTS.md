# Giai đoạn 1 + 2 — Kết quả lượt quét đầu tiên (12/12/2026)

Báo cáo xếp hạng: [reports/breakout_2026-12-12.md](reports/breakout_2026-12-12.md) (+ file `.csv` mở bằng Excel)

## Lượt quét đầu tiên

| | |
|---|---|
| Thời gian | 15:56 → 17:37 (~1 giờ 40 phút) |
| Yêu cầu gửi lên Google Play | 14.907 (trung bình 0,41 giây/yêu cầu) |
| App thu được | **13.325** (9.396 app + 3.929 game) |
| Ra mắt ≤ 180 ngày | **2.907** app, trong đó 395 app có ≥ 10 nghìn lượt cài |
| Không có ngày ra mắt trên Play | 409 (coi là app cũ) |
| Lỗi | 223, **tất cả ở phần tìm kiếm** (Google trả 429 "quá nhiều yêu cầu" khi tìm 3 lần/giây). Phần đọc trang app ở 3 yêu cầu/giây: 0 lỗi |

Nguồn app: 9.099 từ tìm kiếm (1.173 lượt tìm), ~4.000 từ mở rộng "app liên quan" và trang nhà phát triển.

## Top hôm nay (tính từ lúc ra mắt — chưa có số liệu 7 ngày)

**App**: Caller ID: Trusted Call & SMS (17,5M cài / 96 ngày), Ask All: AI Chat (7,6M / 31 ngày),
AI Palm Reading (7,2M / 61 ngày), Reva – Personal AI Astrologer (10,6M / 95 ngày),
Voice Changer: AI Sound Effect (5,8M / 43 ngày), Phone Tracker (12M / 124 ngày).

**Game**: PUBG MOBILE FLASH (32,7M / 31 ngày), Drag Bike 201m Sunmori (17,1M / 110 ngày),
Block Blast Lite (13M / 94 ngày), Royal Smash! (16,9M / 171 ngày), Calm Blox (2,9M / 39 ngày),
Yarn Sort Craze! (1,1M / 22 ngày).

Tín hiệu ngách: **chiêm tinh/xem tay AI** (Reva, AI Palm Reading) và **game xếp/sort/ASMR/keyboard obby** đang lên mạnh.

## Phát hiện và đã xử lý

1. **Tìm kiếm bị giới hạn chặt hơn đọc trang** → tìm kiếm giờ có tốc độ riêng 0,7 lần/giây; từ khóa chia 3 nhóm, mỗi ngày tìm 1 nhóm (~390 lượt, ~10 phút).
2. **App cũ không có ngày ra mắt** (Google Translate) bị xếp là app mới → loại khỏi bảng xếp hạng.
3. **App có thể bị đặt lại ngày ra mắt** (AppLock: 66,8M cài sau 10 ngày) → gắn cờ *nghi đăng lại*; sau 7 ngày tốc độ thật sẽ lộ ra.
4. **Nhiều app top có lượt cài cao nhưng gần như không có đánh giá** (Caller ID: 17,5M cài, 1.514 đánh giá) → gắn cờ *ít đánh giá*: dấu hiệu mua lượt cài/cài sẵn. Thông tin này hữu ích: ngách đó cạnh tranh bằng tiền quảng cáo, không hẳn bằng sản phẩm.

## Từ ngày mai

- Mỗi ngày: chụp lại ~2.900 app trẻ + 1/3 từ khóa + mở rộng → ước tính 30–45 phút.
- Sau **3 ngày**: có tốc độ "7 ngày" thật thay cho "tính từ lúc ra mắt".
- Sau **14 ngày**: có chỉ số "tăng tốc" (tuần này so với tuần trước).
- App cũ chụp lại mỗi 7 ngày (lần đầu vào 19/12 sẽ nặng, ~10k app, ~1 giờ).

## Chưa làm

- **Chưa đặt lịch chạy tự động 6h sáng**: cần bạn chọn người dùng Windows sẽ chạy (script đã có: `scheduler/register_task.ps1`).
- Tìm kiếm ở tốc độ 0,7 lần/giây chưa được kiểm chứng là hết lỗi 429 — sẽ thấy ở lần chạy tới.
