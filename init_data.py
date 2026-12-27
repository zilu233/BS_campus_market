# init_data.py
from app import create_app, db
from app.models import User, Product, Bounty, Order, Favorite, Cart, Message, BrowsingHistory, QuickReply
import random

app = create_app()

with app.app_context():
    db.create_all()
    
    # 为已有 users 表补充个人资料列（若不存在）
    try:
        from sqlalchemy import text
        conn = db.session.connection()
        r = conn.execute(text("PRAGMA table_info(users)"))
        cols = [row[1] for row in r.fetchall()]
        for col, spec in [
            ('real_name', 'VARCHAR(64)'),
            ('phone', 'VARCHAR(20)'),
            ('student_id', 'VARCHAR(32)'),
            ('address', 'VARCHAR(200)'),
            ('bio', 'VARCHAR(500)'),
            ('enrollment_year', 'INTEGER'),
            ('graduation_year', 'INTEGER'),
            ('college', 'VARCHAR(80)'),
            ('major', 'VARCHAR(80)'),
            ('student_type', 'VARCHAR(20)'),
            ('created_at', 'DATETIME'),
            ('is_student_verified', 'BOOLEAN NOT NULL DEFAULT 0'),
            ('student_verified_at', 'DATETIME'),
        ]:
            if col not in cols:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {col} {spec}"))
                db.session.commit()
    except Exception as e:
        print("⚠️ 用户表迁移跳过（可忽略）:", e)
    # 商品表：自动下架原因与时间
    try:
        from sqlalchemy import text
        conn = db.session.connection()
        r = conn.execute(text("PRAGMA table_info(products)"))
        cols = [row[1] for row in r.fetchall()]
        for col, spec in [
            ('off_shelf_reason', 'VARCHAR(32)'),
            ('off_shelf_at', 'DATETIME'),
        ]:
            if col not in cols:
                conn.execute(text(f"ALTER TABLE products ADD COLUMN {col} {spec}"))
                db.session.commit()
    except Exception as e:
        print("⚠️ 商品表迁移跳过（可忽略）:", e)
    # 评价表：待复核标记
    try:
        from sqlalchemy import text
        conn = db.session.connection()
        r = conn.execute(text("PRAGMA table_info(reviews)"))
        cols = [row[1] for row in r.fetchall()]
        if 'need_review' not in cols:
            conn.execute(text("ALTER TABLE reviews ADD COLUMN need_review BOOLEAN DEFAULT 0"))
            db.session.commit()
    except Exception as e:
        print("⚠️ 评价表迁移跳过（可忽略）:", e)
    
    # 1. 创建用户（密码均为 123456，admin 为 admin888）
    if not User.query.filter_by(username='seller1').first():
        u1 = User(username='seller1', role='seller', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Annie')
        u1.set_password('123456')
        u2 = User(username='seller2', role='seller', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Bob')
        u2.set_password('123456')
        u3 = User(username='seller3', role='seller', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Carol')
        u3.set_password('123456')
        u4 = User(username='seller4', role='seller', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Dan')
        u4.set_password('123456')
        u5 = User(username='buyer1', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Charlie')
        u5.set_password('123456')
        u6 = User(username='buyer2', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Dave')
        u6.set_password('123456')
        u7 = User(username='buyer3', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Eve')
        u7.set_password('123456')
        u8 = User(username='buyer4', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Frank')
        u8.set_password('123456')
        u9 = User(username='buyer5', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Grace')
        u9.set_password('123456')
        u10 = User(username='alice', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Alice')
        u10.set_password('123456')
        u11 = User(username='bob', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Bob2')
        u11.set_password('123456')
        u12 = User(username='carol', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Carol2')
        u12.set_password('123456')
        u13 = User(username='david', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=David')
        u13.set_password('123456')
        u14 = User(username='emma', role='buyer', avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Emma')
        u14.set_password('123456')
        u_admin = User(username='admin', role='admin', email='admin@suda.edu.cn',
             avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Admin')
        u_admin.set_password('admin888')
        u_kefu = User(username='kefu', role='service', email='kefu@campusmarket.edu.cn',
             avatar='https://api.dicebear.com/7.x/avataaars/svg?seed=Service')
        u_kefu.set_password('123456')
        db.session.add_all([u1, u2, u3, u4, u5, u6, u7, u8, u9, u10, u11, u12, u13, u14, u_admin, u_kefu])
        db.session.commit()
        print("✅ 用户创建成功（密码均为 123456，admin 为 admin888）:")
        print("   卖家: seller1, seller2, seller3, seller4")
        print("   买家: buyer1~5, alice, bob, carol, david, emma")
        print("   管理员: admin/admin888  客服: kefu/123456")
    # 2. 创建商品数据：原有 PRODUCTS + 天猫/淘宝 CSV 全部有效数据
    from data.products_data import PRODUCTS
    from data.products_from_csv import PRODUCTS_FROM_CSV
    products_data = PRODUCTS + PRODUCTS_FROM_CSV

    sellers = [
        User.query.filter_by(username='seller1').first(),
        User.query.filter_by(username='seller2').first(),
        User.query.filter_by(username='seller3').first(),
        User.query.filter_by(username='seller4').first(),
    ]
    sellers = [s for s in sellers if s is not None]
    if not sellers:
        sellers = [User.query.filter_by(role='seller').first()]
    
    for i, product_data in enumerate(products_data):
        owner = sellers[i % len(sellers)]
        
        existing = Product.query.filter_by(title=product_data['title'], seller_id=owner.id).first()
        if not existing:
            p = Product(
                title=product_data['title'],
                price=product_data['price'],
                category=product_data['category'],
                seller_id=owner.id,
                image_url=product_data['image'],
                attributes={'desc': product_data['desc']}
            )
            db.session.add(p)
    
    # 3. 创建悬赏数据
    buyer = User.query.filter_by(username='buyer1').first()
    bounties = [
        {'title': '急求二手电动车', 'budget': 500, 'desc': '要求电池耐用，能跑20公里以上'},
        {'title': '寻找考研数学辅导老师', 'budget': 300, 'desc': '需要数学系学长学姐，一周2-3次'},
        {'title': '求购机械键盘', 'budget': 200, 'desc': '青轴或茶轴，品牌不限'}
    ]
    
    for bounty_data in bounties:
        existing = Bounty.query.filter_by(title=bounty_data['title']).first()
        if not existing:
            b = Bounty(
                title=bounty_data['title'],
                budget=bounty_data['budget'],
                desc=bounty_data['desc'],
                user_id=buyer.id
            )
            db.session.add(b)
    
    # 4. 默认客服话术（若尚无话术）
    if QuickReply.query.count() == 0:
        for title, content in [
            ('问候语', '您好，请问有什么可以帮您？'),
            ('已收到反馈', '您的反馈我们已收到，会尽快为您处理，请稍候。'),
            ('感谢语', '感谢您的理解与支持，祝您生活愉快！'),
            ('引导补充', '为了更快处理您的问题，请补充一下具体情况（如订单号、商品名等）。'),
        ]:
            db.session.add(QuickReply(title=title, content=content))
        print("✅ 已添加默认客服话术")
    
    db.session.commit()
    print("✅ 演示数据填充完毕！")
    print("📊 商品数量:", Product.query.count())
    print("👥 用户数量:", User.query.count())
    print("💰 悬赏数量:", Bounty.query.count())

    # 构建商品向量库（语义搜索），需配置 AI Embedding 且网络可用
    try:
        from app.vectors import rebuild_product_index
        def _product_iter():
            for p in Product.query.all():
                yield (p.id, p.title, p.category, (p.attributes.get('desc') or '') or '')
        n = rebuild_product_index(_product_iter())
        if n > 0:
            print("✅ 商品向量库已构建，共 %d 条，语义搜索可用。" % n)
        else:
            print("⚠️ 向量库未写入任何向量（Embedding 未成功）。请检查 config 中 AI_API_KEY 与网络，或登录管理员后台点击「重建向量库」。")
    except Exception as e:
        print("⚠️ 向量库构建跳过（需配置 AI Embedding 或网络）：", e)
