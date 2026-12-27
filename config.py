import os
basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'suzhou-university-capstone-secret'
    # 使用 SQLite 方便演示，无需安装 MySQL
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'market.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # 图片上传配置
    UPLOAD_FOLDER = os.path.join(basedir, 'app', 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB limit

    # AI 功能（阿里云 DashScope）
    AI_API_KEY = os.environ.get('AI_API_KEY') or ''
    AI_BASE_URL = os.environ.get('AI_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    AI_MODEL = os.environ.get('AI_MODEL') or 'qwen-turbo'
    AI_MAX_TOKENS = int(os.environ.get('AI_MAX_TOKENS') or 256)
    # 语义搜索：向量化模型（与 DashScope 兼容）
    AI_EMBEDDING_MODEL = os.environ.get('AI_EMBEDDING_MODEL') or 'text-embedding-v2'
    AI_EMBEDDING_DIM = int(os.environ.get('AI_EMBEDDING_DIM') or 1536)
    # 语义检索：相似度阈值，仅展示 score >= 该值的结果（0~1，建议 0.45~0.6）
    AI_SEMANTIC_SCORE_THRESHOLD = float(os.environ.get('AI_SEMANTIC_SCORE_THRESHOLD') or 0.5)
    # 语义检索：阈值过滤后若不足该条数，则至少展示前 N 条（避免结果为空）
    AI_SEMANTIC_MIN_RESULTS = int(os.environ.get('AI_SEMANTIC_MIN_RESULTS') or 5)
    # 语义检索：单次向量检索最多取多少条（多子查询时每条子查询取 top_k_per_query）
    AI_SEMANTIC_TOP_K = int(os.environ.get('AI_SEMANTIC_TOP_K') or 60)
    # 向量库持久化目录（Chroma）
    CHROMA_DATA_DIR = os.path.join(basedir, 'chroma_data')
    # 商品自动下架：长时间未售出天数（无人下单且无人加购）
    AUTO_OFF_DAYS = int(os.environ.get('AUTO_OFF_DAYS') or 180)
    # 悬赏自动关闭：超过 N 天未被接单则关闭
    BOUNTY_AUTO_CLOSE_DAYS = int(os.environ.get('BOUNTY_AUTO_CLOSE_DAYS') or 90)
    # 订单超时：付款后 N 天内未发货提醒卖家；发货后 M 天内未收货提醒买家
    ORDER_SHIP_DEADLINE_DAYS = int(os.environ.get('ORDER_SHIP_DEADLINE_DAYS') or 5)
    ORDER_RECEIVE_DEADLINE_DAYS = int(os.environ.get('ORDER_RECEIVE_DEADLINE_DAYS') or 14)
    # 评价/举报：敏感词（命中则标记待人工复核）
    SENSITIVE_WORDS = ['违禁', '广告', '欺诈', '假货', '引流', '加微信', 'qq', 'vx', '代刷']
    # 举报自动处理：同一对象被举报次数达到该值则自动下架商品并通知管理员
    REPORT_AUTO_RESTRICT_COUNT = int(os.environ.get('REPORT_AUTO_RESTRICT_COUNT') or 3)
    # 数据清理：下架超过该天数的商品可被清理（保留日志）
    AI_BOUNTY_MATCH_TOP_K = int(os.environ.get('AI_BOUNTY_MATCH_TOP_K') or 5)
    AI_BOUNTY_MATCH_PRICE_RATIO = float(os.environ.get('AI_BOUNTY_MATCH_PRICE_RATIO') or 1.25)