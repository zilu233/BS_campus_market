from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db, login
import json

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True)
    password_hash = db.Column(db.String(128))
    email = db.Column(db.String(120), index=True)
    role = db.Column(db.String(20), default='buyer')
    avatar = db.Column(db.String(256), default='https://api.dicebear.com/7.x/notionists/svg?seed=Felix')
    
    # 个人资料（管理员可查看全部）
    real_name = db.Column(db.String(64), nullable=True)   # 真实姓名
    phone = db.Column(db.String(20), nullable=True)       # 手机号
    student_id = db.Column(db.String(32), nullable=True)   # 学号
    address = db.Column(db.String(200), nullable=True)     # 地址
    bio = db.Column(db.String(500), nullable=True)        # 个人简介
    # 校园学生信息
    enrollment_year = db.Column(db.Integer, nullable=True)  # 入学年份
    graduation_year = db.Column(db.Integer, nullable=True)  # 毕业年份
    college = db.Column(db.String(80), nullable=True)      # 学院
    major = db.Column(db.String(80), nullable=True)        # 专业
    student_type = db.Column(db.String(20), nullable=True) # 学历：undergrad/master/doctor/other
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=True)  # 注册时间
    is_student_verified = db.Column(db.Boolean, default=False, nullable=False)  # 学生实名认证状态
    student_verified_at = db.Column(db.DateTime, nullable=True)  # 管理员认证时间
    
    # 信誉分
    credit_score = db.Column(db.Integer, default=100)
    
    # 🔥 修复点：明确指定外键
    reviews_received = db.relationship(
        'Review', 
        foreign_keys='Review.seller_id', 
        backref='seller', 
        lazy='dynamic'
    )
    
    # 订单关系
    orders_bought = db.relationship('Order', foreign_keys='Order.buyer_id', backref='buyer', lazy='dynamic')
    orders_sold = db.relationship('Order', foreign_keys='Order.seller_id', backref='seller', lazy='dynamic')
    
    # 收藏关系
    favorites = db.relationship('Favorite', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    # 购物车关系
    cart_items = db.relationship('Cart', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def average_rating(self):
        reviews = self.reviews_received.all()
        if not reviews: return 5.0
        return round(sum([r.rating for r in reviews]) / len(reviews), 1)

@login.user_loader
def load_user(id):
    return User.query.get(int(id))

class Product(db.Model):
    CONDITION_LABELS = {
        'new': '全新未使用',
        'like_new': '九成新',
        'good': '八成新',
        'used': '七成新及以下',
    }
    TRADE_METHOD_LABELS = {
        'meetup': '线下面交',
        'shipping': '邮寄',
        'negotiable': '双方协商',
    }
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    title = db.Column(db.String(128))
    price = db.Column(db.Float)
    image_url = db.Column(db.String(256))
    category = db.Column(db.String(20))
    status = db.Column(db.Integer, default=1)
    # 自动下架原因与时间：graduation=发布人毕业, long_unsold=长期未售出，空为手动下架
    off_shelf_reason = db.Column(db.String(32), nullable=True)
    off_shelf_at = db.Column(db.DateTime, nullable=True)
    _attributes = db.Column('attributes', db.Text, default='{}')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    seller = db.relationship('User', foreign_keys=[seller_id], backref='products')
    reviews = db.relationship('Review', backref='product', lazy='dynamic')
    favorites = db.relationship('Favorite', backref='product', lazy='dynamic', cascade='all, delete-orphan')
    orders = db.relationship('Order', backref='product', lazy='dynamic')
    cart_items = db.relationship('Cart', backref='product', lazy='dynamic', cascade='all, delete-orphan')

    @property
    def attributes(self):
        return json.loads(self._attributes)
    @attributes.setter
    def attributes(self, value):
        self._attributes = json.dumps(value)

    @property
    def condition_text(self):
        return self.CONDITION_LABELS.get(self.attributes.get('condition'), '未注明')

    @property
    def trade_method_text(self):
        return self.TRADE_METHOD_LABELS.get(self.attributes.get('trade_method'), '未注明')

class Bounty(db.Model):
    """悬赏模型 - 增强版"""
    __tablename__ = 'bounties'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))  # 发布悬赏的人
    title = db.Column(db.String(128))
    budget = db.Column(db.Float)
    desc = db.Column(db.Text)
    status = db.Column(db.Integer, default=0)  # 0:待接单 1:沟通中 2:已完成 3:已取消
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 接单相关字段
    accepter_id = db.Column(db.Integer, db.ForeignKey('users.id'))  # 接单人
    accepted_at = db.Column(db.DateTime)  # 接单时间
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'))  # 关联的订单
    
    author = db.relationship('User', foreign_keys=[user_id], backref='posted_bounties')
    accepter = db.relationship('User', foreign_keys=[accepter_id], backref='accepted_bounties')
    
    def status_text(self):
        status_map = {0: '待接单', 1: '沟通中', 2: '已完成', 3: '已取消'}
        return status_map.get(self.status, '未知')

    def applicant_count(self):
        return self.applicants.filter_by(status='pending').count() if hasattr(self, 'applicants') else 0


