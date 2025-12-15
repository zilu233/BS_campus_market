import os
import secrets
from flask import Blueprint, render_template, flash, redirect, url_for, request, current_app
from flask_login import current_user, login_user, logout_user, login_required
from app import db
from app.models import User, Item
from app.forms import LoginForm, RegistrationForm, ItemForm
from urllib.parse import urlparse

bp = Blueprint('main', __name__)

# --- 工具函数：保存图片 ---
def save_picture(form_picture):
    # 生成一个随机文件名，防止文件名冲突
    random_hex = secrets.token_hex(8)
    _, f_ext = os.path.splitext(form_picture.filename)
    picture_fn = random_hex + f_ext
    
    # 拼接保存路径：app/static/uploads/文件名
    picture_path = os.path.join(current_app.root_path, 'static/uploads', picture_fn)
    
    # 确保文件夹存在
    os.makedirs(os.path.dirname(picture_path), exist_ok=True)
    
    # 保存文件
    form_picture.save(picture_path)
    
    return picture_fn

@bp.route('/')
@bp.route('/index')
def index():
    # 查询所有商品，按时间倒序排列
    items = Item.query.order_by(Item.timestamp.desc()).all()
    return render_template('index.html', title='首页', items=items)

@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('恭喜，注册成功！请登录。', 'success')
        return redirect(url_for('main.login'))
    return render_template('register.html', title='注册', form=form)

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('用户名或密码错误', 'danger')
            return redirect(url_for('main.login'))
        login_user(user, remember=form.remember_me.data)
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            next_page = url_for('main.index')
        return redirect(next_page)
    return render_template('login.html', title='登录', form=form)

@bp.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('main.index'))

# --- 新增：发布商品路由 ---
@bp.route('/item/new', methods=['GET', 'POST'])
@login_required # 必须登录才能访问
def new_item():
    form = ItemForm()
    if form.validate_on_submit():
        picture_file = 'default.jpg' # 默认图片
        if form.picture.data:
            picture_file = save_picture(form.picture.data)
            
        item = Item(title=form.title.data, 
                    description=form.description.data,
                    price=float(form.price.data),
                    image_file=picture_file,
                    author=current_user)
        db.session.add(item)
        db.session.commit()
        flash('你的商品已发布！', 'success')
        return redirect(url_for('main.index'))
    return render_template('create_item.html', title='发布商品', form=form)

@bp.route('/item/<int:item_id>')
def item_detail(item_id):
    # 根据 ID 查商品，如果查不到自动返回 404 错误
    item = Item.query.get_or_404(item_id)
    return render_template('detail.html', title=item.title, item=item)

@bp.route('/user/<string:username>')
def user_posts(username):
    # 根据用户名查找用户，找不到则返回 404
    user = User.query.filter_by(username=username).first_or_404()
    # 获取该用户发布的所有商品
    items = Item.query.filter_by(author=user).order_by(Item.timestamp.desc()).all()
    return render_template('user_posts.html', user=user, items=items)