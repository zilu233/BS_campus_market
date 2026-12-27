# -*- coding: utf-8 -*-
"""客服工作台：用户反馈（工单状态/分类）、话术库、与管理员沟通。"""
from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.service import bp
from app.models import User, Message, ServiceConversation, QuickReply
from app.forms import MessageForm
from app.utils.upload import save_uploaded_image
from app.utils.chat import message_type_for


def _check_service():
    if not current_user.is_authenticated or current_user.role != 'service':
        flash('仅客服可访问', 'warning')
        return False
    return True


def _get_admin_user():
    return User.query.filter_by(role='admin').first()


@bp.route('/dashboard')
@login_required
def dashboard():
    """客服工作台：工单列表（按状态筛选）、统计、与管理员沟通、话术管理入口。"""
    if not _check_service():
        return redirect(url_for('buyer.index'))
    admin_user = _get_admin_user()
    status_filter = request.args.get('status', '')
    # 兼容旧数据：与客服有过消息但无工单记录的用户，自动补一条工单
    msgs = Message.query.filter(
        Message.product_id.is_(None),
        Message.bounty_id.is_(None),
        (Message.sender_id == current_user.id) | (Message.receiver_id == current_user.id)
    ).all()
    for m in msgs:
        other_id = m.receiver_id if m.sender_id == current_user.id else m.sender_id
        if not other_id or other_id == current_user.id or (admin_user and other_id == admin_user.id):
            continue
        if not ServiceConversation.query.filter_by(user_id=other_id).first():
            db.session.add(ServiceConversation(user_id=other_id, status='pending'))
    db.session.commit()
    # 所有有工单的用户（有 ServiceConversation 的 user_id）
    q = ServiceConversation.query
    if status_filter:
        q = q.filter_by(status=status_filter)
    convs = q.order_by(ServiceConversation.updated_at.desc()).all()
    user_ids = [c.user_id for c in convs]
    users = User.query.filter(User.id.in_(user_ids)).all() if user_ids else []
    user_map = {u.id: u for u in users}
    conv_map = {c.user_id: c for c in convs}
    # 未读数
    unread_counts = {}
    for uid in user_ids:
        c = Message.query.filter_by(sender_id=uid, receiver_id=current_user.id, is_read=False, product_id=None).count()
        if c > 0:
            unread_counts[uid] = c
    admin_unread = 0
    if admin_user:
        admin_unread = Message.query.filter_by(
            sender_id=admin_user.id, receiver_id=current_user.id, is_read=False
        ).filter(Message.product_id.is_(None)).count()
    # 统计
    all_convs = ServiceConversation.query.all()
    stats = {
        'pending': sum(1 for c in all_convs if c.status == 'pending'),
        'processing': sum(1 for c in all_convs if c.status == 'processing'),
        'resolved': sum(1 for c in all_convs if c.status == 'resolved'),
        'total': len(all_convs),
    }
    return render_template(
        'service_dashboard.html',
        users=users,
        user_map=user_map,
        conv_map=conv_map,
        unread_counts=unread_counts,
        admin_user=admin_user,
        admin_unread=admin_unread,
        status_filter=status_filter,
        stats=stats,
    )


