# -*- coding: utf-8 -*-
"""商品自动下架：发布人毕业、长时间未售出。执行动作：下架、向量库移除、通知卖家与购物车用户、写日志。"""
from datetime import datetime, timedelta

from app import db
from app.models import User, Product, Order, Cart, Message, ProductOffShelfLog


def run_auto_off_shelf(dry_run=False):
    """
    执行自动下架逻辑。
    - 触发1：发布人已毕业（graduation_year 已到期）→ 名下在售商品下架
    - 触发2：超过 N 天无人下单且无人加购 → 下架
    返回 (graduation_count, long_unsold_count, details_list)。
    """
    from flask import current_app
    now = datetime.utcnow()
    current_year = now.year
    auto_off_days = current_app.config.get('AUTO_OFF_DAYS', 180)
    admin_user = User.query.filter_by(role='admin').first()
    sender_id = admin_user.id if admin_user else None  # 系统通知以管理员身份发送

    details = []
    graduation_count = 0
    long_unsold_count = 0

    # ---------- 1. 毕业下架：graduation_year 已到期用户的在售商品 ----------
    graduated_user_ids = [
        u.id for u in User.query.filter(
            User.graduation_year.isnot(None),
            User.graduation_year < current_year
        ).all()
    ]
    if graduated_user_ids:
        products_graduation = Product.query.filter(
            Product.seller_id.in_(graduated_user_ids),
            Product.status == 1
        ).all()
        for product in products_graduation:
            if not dry_run:
                _do_off_shelf(product, 'graduation', now, sender_id, details)
            else:
                details.append({'title': product.title, 'reason': 'graduation', 'seller': product.seller.username if product.seller else '-'})
            graduation_count += 1

    # ---------- 2. 长期未售出：超过 N 天无订单、无加购 ----------
    # 每个在售商品的“最后活动时间”= max(上架时间, 最后订单时间, 最后加购时间)
    products_on_sale = Product.query.filter_by(status=1).all()
    cutoff = now - timedelta(days=auto_off_days)
    for product in products_on_sale:
        if product.seller_id in graduated_user_ids:
            continue  # 上面已处理
        last_order = Order.query.filter_by(product_id=product.id).order_by(Order.created_at.desc()).first()
        last_cart = Cart.query.filter_by(product_id=product.id).order_by(Cart.created_at.desc()).first()
        last_activity = product.timestamp
        if last_order and last_order.created_at:
            last_activity = max(last_activity, last_order.created_at)
        if last_cart and last_cart.created_at:
            last_activity = max(last_activity, last_cart.created_at)
        if last_activity.replace(tzinfo=None) < cutoff:
            if not dry_run:
                _do_off_shelf(product, 'long_unsold', now, sender_id, details)
            else:
                details.append({'title': product.title, 'reason': 'long_unsold', 'seller': product.seller.username if product.seller else '-'})
            long_unsold_count += 1

    if not dry_run:
        db.session.commit()
    return graduation_count, long_unsold_count, details


def _do_off_shelf(product, reason, now, sender_id, details):
    """单商品下架：改状态、向量移除、通知卖家、通知购物车用户、写日志。"""
    title = product.title
    product.status = 0
    product.off_shelf_reason = reason
    product.off_shelf_at = now

    try:
        from app.vectors import remove_product_from_index
        remove_product_from_index(product.id)
    except Exception:
        pass

    reason_cn = '发布人已毕业' if reason == 'graduation' else '长期未售出'
    msg_seller = '您发布的《%s》因%s已自动下架，可在「我的商品」中重新上架或删除。' % (title, reason_cn)
    if product.seller_id and sender_id:
        m1 = Message(
            sender_id=sender_id,
            receiver_id=product.seller_id,
            content=msg_seller,
            message_type='text',
            product_id=product.id,
            bounty_id=None
        )
        db.session.add(m1)

    cart_users = Cart.query.filter_by(product_id=product.id).all()
    msg_cart = '您购物车中的《%s》已下架，可从相似推荐中继续挑选。' % title
    for cart_item in cart_users:
        if cart_item.user_id and sender_id and cart_item.user_id != product.seller_id:
            m2 = Message(
                sender_id=sender_id,
                receiver_id=cart_item.user_id,
                content=msg_cart,
                message_type='text',
                product_id=product.id,
                bounty_id=None
            )
            db.session.add(m2)

    log = ProductOffShelfLog(
        product_id=product.id,
        product_title=title,
        seller_id=product.seller_id,
        reason=reason
    )
    db.session.add(log)
    details.append({'title': title, 'reason': reason, 'seller': product.seller.username if product.seller else '-'})
