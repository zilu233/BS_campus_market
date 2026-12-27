# -*- coding: utf-8 -*-
"""订单/物流超时提醒：待发货超时提醒卖家，待收货超时提醒买家。"""
from datetime import datetime, timedelta

from app import db
from app.models import Order, User, Message


def run_order_timeout_reminders(dry_run=False):
    """
    对超时订单发送站内提醒：
    - 待发货超时：付款/下单后超过 N 天未发货，提醒卖家
    - 待收货超时：发货后超过 M 天未确认收货，提醒买家
    返回 (ship_remind_count, receive_remind_count)。
    """
    from flask import current_app
    now = datetime.utcnow()
    ship_days = current_app.config.get('ORDER_SHIP_DEADLINE_DAYS', 5)
    receive_days = current_app.config.get('ORDER_RECEIVE_DEADLINE_DAYS', 14)
    ship_cutoff = now - timedelta(days=ship_days)
    receive_cutoff = now - timedelta(days=receive_days)
    admin_user = User.query.filter_by(role='admin').first()
    sender_id = admin_user.id if admin_user else None

    ship_count = 0
    receive_count = 0

    # 待发货超时：status=1，以 paid_at 或 created_at 为准
    orders_pending_ship = Order.query.filter_by(status=1).all()
    for o in orders_pending_ship:
        ref_date = o.paid_at or o.created_at
        if ref_date and ref_date.replace(tzinfo=None) < ship_cutoff and o.seller_id and sender_id:
            if not dry_run:
                msg = Message(
                    sender_id=sender_id,
                    receiver_id=o.seller_id,
                    content='您有一笔订单 %s 已超过 %d 天未发货，请尽快处理。' % (o.order_no or ('#%d' % o.id), ship_days),
                    message_type='text',
                    product_id=o.product_id,
                    bounty_id=None
                )
                db.session.add(msg)
            ship_count += 1

    # 待收货超时：status=2，以 shipped_at 为准
    orders_pending_receive = Order.query.filter_by(status=2).all()
    for o in orders_pending_receive:
        if o.shipped_at and o.shipped_at.replace(tzinfo=None) < receive_cutoff and o.buyer_id and sender_id:
            if not dry_run:
                msg = Message(
                    sender_id=sender_id,
                    receiver_id=o.buyer_id,
                    content='您的订单 %s 已发货超过 %d 天，请确认收货或申请售后。' % (o.order_no or ('#%d' % o.id), receive_days),
                    message_type='text',
                    product_id=o.product_id,
                    bounty_id=None
                )
                db.session.add(msg)
            receive_count += 1

    if not dry_run:
        db.session.commit()
    return ship_count, receive_count