@bp.route('/users')
@login_required
def user_list():
    """客服与任意用户对话：列出所有买家/卖家，支持搜索与分页，点击可发起对话。"""
    if not _check_service():
        return redirect(url_for('buyer.index'))
    q_arg = (request.args.get('q') or '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = 20
    query = User.query.filter(User.role.in_(['buyer', 'seller']))
    if q_arg:
        query = query.filter(User.username.ilike('%' + q_arg + '%'))
    pagination = query.order_by(User.id.asc()).paginate(page=page, per_page=per_page)
    users = pagination.items
    return render_template(
        'service_users.html',
        users=users,
        pagination=pagination,
        q=q_arg,
    )


@bp.route('/chat/user/<int:user_id>', methods=['GET', 'POST'])
@login_required
def chat_user(user_id):
    """与某用户的反馈对话：可更新工单状态、使用话术。"""
    if not _check_service():
        return redirect(url_for('buyer.index'))
    other = User.query.get_or_404(user_id)
    if other.role == 'admin':
        return redirect(url_for('service.chat_admin'))
    conv = ServiceConversation.query.filter_by(user_id=user_id).first()
    if not conv:
        conv = ServiceConversation(user_id=user_id, status='pending')
        db.session.add(conv)
        db.session.commit()
    # 更新状态（表单或 AJAX）
    if request.method == 'POST':
        new_status = request.form.get('ticket_status')
        if new_status in ('pending', 'processing', 'resolved'):
            conv.status = new_status
            db.session.commit()
        new_cat = request.form.get('ticket_category', '').strip()
        if new_cat in ('订单问题', '商品问题', '账号问题', '其他', ''):
            conv.category = new_cat if new_cat else None
            db.session.commit()
    messages = Message.query.filter(
        Message.product_id.is_(None),
        Message.bounty_id.is_(None),
        ((Message.sender_id == current_user.id) & (Message.receiver_id == other.id)) |
        ((Message.sender_id == other.id) & (Message.receiver_id == current_user.id))
    ).order_by(Message.created_at.asc()).all()
    for m in messages:
        if m.receiver_id == current_user.id and not m.is_read:
            m.is_read = True
    db.session.commit()
    form = MessageForm()
    if form.validate_on_submit():
        content = (form.content.data or '').strip()
        image_url = save_uploaded_image(request.files.get('image'), subdir='uploads/chat')
        if not content and not image_url:
            flash('请输入文字或选择图片', 'warning')
            return redirect(url_for('service.chat_user', user_id=user_id))
        msg = Message(
            sender_id=current_user.id,
            receiver_id=other.id,
            content=content or '[图片]',
            image_url=image_url,
            message_type=message_type_for(content, image_url),
            product_id=None,
            bounty_id=None
        )
        db.session.add(msg)
        db.session.commit()
        flash('回复已发送', 'success')
        return redirect(url_for('service.chat_user', user_id=user_id))
    quick_replies = QuickReply.query.order_by(QuickReply.sort_order, QuickReply.id).all()
    return render_template('service_chat_user.html', other=other, messages=messages, form=form, conv=conv, quick_replies=quick_replies)


@bp.route('/chat/user/<int:user_id>/status', methods=['POST'])
@login_required
def update_conversation_status(user_id):
    """AJAX 更新工单状态或分类。"""
    if not _check_service():
        return jsonify({'success': False})
    conv = ServiceConversation.query.filter_by(user_id=user_id).first()
    if not conv:
        return jsonify({'success': False})
    data = request.get_json() or {}
    if data.get('status') in ('pending', 'processing', 'resolved'):
        conv.status = data['status']
    if 'category' in data and data['category'] in ('', '订单问题', '商品问题', '账号问题', '其他'):
        conv.category = data['category'] or None
    db.session.commit()
    return jsonify({'success': True, 'status': conv.status, 'category': conv.category})


@bp.route('/chat/admin', methods=['GET', 'POST'])
@login_required
def chat_admin():
    """客服与管理员沟通。"""
    if not _check_service():
        return redirect(url_for('buyer.index'))
    admin_user = _get_admin_user()
    if not admin_user:
        flash('未配置管理员账号', 'warning')
        return redirect(url_for('service.dashboard'))
    messages = Message.query.filter(
        Message.product_id.is_(None),
        Message.bounty_id.is_(None),
        ((Message.sender_id == current_user.id) & (Message.receiver_id == admin_user.id)) |
        ((Message.sender_id == admin_user.id) & (Message.receiver_id == current_user.id))
    ).order_by(Message.created_at.asc()).all()
    for m in messages:
        if m.receiver_id == current_user.id and not m.is_read:
            m.is_read = True
    db.session.commit()
    form = MessageForm()
    if form.validate_on_submit():
        msg = Message(
            sender_id=current_user.id,
            receiver_id=admin_user.id,
            content=form.content.data.strip(),
            message_type='text',
            product_id=None,
            bounty_id=None
        )
        db.session.add(msg)
        db.session.commit()
        flash('已发送', 'success')
        return redirect(url_for('service.chat_admin'))
    return render_template('service_chat_admin.html', admin_user=admin_user, messages=messages, form=form)


# ---------- 话术库（快捷回复）----------
@bp.route('/quick_replies')
@login_required
def quick_replies_list():
    """话术管理列表。"""
    if not _check_service():
        return redirect(url_for('buyer.index'))
    items = QuickReply.query.order_by(QuickReply.sort_order, QuickReply.id).all()
    return render_template('service_quick_replies.html', items=items)


@bp.route('/quick_replies/add', methods=['GET', 'POST'])
@login_required
def quick_reply_add():
    """新增话术。"""
    if not _check_service():
        return redirect(url_for('buyer.index'))
    if request.method == 'POST':
        title = (request.form.get('title') or '').strip()
        content = (request.form.get('content') or '').strip()
        if not title or not content:
            flash('标题和内容不能为空', 'warning')
            return redirect(url_for('service.quick_reply_add'))
        item = QuickReply(title=title, content=content)
        db.session.add(item)
        db.session.commit()
        flash('话术已添加', 'success')
        return redirect(url_for('service.quick_replies_list'))
    return render_template('service_quick_reply_edit.html', item=None)


@bp.route('/quick_replies/<int:pk>/edit', methods=['GET', 'POST'])
@login_required
def quick_reply_edit(pk):
    """编辑话术。"""
    if not _check_service():
        return redirect(url_for('buyer.index'))
    item = QuickReply.query.get_or_404(pk)
    if request.method == 'POST':
        title = (request.form.get('title') or '').strip()
        content = (request.form.get('content') or '').strip()
        if not title or not content:
            flash('标题和内容不能为空', 'warning')
            return redirect(url_for('service.quick_reply_edit', pk=pk))
        item.title = title
        item.content = content
        db.session.commit()
        flash('话术已更新', 'success')
        return redirect(url_for('service.quick_replies_list'))
    return render_template('service_quick_reply_edit.html', item=item)


@bp.route('/quick_replies/<int:pk>/delete', methods=['POST'])
@login_required
def quick_reply_delete(pk):
    """删除话术。"""
    if not _check_service():
        return redirect(url_for('buyer.index'))
    item = QuickReply.query.get_or_404(pk)
    db.session.delete(item)
    db.session.commit()
    flash('话术已删除', 'success')
    return redirect(url_for('service.quick_replies_list'))
