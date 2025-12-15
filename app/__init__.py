from flask import Flask
from config import Config
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

# 初始化插件
db = SQLAlchemy()
login = LoginManager()
login.login_view = 'login'

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login.init_app(app)

    # --- 修改重点开始 ---
    # 注册蓝图
    from app.routes import bp as main_bp
    app.register_blueprint(main_bp)
    # --- 修改重点结束 ---
    
    with app.app_context():
        # 创建数据库表
        db.create_all()

    return app