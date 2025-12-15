from datetime import datetime
from app import db, login
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

# UserMixin 帮助我们需要实现 Flask-Login 要求的方法（如 is_authenticated）
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True)
    email = db.Column(db.String(120), index=True, unique=True)
    password_hash = db.Column(db.String(128))
    # 建立与商品的一对多关系：一个用户可以发布多个商品
    items = db.relationship('Item', backref='author', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'

# 这是 Flask-Login 加载用户的回调函数
@login.user_loader
def load_user(id):
    return User.query.get(int(id))

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140))
    description = db.Column(db.Text) # 商品详细描述
    price = db.Column(db.Float)      # 价格
    image_file = db.Column(db.String(100), nullable=False, default='default.jpg') # 图片文件名
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id')) # 外键关联用户

    def __repr__(self):
        return f'<Item {self.title}>'