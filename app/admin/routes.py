# -*- coding: utf-8 -*-
"""管理员后台：针对整个系统的用户管理、商品管理、订单管理、悬赏管理、评价管理等。"""
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.admin import bp
from app.models import User, Product, Bounty, Order, Review, Message, ProductOffShelfLog, Report, CleanupLog


def check_admin():
    if not current_user.is_authenticated or current_user.role != 'admin':
        flash('您没有管理员权限！', 'danger')
        return False
    return True


def check_admin_or_service():
    """管理员或客服可访问（用于举报管理等客服需参与的功能）。"""
    if not current_user.is_authenticated or current_user.role not in ('admin', 'service'):
        flash('仅管理员或客服可访问', 'warning')
        return False
    return True


@bp.route('/dashboard')
@login_required
def dashboard():
    """系统概览：全局统计与快捷入口。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    user_count = User.query.count()
    seller_count = User.query.filter_by(role='seller').count()
    buyer_count = User.query.filter_by(role='buyer').count()
    product_count = Product.query.count()
    product_on_sale = Product.query.filter_by(status=1).count()
    order_count = Order.query.count()
    total_sales = db.session.query(db.func.sum(Order.price)).filter(Order.status == 3).scalar() or 0
    bounty_count = Bounty.query.count()
    bounty_pending = Bounty.query.filter_by(status=0).count()
    review_count = Review.query.count()
    message_count = Message.query.count()

    # 分类商品数（用于饼图）
    cat_counts = db.session.query(Product.category, db.func.count(Product.id)).group_by(Product.category).all()
    category_stats = [{'name': {'second': '二手闲置', 'creative': '校园文创', 'agri': '助农特产'}.get(c, c), 'value': n} for c, n in cat_counts]

    # 订单状态分布
    order_status_counts = db.session.query(Order.status, db.func.count(Order.id)).group_by(Order.status).all()

    recent_products = Product.query.order_by(Product.timestamp.desc()).limit(10).all()
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    recent_bounties = Bounty.query.order_by(Bounty.created_at.desc()).limit(8).all()
    recent_reviews = Review.query.order_by(Review.timestamp.desc()).limit(8).all()

    return render_template('admin_dashboard.html',
                           user_count=user_count,
                           seller_count=seller_count,
                           buyer_count=buyer_count,
                           product_count=product_count,
                           product_on_sale=product_on_sale,
                           order_count=order_count,
                           total_sales=round(float(total_sales), 2),
                           bounty_count=bounty_count,
                           bounty_pending=bounty_pending,
                           review_count=review_count,
                           message_count=message_count,
                           category_stats=category_stats,
                           order_status_counts=dict(order_status_counts),
                           recent_products=recent_products,
                           recent_orders=recent_orders,
                           recent_bounties=recent_bounties,
                           recent_reviews=recent_reviews)


@bp.route('/rebuild_vectors', methods=['POST'])
@login_required
def rebuild_vectors():
    """全量重建商品向量库（语义搜索用）。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))
    try:
        from app.vectors import rebuild_product_index
        def product_iter():
            for p in Product.query.all():
                yield (p.id, p.title, p.category, (p.attributes.get('desc') or '') or '')
        n = rebuild_product_index(product_iter())
        if n > 0:
            flash('商品向量库已重建，共 %d 条向量，语义搜索可用。' % n, 'success')
        else:
            flash('重建完成但未写入任何向量（共 0 条）。请检查：1) 配置中的 AI_API_KEY；2) 网络能否访问阿里云 Embedding 接口；3) AI_EMBEDDING_MODEL 是否正确（如 text-embedding-v2）。', 'warning')
    except Exception as e:
        flash('重建向量库失败：%s' % str(e), 'danger')
    return redirect(request.referrer or url_for('admin.dashboard'))


@bp.route('/users')
@login_required
def users():
    """用户管理：列表、角色筛选、关键词搜索、封禁。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    role_filter = request.args.get('role', '')
    q_arg = (request.args.get('q') or '').strip()
    from sqlalchemy import or_
    q = User.query
    if role_filter:
        q = q.filter_by(role=role_filter)
    if q_arg:
        q = q.filter(or_(User.username.contains(q_arg), User.email.contains(q_arg)))
    user_list = q.order_by(User.id).all()

    return render_template('admin_users.html', users=user_list, role_filter=role_filter, q_arg=q_arg)


@bp.route('/user/<int:id>')
@login_required
def user_detail(id):
    """管理员查看指定用户的全部个人资料（不含密码）。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))
    user = User.query.get_or_404(id)
    return render_template('admin_user_detail.html', user=user)


