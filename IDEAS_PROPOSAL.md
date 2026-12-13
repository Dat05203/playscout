# Tab "Ý tưởng" — Gom tín hiệu từ nhiều nền tảng để ra ý tưởng app mỗi ngày

Mục tiêu: mỗi sáng có 10–20 **thẻ ý tưởng** kèm bằng chứng, ưu tiên ý tưởng **một người làm được**,
ngách nhỏ cũng được, miễn là có người cần mà app hiện có làm dở.

## 1. Nguồn dữ liệu (đã thử ngày 12/12/2026)

| Nguồn | Lấy được gì | Tài khoản | Trạng thái |
|---|---|---|---|
| Google Play (đang có) | App mới tăng nhanh, ngách, review 1–2 sao | Không | ✅ đang chạy |
| App Store (API tìm kiếm của Apple) | Đối thủ bên iOS, điểm, số đánh giá | Không | ✅ thử OK |
| Hacker News (API Algolia) | "Is there an app…", "Ask HN", "Show HN" | Không | ✅ thử OK |
| **Reddit** | Người dùng xin app ("is there an app", "I wish there was", r/SomebodyMakeThis, r/AppIdeas, subreddit theo sở thích) | **Cần** tài khoản Reddit + đăng ký app API (miễn phí) | ❌ Reddit chặn truy cập không đăng nhập (403) |
| Product Hunt | Sản phẩm mới ra, lượt upvote | Cần token | tùy chọn |
| YouTube | Video "best app for…", bình luận chê app | Cần API key Google Cloud | tùy chọn |
| X/Twitter, TikTok | — | API trả phí / không có API dùng được | bỏ qua |

## 2. Quy trình mỗi ngày

1. **Gom tín hiệu "đau"**: bài Reddit/HN có cụm "is there an app / app that can / I wish there was / tired of [app]",
   review 1–2 sao trên Play của các ngách đang theo dõi.
2. **Gom tín hiệu "cầu"**: app mới tăng nhanh (đã có), số lượng/upvote bài xin app, từ khóa lặp lại nhiều ngày.
3. **Gom nhóm + viết thẻ ý tưởng** (cần LLM): gộp các tín hiệu cùng vấn đề → 1 thẻ.
4. **Tự tra đối thủ**: tìm trên Play + App Store, lấy lượt cài, điểm, tuổi, % 1–2 sao, có QC không.
5. **Chấm điểm** (mỗi mục 1–5):
   - *Nhu cầu*: số bài xin app, upvote, lượt cài của app tương tự
   - *Bức xúc*: % review xấu, lời chê lặp lại
   - *Khoảng trống*: ít đối thủ, đối thủ điểm thấp / lâu không cập nhật / nhiều QC
   - *Làm được một mình*: không cần backend lớn, không cần nội dung bản quyền
   - *Kiếm tiền*: ngách đã quen trả phí (IAP/subscription) hay không

## 3. Giao diện

**💡 Ý tưởng hôm nay** — danh sách thẻ:
tên ý tưởng · 1 câu mô tả · điểm tổng + 5 điểm thành phần · bằng chứng (link bài Reddit/HN, trích review 1 sao) ·
đối thủ (bấm sang trang Chi tiết app) · nút **Lưu / Bỏ / Đang nghiên cứu** · ô ghi chú.
Lọc theo điểm, ngách, nguồn, trạng thái.

**🧪 Nghiên cứu ý tưởng** — gõ một ý tưởng bất kỳ (vd "app nhắc uống thuốc cho người già"):
- tìm đối thủ ngay trên Play + App Store, bảng so sánh
- lấy review 1–2 sao của 5 đối thủ lớn nhất, gom lời chê
- bài Reddit/HN liên quan
- LLM tổng kết: có nên làm, khác biệt ở đâu, tính năng MVP, cách kiếm tiền
- lưu lại thành thẻ ý tưởng

## 4. Lộ trình

| Bước | Việc | Cần tài khoản |
|---|---|---|
| A | Thu HN + App Store + bảng `signals`, `ideas` trong SQLite | Không |
| B | Thu Reddit qua API chính thức | Reddit |
| C | Lấy review 1–2 sao trên Play (Giai đoạn 3 cũ) | Không |
| D | Gom nhóm + viết thẻ + chấm điểm bằng LLM | Khóa API Claude |
| E | Tab Ý tưởng + tab Nghiên cứu trong dashboard | Không |
