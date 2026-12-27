from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from config import Config

try:
    from flask_migrate import Migrate
    migrate = Migrate()
except ImportError:
    migrate = None  # 未安装 flask-migrate 时仍可运行，用 db.create_all() 建表

# 初始化插件
db = SQLAlchemy()
login = LoginManager()
login.login_view = 'auth.login'
csrf = CSRFProtect()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    if migrate is not None:
        migrate.init_app(app, db)
    login.init_app(app)
    csrf.init_app(app)

    with app.app_context():
        from app.migrations import ensure_schema
        ensure_schema(db)

    # 注册蓝图
    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from app.buyer import bp as buyer_bp
    app.register_blueprint(buyer_bp)

    from app.seller import bp as seller_bp
    app.register_blueprint(seller_bp, url_prefix='/seller')

    from app.admin import bp as admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')

    from app.service import bp as service_bp
    app.register_blueprint(service_bp, url_prefix='/service')

    @app.context_processor
    def inject_todo_summary():
        """为模板注入待办聚合：未读消息、待发货/待收货、待处理悬赏、超时订单数等。"""
        from flask_login import current_user
        from app.models import Message, Order, Bounty
        from datetime import datetime, timedelta
        out = {
            'todo_unread': 0,
            'todo_pending_ship': 0,
            'todo_pending_receive': 0,
            'todo_pending_bounties': 0,
            'todo_timeout_orders': 0,
            'todo_pending_reports': 0,
        }
        if not current_user.is_authenticated:
            return out
        out['todo_unread'] = Message.query.filter_by(receiver_id=current_user.id, is_read=False).count()
        if current_user.role == 'seller':
            out['todo_pending_ship'] = Order.query.filter_by(seller_id=current_user.id, status=1).count()
        if current_user.role == 'buyer':
            out['todo_pending_receive'] = Order.query.filter_by(buyer_id=current_user.id, status=2).count()
        if current_user.role == 'admin':
            from app.models import Report
            out['todo_pending_bounties'] = Bounty.query.filter_by(status=0).count()
            out['todo_pending_reports'] = Report.query.filter_by(status='pending').count()
            ship_days = app.config.get('ORDER_SHIP_DEADLINE_DAYS', 5)
            rec_days = app.config.get('ORDER_RECEIVE_DEADLINE_DAYS', 14)
            now = datetime.utcnow()
            ship_cutoff = now - timedelta(days=ship_days)
            rec_cutoff = now - timedelta(days=rec_days)
            for o in Order.query.filter(Order.status.in_([1, 2])).all():
                if o.status == 1:
                    ref = o.paid_at or o.created_at
                    if ref and ref.replace(tzinfo=None) < ship_cutoff:
                        out['todo_timeout_orders'] += 1
                elif o.status == 2 and o.shipped_at and o.shipped_at.replace(tzinfo=None) < rec_cutoff:
                    out['todo_timeout_orders'] += 1
        return out

    @app.cli.command('auto-off-shelf')
    def auto_off_shelf_cmd():
        """执行商品自动下架（毕业 + 长期未售出）。"""
        with app.app_context():
            from app.tasks.auto_off_shelf import run_auto_off_shelf
            g_count, l_count, _ = run_auto_off_shelf(dry_run=False)
            print('自动下架完成：毕业 %d 件，长期未售出 %d 件' % (g_count, l_count))

    @app.cli.command('bounty-close')
    def bounty_close_cmd():
        """执行悬赏自动关闭（超时未接单）。"""
        with app.app_context():
            from app.tasks.bounty_close import run_bounty_auto_close
            n = run_bounty_auto_close(dry_run=False)
            print('悬赏自动关闭完成：%d 个' % n)

    @app.cli.command('order-timeout-remind')
    def order_timeout_cmd():
        """发送订单超时提醒（待发货/待收货）。"""
        with app.app_context():
            from app.tasks.order_timeout import run_order_timeout_reminders
            a, b = run_order_timeout_reminders(dry_run=False)
            print('超时提醒已发送：待发货 %d 条，待收货 %d 条' % (a, b))

    @app.cli.command('report-restrict')
    def report_restrict_cmd():
        """执行举报自动处理（多次被举报商品下架）。"""
        with app.app_context():
            from app.tasks.report_restrict import run_report_auto_restrict
            (n,) = run_report_auto_restrict(dry_run=False)
            print('举报自动处理完成：下架 %d 个商品' % n)

    @app.cli.command('data-cleanup')
    def data_cleanup_cmd():
        """执行数据清理（删除下架超期商品）。"""
        with app.app_context():
            from app.tasks.data_cleanup import run_data_cleanup
            n = run_data_cleanup(dry_run=False)
            print('数据清理完成：删除 %d 条记录' % n)

    @app.cli.command('vector-sync')
    def vector_sync_cmd():
        """执行向量库与在售商品同步。"""
        with app.app_context():
            from app.tasks.data_cleanup import run_vector_sync
            a, r = run_vector_sync(dry_run=False)
            print('向量同步完成：补建 %d 条，移除 %d 条' % (a, r))

    @app.cli.command('kg-seed')
    def kg_seed_cmd():
        """初始化知识图谱：概念与同义/上下位关系。"""
        with app.app_context():
            from app.kg import seed_kg
            c, r = seed_kg()
            print('知识图谱种子写入完成：概念 %d 个，关系 %d 条' % (c, r))

    @app.cli.command('kg-sync')
    def kg_sync_cmd():
        """根据商品标题与描述同步商品-概念关联。"""
        with app.app_context():
            from app.kg import sync_product_concepts
            n = sync_product_concepts()
            print('商品-概念关联同步完成：%d 个商品已关联概念' % n)

    return app