@bp.route('/user/<int:id>/toggle_student_verification', methods=['POST'])
@login_required
def toggle_student_verification(id):
    """管理员确认或取消用户的学生实名认证。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    user = User.query.get_or_404(id)
    if user.role in ('admin', 'service'):
        flash('管理员和客服账号不参与学生实名认证。', 'warning')
        return redirect(request.referrer or url_for('admin.user_detail', id=id))

    if user.is_student_verified:
        user.is_student_verified = False
        user.student_verified_at = None
        flash('已取消用户 %s 的学生认证。' % user.username, 'success')
    else:
        if not all([user.real_name, user.student_id, user.college]):
            flash('认证失败：用户必须先填写真实姓名、学号和学院。', 'warning')
            return redirect(request.referrer or url_for('admin.user_detail', id=id))
        user.is_student_verified = True
        user.student_verified_at = datetime.utcnow()
        flash('用户 %s 已通过学生实名认证。' % user.username, 'success')

    db.session.commit()
    return redirect(request.referrer or url_for('admin.user_detail', id=id))


@bp.route('/ban_user/<int:id>', methods=['POST'])
@login_required
def ban_user(id):
    """封禁用户（当前实现为删除账号，管理员不可封禁）。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    user = User.query.get_or_404(id)
    if user.role == 'admin':
        flash('不能封禁管理员！', 'warning')
    else:
        db.session.delete(user)
        db.session.commit()
        flash('用户 %s 已被封禁（账号已删除）' % user.username, 'success')

    return redirect(url_for('admin.users'))


def _get_service_user():
    return User.query.filter_by(role='service').first()


@bp.route('/chat_service', methods=['GET', 'POST'])
@login_required
def chat_service():
    """管理员与客服沟通。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))
    kefu = _get_service_user()
    if not kefu:
        flash('未配置客服账号', 'warning')
        return redirect(url_for('admin.dashboard'))
    messages = Message.query.filter(
        Message.product_id.is_(None),
        Message.bounty_id.is_(None),
        ((Message.sender_id == current_user.id) & (Message.receiver_id == kefu.id)) |
        ((Message.sender_id == kefu.id) & (Message.receiver_id == current_user.id))
    ).order_by(Message.created_at.asc()).all()
    for m in messages:
        if m.receiver_id == current_user.id and not m.is_read:
            m.is_read = True
    db.session.commit()
    from app.forms import MessageForm
    form = MessageForm()
    if form.validate_on_submit():
        msg = Message(
            sender_id=current_user.id,
            receiver_id=kefu.id,
            content=form.content.data.strip(),
            message_type='text',
            product_id=None,
            bounty_id=None
        )
        db.session.add(msg)
        db.session.commit()
        flash('已发送', 'success')
        return redirect(url_for('admin.chat_service'))
    return render_template('admin_chat_service.html', service_user=kefu, messages=messages, form=form)


@bp.route('/products')
@login_required
def products():
    """商品管理：列表、分类/状态筛选、关键词搜索，强制下架。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    category_filter = request.args.get('category', '')
    status_filter = request.args.get('status', '', type=str)
    q_arg = (request.args.get('q') or '').strip()

    q = Product.query
    if category_filter:
        q = q.filter_by(category=category_filter)
    if status_filter != '':
        try:
            q = q.filter_by(status=int(status_filter))
        except ValueError:
            pass
    if q_arg:
        q = q.filter(Product.title.contains(q_arg))
    product_list = q.order_by(Product.timestamp.desc()).all()

    return render_template('admin_products.html',
                           products=product_list,
                           category_filter=category_filter,
                           status_filter=status_filter,
                           q_arg=q_arg)


