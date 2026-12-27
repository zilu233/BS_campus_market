# -*- coding: utf-8 -*-
"""悬赏自动关闭：超过 N 天未被接单的悬赏关闭并通知发布者。"""
from datetime import datetime, timedelta

from app import db
from app.models import Bounty, User, Message


def run_bounty_auto_close(dry_run=False):
    """
    将超过设定天数仍为「待接单」的悬赏关闭（status=3 已取消），并通知发布者。
    返回关闭数量。
    """
    from flask import current_app
    now = datetime.utcnow()
    days = current_app.config.get('BOUNTY_AUTO_CLOSE_DAYS', 90)
    cutoff = now - timedelta(days=days)
    admin_user = User.query.filter_by(role='admin').first()
    sender_id = admin_user.id if admin_user else None

    bounties = Bounty.query.filter(
        Bounty.status == 0,
        Bounty.created_at < cutoff
    ).all()
    count = 0
    for b in bounties:
        if not dry_run:
            b.status = 3  # 已取消
            if b.user_id and sender_id:
                msg = Message(
                    sender_id=sender_id,
                    receiver_id=b.user_id,
                    content='您的求购《%s》已超过 %d 天未被接单，系统已自动关闭。您可以重新发布。' % (b.title, days),
                    message_type='text',
                    product_id=None,
                    bounty_id=b.id
                )
                db.session.add(msg)
            count += 1
        else:
            count += 1
    if not dry_run:
        db.session.commit()
    return count
