import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    # 这是一个密钥，用于加密Session，实际项目中应该很复杂，这里随便写
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'you-will-never-guess'
    
    # 数据库配置：使用 SQLite，文件会生成在项目目录下叫 app.db
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False