@bp.route('/delete_product/<int:id>', methods=['POST', 'GET'])
@login_required
def delete_product(id):
    """强制下架/删除商品。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    product = Product.query.get_or_404(id)
    title = product.title
    try:
        from app.vectors import remove_product_from_index
        remove_product_from_index(product.id)
    except Exception:
        pass
    db.session.delete(product)
    db.session.commit()
    flash('商品「%s」已强制下架/删除' % title, 'success')
    return redirect(request.referrer or url_for('admin.products'))


@bp.route('/auto_off_shelf', methods=['GET', 'POST'])
@login_required
def auto_off_shelf():
    """商品自动下架、悬赏自动关闭、订单超时提醒：执行入口与记录。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))
    if request.method == 'POST':
        action = request.form.get('action', 'product_off')
        dry_run = request.form.get('dry_run') == '1'
        try:
            if action == 'bounty_close':
                from app.tasks.bounty_close import run_bounty_auto_close
                count = run_bounty_auto_close(dry_run=dry_run)
                if dry_run:
                    flash('预览：将关闭 %d 个超时悬赏' % count, 'info')
                else:
                    flash('已执行悬赏自动关闭：%d 个' % count, 'success')
            elif action == 'order_timeout':
                from app.tasks.order_timeout import run_order_timeout_reminders
                ship_c, rec_c = run_order_timeout_reminders(dry_run=dry_run)
                if dry_run:
                    flash('预览：将发送 待发货提醒 %d 条、待收货提醒 %d 条' % (ship_c, rec_c), 'info')
                else:
                    flash('已发送超时提醒：待发货 %d 条、待收货 %d 条' % (ship_c, rec_c), 'success')
            elif action == 'report_restrict':
                from app.tasks.report_restrict import run_report_auto_restrict
                (n,) = run_report_auto_restrict(dry_run=dry_run)
                if dry_run:
                    flash('预览：将下架 %d 个被多次举报的商品' % n, 'info')
                else:
                    flash('举报自动处理完成：已下架 %d 个商品并通知管理员' % n, 'success')
            elif action == 'data_cleanup':
                from app.tasks.data_cleanup import run_data_cleanup
                n = run_data_cleanup(dry_run=dry_run)
                if dry_run:
                    flash('预览：将删除 %d 条已下架超期商品记录' % n, 'info')
                else:
                    flash('数据清理完成：已删除 %d 条记录并写入日志' % n, 'success')
            elif action == 'vector_sync':
                from app.tasks.data_cleanup import run_vector_sync
                add_n, rem_n = run_vector_sync(dry_run=dry_run)
                if dry_run:
                    flash('预览：将补建 %d 条、移除 %d 条向量' % (add_n, rem_n), 'info')
                else:
                    flash('向量库同步完成：补建 %d 条、移除 %d 条' % (add_n, rem_n), 'success')
            else:
                from app.tasks.auto_off_shelf import run_auto_off_shelf
                g_count, l_count, details = run_auto_off_shelf(dry_run=dry_run)
                if dry_run:
                    flash('预览：将下架 毕业 %d 件、长期未售出 %d 件' % (g_count, l_count), 'info')
                else:
                    flash('已执行自动下架：毕业 %d 件、长期未售出 %d 件' % (g_count, l_count), 'success')
        except Exception as e:
            flash('执行失败：%s' % str(e), 'danger')
        return redirect(url_for('admin.auto_off_shelf'))
    logs = ProductOffShelfLog.query.order_by(ProductOffShelfLog.created_at.desc()).limit(200).all()
    cleanup_logs = CleanupLog.query.order_by(CleanupLog.created_at.desc()).limit(50).all()
    return render_template('admin_auto_off_shelf.html', logs=logs, cleanup_logs=cleanup_logs)


@bp.route('/timeout_orders')
@login_required
def timeout_orders():
    """超时订单列表：待发货超时、待收货超时，便于催办与介入。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))
    from datetime import datetime, timedelta
    from flask import current_app
    now = datetime.utcnow()
    ship_days = current_app.config.get('ORDER_SHIP_DEADLINE_DAYS', 5)
    receive_days = current_app.config.get('ORDER_RECEIVE_DEADLINE_DAYS', 14)
    ship_cutoff = now - timedelta(days=ship_days)
    receive_cutoff = now - timedelta(days=receive_days)

    overdue_ship = []
    overdue_receive = []
    for o in Order.query.filter(Order.status.in_([1, 2])).all():
        if o.status == 1:
            ref = o.paid_at or o.created_at
            if ref and ref.replace(tzinfo=None) < ship_cutoff:
                o._timeout_type = 'ship'
                o._timeout_days = ship_days
                overdue_ship.append(o)
        elif o.status == 2 and o.shipped_at and o.shipped_at.replace(tzinfo=None) < receive_cutoff:
            o._timeout_type = 'receive'
            o._timeout_days = receive_days
            overdue_receive.append(o)

    return render_template('admin_timeout_orders.html',
                           overdue_ship=overdue_ship,
                           overdue_receive=overdue_receive,
                           ship_days=ship_days,
                           receive_days=receive_days)


@bp.route('/orders')
@login_required
def orders():
    """订单管理：全平台订单列表、状态筛选、订单号搜索。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    status_filter = request.args.get('status', '', type=str)
    order_no_arg = (request.args.get('order_no') or '').strip()
    q = Order.query
    if status_filter != '':
        try:
            q = q.filter_by(status=int(status_filter))
        except ValueError:
            pass
    if order_no_arg:
        q = q.filter(Order.order_no.contains(order_no_arg))
    order_list = q.order_by(Order.created_at.desc()).all()

    return render_template('admin_orders.html', orders=order_list, status_filter=status_filter, order_no_arg=order_no_arg)


