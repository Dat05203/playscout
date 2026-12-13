# Lấy khóa cho các nguồn tín hiệu

Bạn **tự chọn tài khoản** và tự tạo khóa. Khóa chỉ dán vào file `playscout\.env` trên máy
(copy từ `.env.example`), **không dán vào chat**. Thiếu khóa nào thì nguồn đó tự bỏ qua.

Kiểm tra: mở dashboard → trang **📡 Tín hiệu** → dòng "Trạng thái nguồn" hiện ✅ cho nguồn đã có khóa.

## 1. Claude (bắt buộc để viết thẻ ý tưởng và nghiên cứu)

**Cách 1 — đăng nhập trình duyệt (khuyên dùng, không cần khóa):**
mở PowerShell tại thư mục `playscout` và chạy

```powershell
ant auth login
```

Chọn tài khoản **Claude Console** (console.anthropic.com — khác với tài khoản claude.ai) mà bạn muốn tính phí.
Nếu chưa có lệnh `ant`: xem https://docs.claude.com (mục Anthropic CLI), hoặc dùng cách 2.

**Cách 2 — API key:** console.anthropic.com → API Keys → Create Key → dán vào `.env` dòng `ANTHROPIC_API_KEY=`.

Chi phí ước tính với Claude Haiku 5.5: dưới 1.000 đồng mỗi ngày (≈ 250 tín hiệu ~ 40 nghìn token/ngày,
mỗi lần nghiên cứu thêm khoảng vài trăm đồng).
Muốn báo cáo nghiên cứu sâu hơn: sửa `RESEARCH_MODEL = "claude-opus-5-5"` trong `config.py` (đắt hơn ~40 lần).

⚠️ Nếu Claude Code báo phiên `/login` của nó sắp hết hạn hoặc đã hết, hãy chạy `/login` trước khi làm tiếp —
nếu không, Claude Code có thể tự chuyển sang dùng đăng nhập Console ở trên và tính phí vào tổ chức Console đó.

## 2. Reddit

1. Đăng nhập Reddit bằng tài khoản bạn chọn → mở https://www.reddit.com/prefs/apps
2. **create another app…** → tên `playscout` → chọn loại **script** → redirect uri: `http://localhost:8080` → **create app**
3. Dán vào `.env`:
   - `REDDIT_CLIENT_ID=` chuỗi ngắn ngay dưới chữ "personal use script"
   - `REDDIT_CLIENT_SECRET=` chuỗi ở dòng "secret"
   - `REDDIT_USERNAME=` tên tài khoản Reddit (chỉ dùng để ghi vào User-Agent theo quy định của Reddit)

Tool chỉ **đọc** bài công khai, không đăng bài, không dùng mật khẩu. Giới hạn miễn phí ~100 yêu cầu/phút, tool dùng ~25/ngày.
Lưu ý: điều khoản API của Reddit có thể yêu cầu đăng ký mục đích sử dụng; dùng cá nhân, tần suất thấp.

## 3. Product Hunt

1. Đăng nhập tài khoản bạn chọn → https://www.producthunt.com/v2/oauth/applications → **Add an application**
   (redirect URI: `https://localhost`)
2. Trong app vừa tạo → **Create Token** (Developer Token) → dán vào `PRODUCTHUNT_TOKEN=`

## 4. YouTube

1. https://console.cloud.google.com → chọn/tạo một dự án (bằng tài khoản Google bạn chọn)
2. **APIs & Services → Library** → bật **YouTube Data API v3**
3. **Credentials → Create credentials → API key** → nên bấm **Restrict key** chỉ cho YouTube Data API v3
4. Dán vào `YOUTUBE_API_KEY=`

Hạn mức miễn phí 10.000 đơn vị/ngày; tool dùng ~850/ngày (8 lần tìm × 100 + bình luận). Không tốn tiền.

## Chạy thử sau khi điền khóa

```powershell
.venv\Scripts\python ideas.py
```

Lệnh này thu tín hiệu từ mọi nguồn có khóa rồi nhờ Claude viết thẻ ý tưởng. Mở dashboard → **💡 Ý tưởng**.
