# -*- coding: utf-8 -*-
"""数据与内容定期清理：下架超时商品清理、向量库与主库一致性同步。"""
from datetime import datetime, timedelta
import json

from app import db
from app.models import Product, CleanupLog


def run_data_cleanup(dry_run=False):
    """
    清理已下架超过设定天数的商品（物理删除），并写入 CleanupLog。
    返回删除数量。
    """
    from flask import current_app
    days = current_app.config.get('CLEANUP_OFF_SHELF_DAYS', 365)
    cutoff = datetime.utcnow() - timedelta(days=days)
    q = Product.query.filter(Product.status == 0)
    deleted_ids = []
    for p in q.all():
        ref = p.off_shelf_at or p.timestamp
        if ref and ref.replace(tzinfo=None) < cutoff:
            deleted_ids.append((p.id, p.title))
            if not dry_run:
                try:
                    from app.vectors import remove_product_from_index
                    remove_product_from_index(p.id)
                except Exception:
                    pass
                db.session.delete(p)
    if not dry_run and deleted_ids:
        log = CleanupLog(
            action='product_cleanup',
            detail=json.dumps({'deleted': deleted_ids, 'days': days}, ensure_ascii=False)
        )
        db.session.add(log)
        db.session.commit()
    return len(deleted_ids)


def run_vector_sync(dry_run=False):
    """
    向量库与主库一致性：在售商品(status=1)应在向量库中，非在售应从向量库移除。
    返回 (added, removed)。
    """
    from flask import current_app
    from app.vectors import get_all_vectors, add_product_to_index, remove_product_from_index
    in_sale_ids = set(p.id for p in Product.query.filter_by(status=1).all())
    try:
        vector_ids_raw, _ = get_all_vectors()
        vector_ids = set(int(x) for x in vector_ids_raw if str(x).isdigit())
    except Exception:
        vector_ids = set()
    to_add = in_sale_ids - vector_ids
    to_remove = vector_ids - in_sale_ids
    added = 0
    removed = 0
    if not dry_run:
        for pid in to_remove:
            try:
                remove_product_from_index(pid)
                removed += 1
            except Exception:
                pass
        for p in Product.query.filter(Product.id.in_(to_add)).all():
            try:
                desc = (p.attributes.get('desc') or '') if getattr(p, 'attributes', None) else ''
                if add_product_to_index(p.id, p.title or '', p.category or '', desc):
                    added += 1
            except Exception:
                pass
        if added or removed:
            log = CleanupLog(
                action='vector_sync',
                detail=json.dumps({'added': added, 'removed': removed}, ensure_ascii=False)
            )
            db.session.add(log)
            db.session.commit()
    else:
        added = len(to_add)
        removed = len(to_remove)
    return (added, removed)