class BountyApplicant(db.Model):
    """悬赏响应：多人可同时申请，由发布者选定一人成交。"""
    __tablename__ = 'bounty_applicants'
    id = db.Column(db.Integer, primary_key=True)
    bounty_id = db.Column(db.Integer, db.ForeignKey('bounties.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=True)
    message = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='pending')  # pending / selected / rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bounty = db.relationship('Bounty', backref=db.backref('applicants', lazy='dynamic', cascade='all, delete-orphan'))
    user = db.relationship('User', foreign_keys=[user_id])
    product = db.relationship('Product')

    __table_args__ = (db.UniqueConstraint('bounty_id', 'user_id', name='uq_bounty_applicant'),)

    def status_text(self):
        return {'pending': '待选择', 'selected': '已选中', 'rejected': '未选中'}.get(self.status, self.status)

class Review(db.Model):
    __tablename__ = 'reviews'
    id = db.Column(db.Integer, primary_key=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'))
    
    rating = db.Column(db.Integer)
    content = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    need_review = db.Column(db.Boolean, default=False)  # 待人工复核（敏感词等）
    
    # 这里的 relationship 保持不变，因为指定了 foreign_keys=[buyer_id]
    buyer = db.relationship('User', foreign_keys=[buyer_id], backref='reviews_written')

class Order(db.Model):
    """订单模型"""
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    order_no = db.Column(db.String(32), unique=True, index=True)  # 订单号
    buyer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'))
    
    price = db.Column(db.Float)  # 订单价格
    status = db.Column(db.Integer, default=0)  # 0:待付款 1:待发货 2:待收货 3:已完成 4:已取消
    address = db.Column(db.String(256))  # 收货地址
    contact = db.Column(db.String(64))  # 联系方式
    
    # 新增：标记是否为悬赏订单
    is_bounty_order = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime)  # 付款时间
    shipped_at = db.Column(db.DateTime)  # 发货时间
    completed_at = db.Column(db.DateTime)  # 完成时间
    
    def status_text(self):
        status_map = {0: '待付款', 1: '待发货', 2: '待收货', 3: '已完成', 4: '已取消'}
        return status_map.get(self.status, '未知')

class Favorite(db.Model):
    """收藏模型"""
    __tablename__ = 'favorites'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'product_id', name='unique_favorite'),)

class Cart(db.Model):
    """购物车模型"""
    __tablename__ = 'carts'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'))
    quantity = db.Column(db.Integer, default=1)  # 商品数量
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'product_id', name='unique_cart_item'),)

