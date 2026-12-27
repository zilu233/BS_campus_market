# -*- coding: utf-8 -*-
"""多次被举报自动处理：同一商品被举报达到阈值则下架并通知管理员。"""
from datetime import datetime
from app import db
from app.models import Report, Product, User, Message


def run_report_auto_restrict(dry_run=False):
    """
    统计各 target_type+target_id 的举报数（含 pending/reviewed），
    若某商品举报数 >= 配置阈值，则下架该商品并通知管理员。
    返回 (restricted_product_count,)。
    """
    from flask import current_app
    threshold = current_app.config.get('REPORT_AUTO_RESTRICT_COUNT', 3)
    admin_user = User.query.filter_by(role='admin').first()
    sender_id = admin_user.id if admin_user else None

    from sqlalchemy import func
    # 按 target_type, target_id 统计举报数（status in pending, reviewed）
    counts = db.session.query(
        Report.target_type,
        Report.target_id,
        func.count(Report.id).label('cnt')
    ).filter(Report.status.in_(['pending', 'reviewed'])).group_by(
        Report.target_type, Report.target_id
    ).having(func.count(Report.id) >= threshold).all()

    count_restricted = 0
    for target_type, target_id, cnt in counts:
        if target_type != 'product' or not target_id:
            continue
        product = Product.query.get(target_id)
        if not product or product.status != 1:
            continue
        if not dry_run:
            product.status = 0
            product.off_shelf_reason = 'reported'
            product.off_shelf_at = datetime.utcnow()
            try:
                from app.vectors import remove_product_from_index
                remove_product_from_index(product.id)
            except Exception:
                pass
            if sender_id and product.seller_id:
                msg = Message(
                    sender_id=sender_id,
                    receiver_id=product.seller_id,
                    content='您发布的《%s》因被多次举报已自动下架，如有疑问请联系管理员。' % (product.title or ''),
                    message_type='text',
                    product_id=product.id,
                    bounty_id=None
                )
                db.session.add(msg)
            if admin_user:
                msg_admin = Message(
                    sender_id=sender_id,
                    receiver_id=admin_user.id,
                    content='商品《%s》(ID:%s) 被举报 %d 次，已自动下架。' % (product.title or '', product.id, cnt),
                    message_type='text',
                    product_id=product.id,
                    bounty_id=None
                )
                db.session.add(msg_admin)
            count_restricted += 1
        else:
            count_restricted += 1
    if not dry_run:
        db.session.commit()
    return (count_restricted,)
