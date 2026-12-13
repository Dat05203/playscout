"""Cấu hình PlayScout. Sửa ở đây thay vì sửa trong code."""
from pathlib import Path

ROOT = Path(__file__).parent
DB_PATH = ROOT / "data" / "playscout.db"
LOG_DIR = ROOT / "logs"
KEYWORDS_FILE = ROOT / "seeds" / "keywords.txt"

# Quốc gia dùng để TÌM app (lượt cài là số toàn cầu nên chi tiết app chỉ lấy 1 lần ở US).
# (mã quốc gia, ngôn ngữ)
COUNTRIES = [("us", "en"), ("vn", "vi"), ("in", "en"), ("br", "pt"), ("id", "id")]
DETAIL_COUNTRY, DETAIL_LANG = "us", "en"

SEARCH_HITS = 30            # số kết quả mỗi lần tìm
SEARCH_ROTATE_DAYS = 3      # chia từ khóa làm 3 nhóm, mỗi ngày tìm 1 nhóm (lần chạy đầu tìm hết)

# Thế nào là app "trẻ" (theo dõi hằng ngày)
YOUNG_MAX_DAYS = 180
OLD_SNAPSHOT_EVERY_DAYS = 7  # app cũ: chụp số liệu mỗi tuần

# Mở rộng danh sách qua "app tương tự" và trang nhà phát triển
EXPAND_FROM_YOUNG = True     # app trẻ: mở rộng mọi link liên quan
EXPAND_MAX_DAYS = 365        # "trẻ" khi mở rộng = ra mắt ≤ 1 năm (khớp trang App mới nổi)
EXPAND_FROM_OLD_DEPTH = 1    # app cũ: chỉ mở rộng 1 bậc từ kết quả tìm kiếm
MAX_DEPTH = 3
DEV_PAGE_MIN_INSTALLS_PER_DAY = 500   # app trẻ tăng nhanh thì xem luôn các app khác của nhà phát triển
MAX_NEW_APPS_PER_RUN = 4000  # giới hạn app mới mỗi lần chạy

# Ý tưởng (Claude). Haiku: rẻ, đủ cho gom nhóm hằng ngày.
# Muốn chất lượng cao hơn cho tab Nghiên cứu: đổi RESEARCH_MODEL thành "claude-opus-5-5".
IDEA_MODEL = "claude-haiku-5-5"
RESEARCH_MODEL = "claude-haiku-5-5"
# AI phân tích app trong thẻ ý tưởng (đọc cả ảnh chụp màn hình). ~0,1–0,2 USD mỗi app với Opus 5.5;
# muốn rẻ hơn ~20 lần: đổi thành "claude-haiku-5-5".
APP_AI_MODEL = "claude-opus-5-5"
IDEA_SIGNAL_DAYS = 7          # dùng tín hiệu trong 7 ngày gần nhất
IDEA_MAX_SIGNALS = 250        # tối đa tín hiệu gửi cho Claude mỗi ngày
IDEAS_PER_DAY = 15
REVIEW_APPS_PER_DAY = 40      # số app lấy review 1–2 sao mỗi ngày
REVIEWS_PER_APP = 100

# Tốc độ gửi yêu cầu
WORKERS = 4
MAX_REQ_PER_SEC = 3.0       # trang chi tiết app
SEARCH_REQ_PER_SEC = 0.7    # tìm kiếm bị Google giới hạn chặt hơn (bị 429 ở 3/giây)
MAX_RETRIES = 4
BACKOFF_BASE_SEC = 5
TIMEOUT_SEC = 30