@bp.route('/bounties')
@login_required
def bounties():
    """悬赏管理：全平台悬赏列表、状态筛选、强制关闭。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    status_filter = request.args.get('status', '', type=str)
    q = Bounty.query
    if status_filter != '':
        try:
            q = q.filter_by(status=int(status_filter))
        except ValueError:
            pass
    bounty_list = q.order_by(Bounty.created_at.desc()).all()

    return render_template('admin_bounties.html', bounties=bounty_list, status_filter=status_filter)


@bp.route('/close_bounty/<int:id>', methods=['POST'])
@login_required
def close_bounty(id):
    """管理员强制关闭/删除悬赏。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    bounty = Bounty.query.get_or_404(id)
    title = bounty.title
    db.session.delete(bounty)
    db.session.commit()
    flash('悬赏「%s」已强制关闭' % title, 'success')
    return redirect(request.referrer or url_for('admin.bounties'))


@bp.route('/reviews')
@login_required
def reviews():
    """评价管理：全平台评价列表、待复核筛选、删除违规评价。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    need_review_filter = request.args.get('need_review', '')
    q = Review.query
    if need_review_filter == '1':
        q = q.filter_by(need_review=True)
    review_list = q.order_by(Review.timestamp.desc()).limit(200).all()
    pending_review_count = Review.query.filter_by(need_review=True).count()
    return render_template('admin_reviews.html', reviews=review_list, need_review_filter=need_review_filter, pending_review_count=pending_review_count)


@bp.route('/reports')
@login_required
def reports():
    """举报管理：列表、状态筛选、标记已处理/驳回。管理员与客服均可访问。"""
    if not check_admin_or_service():
        return redirect(url_for('buyer.index'))

    status_filter = request.args.get('status', '')
    q = Report.query
    if status_filter:
        q = q.filter_by(status=status_filter)
    report_list = q.order_by(Report.created_at.desc()).limit(300).all()
    pending_count = Report.query.filter_by(status='pending').count()
    return render_template('admin_reports.html', reports=report_list, status_filter=status_filter, pending_count=pending_count)


@bp.route('/report/<int:id>/resolve', methods=['POST'])
@login_required
def report_resolve(id):
    """标记举报已处理。管理员与客服均可操作。"""
    if not check_admin_or_service():
        return redirect(url_for('buyer.index'))
    r = Report.query.get_or_404(id)
    r.status = 'reviewed'
    db.session.commit()
    flash('已标记为已处理', 'success')
    return redirect(request.referrer or url_for('admin.reports'))


@bp.route('/report/<int:id>/dismiss', methods=['POST'])
@login_required
def report_dismiss(id):
    """驳回举报。管理员与客服均可操作。"""
    if not check_admin_or_service():
        return redirect(url_for('buyer.index'))
    r = Report.query.get_or_404(id)
    r.status = 'dismissed'
    db.session.commit()
    flash('已驳回该举报', 'info')
    return redirect(request.referrer or url_for('admin.reports'))


@bp.route('/review/<int:id>/clear_flag', methods=['POST'])
@login_required
def review_clear_flag(id):
    """管理员标记评价已复核（取消待复核）。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))
    review = Review.query.get_or_404(id)
    review.need_review = False
    db.session.commit()
    flash('已标记为已复核', 'success')
    return redirect(request.referrer or url_for('admin.reviews'))


@bp.route('/delete_review/<int:id>', methods=['POST'])
@login_required
def delete_review(id):
    """管理员删除违规评价。"""
    if not check_admin():
        return redirect(url_for('buyer.index'))

    review = Review.query.get_or_404(id)
    db.session.delete(review)
    db.session.commit()
    flash('该条评价已删除', 'success')
    return redirect(request.referrer or url_for('admin.reviews'))
