# Giai đoạn 0 — Kết quả thử scraper (12/12/2026)

Script: `spike/phase0_spike.py` · Dữ liệu thô: `spike/out/phase0_result.json`
Thư viện: `google-play-scraper` 1.4.0 (Python 3.10) · 81 yêu cầu, **0 lỗi, không bị chặn**.

## Kết luận: ĐI TIẾP được

| Cần kiểm tra | Kết quả |
|---|---|
| Lượt cài chính xác (`realInstalls`) | ✅ Có, số chính xác (vd ChatGPT 1.788.317.593), không chỉ mốc "1B+" |
| Ngày ra mắt (`released`) | ✅ Có, nhưng định dạng theo ngôn ngữ ("Jul 21, 2023" / "21 thg 7, 2012") |
| Điểm, số đánh giá, phân bố sao, thể loại, có quảng cáo/IAP, nhà phát triển | ✅ Đủ cả |
| Tìm theo từ khóa | ✅ 30 kết quả/từ khóa (từ "obby" chỉ 11–16); 10 lần tìm ra 159 app khác nhau |
| Mở rộng danh sách (app tương tự) | ✅ Thư viện Python không có `similar()`, nhưng đọc trang chi tiết lấy được 6–12 app liên quan mỗi trang |
| Review 1–2 sao mới nhất | ✅ Có nội dung, số sao, ngày, lượt "hữu ích", phiên bản app, phản hồi của nhà phát triển |
| Tốc độ | ~0,5 giây/yêu cầu + 1 giây nghỉ → 5.000 app mất ~2 giờ nếu chạy tuần tự |

## Ví dụ "bứt phá" ngay từ lần chạy đầu

| App | Tuổi | Lượt cài | Cài/ngày |
|---|---|---|---|
| Obby ASMR: Keyboard Run | 111 ngày | 1.115.835 | ~10.000 |
| Backflip Obby: Master Parkour | 114 ngày | 1.126.846 | ~9.900 |
| Astro AI: Astrology & Kundli | 78 ngày | 4.469 | 57 |

→ Tín hiệu "game obby đang lên" khớp với "Obby World Brainrot" trong đoạn bạn dán.

## Những điều phát hiện, cần đưa vào thiết kế

1. **Lượt cài là số toàn cầu**: cùng một app thì US và VN ra cùng một số. Quốc gia chỉ ảnh hưởng kết quả tìm kiếm và review. → Mỗi app chỉ cần lấy lượt cài 1 lần/ngày, không nhân theo quốc gia.
2. **Ngày ra mắt có thể khác theo quốc gia** (ChatGPT: US 21/7/2023, VN 31/10/2023). → Luôn lấy ngày ra mắt ở US (`hl=en`) làm chuẩn, và lưu thêm "ngày tool thấy app lần đầu".
3. **Tìm kiếm thiên về app cũ**: chỉ 6/60 app tìm được là ra mắt ≤ 180 ngày. → Muốn thấy app mới thì phải mở rộng mạnh qua "app tương tự" và có nhiều từ khóa ngách hơn. Đây là việc chính của Giai đoạn 1.
4. **App mới thường ít review** (app tarot thử chỉ có 62 review 1 sao). → Gộp review theo **ngách** thay vì từng app.
5. **Tốc độ**: muốn quét 5.000 app trong < 45 phút thì chạy 3–4 luồng song song. Chưa thử tốc độ cao nên chưa biết ngưỡng bị chặn, cần đo ở Giai đoạn 1.

## Chưa kiểm tra

- Quét số lượng lớn (hàng nghìn yêu cầu) xem có bị chặn hay giới hạn không.
- Lấy review nhiều trang (app thử không đủ review để có trang tiếp theo).
- Độ ổn định qua nhiều ngày (Google có đổi trang không).