class Message(db.Model):
    """买家卖家沟通消息模型；product_id/bounty_id 为空时表示客服反馈或客服-管理员沟通"""
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=True)
    bounty_id = db.Column(db.Integer, db.ForeignKey('bounties.id'), nullable=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    receiver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    content = db.Column(db.Text)
    image_url = db.Column(db.String(256), nullable=True)  # 聊天图片
    message_type = db.Column(db.String(20), default='text')  # text, price_offer, image, system
    offer_price = db.Column(db.Float)  # 议价金额
    is_read = db.Column(db.Boolean, default=False)  # 是否已读
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    product = db.relationship('Product', backref='messages')
    bounty = db.relationship('Bounty', backref='messages')  # 新增：悬赏消息关系
    sender = db.relationship('User', foreign_keys=[sender_id], backref='sent_messages')
    receiver = db.relationship('User', foreign_keys=[receiver_id], backref='received_messages')


class ServiceConversation(db.Model):
    """用户与客服的反馈会话（工单）：一个用户一条记录，客服可更新状态与分类。"""
    __tablename__ = 'service_conversations'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)  # 反馈用户（买家/卖家）
    status = db.Column(db.String(20), default='pending')   # pending / processing / resolved
    category = db.Column(db.String(40), nullable=True)      # 订单问题/商品问题/账号问题/其他
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    user = db.relationship('User', backref='service_conversation')


class QuickReply(db.Model):
    """客服话术库：快捷回复内容，客服可增删改。"""
    __tablename__ = 'quick_replies'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(80), nullable=False)   # 话术标题，便于选择
    content = db.Column(db.Text, nullable=False)        # 回复内容
    sort_order = db.Column(db.Integer, default=0)       # 排序
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ProductOffShelfLog(db.Model):
    """自动下架记录，供管理员统计与审计。"""
    __tablename__ = 'product_off_shelf_logs'
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=True)  # 商品可能后被删除
    product_title = db.Column(db.String(128), nullable=True)
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    reason = db.Column(db.String(32), nullable=False)  # graduation / long_unsold
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    seller = db.relationship('User', foreign_keys=[seller_id])


class Report(db.Model):
    """举报：用户举报商品/评价/用户。"""
    __tablename__ = 'reports'
    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    target_type = db.Column(db.String(20), nullable=False)  # product / review / user
    target_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(20), default='pending')  # pending / reviewed / dismissed
    need_review = db.Column(db.Boolean, default=False)   # 待人工复核
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reporter = db.relationship('User', foreign_keys=[reporter_id])


class CleanupLog(db.Model):
    """数据清理与向量同步日志，供管理员审计。"""
    __tablename__ = 'cleanup_logs'
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(40), nullable=False)   # product_cleanup / vector_sync
    detail = db.Column(db.Text, nullable=True)           # JSON 或摘要
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class BrowsingHistory(db.Model):
    """浏览历史模型"""
    __tablename__ = 'browsing_history'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'))
    viewed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='browsing_history')
    product = db.relationship('Product', backref='browsing_records')
    
    __table_args__ = (db.Index('idx_user_viewed', 'user_id', 'viewed_at'),)


# ---------- 知识图谱（检索增强：概念、同义/上下位、商品-概念关联） ----------
class Concept(db.Model):
    """检索概念/标签：考研、教材、耳机、显示器等，用于查询扩展与实体链接。"""
    __tablename__ = 'concepts'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ConceptRelation(db.Model):
    """概念间关系：同义(synonym)、上位(upper)。用于查询扩展。"""
    __tablename__ = 'concept_relations'
    id = db.Column(db.Integer, primary_key=True)
    source_id = db.Column(db.Integer, db.ForeignKey('concepts.id'), nullable=False)
    target_id = db.Column(db.Integer, db.ForeignKey('concepts.id'), nullable=False)
    relation_type = db.Column(db.String(20), nullable=False)  # synonym, upper
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    source = db.relationship('Concept', foreign_keys=[source_id])
    target = db.relationship('Concept', foreign_keys=[target_id])
    __table_args__ = (db.UniqueConstraint('source_id', 'target_id', 'relation_type', name='uq_concept_relation'),)


class ProductConcept(db.Model):
    """商品与概念多对多：商品关联哪些概念，用于按概念召回与可解释。"""
    __tablename__ = 'product_concepts'
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), primary_key=True)
    concept_id = db.Column(db.Integer, db.ForeignKey('concepts.id'), primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    product = db.relationship('Product', backref=db.backref('product_concepts', cascade='all, delete-orphan'))
    concept = db.relationship('Concept', backref=db.backref('product_concepts', cascade='all, delete-orphan'))
