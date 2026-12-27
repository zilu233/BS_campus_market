# -*- coding: utf-8 -*-
"""SQLite 轻量 schema 补丁（无 Flask-Migrate 时兼容旧库）。"""
from sqlalchemy import text


def ensure_schema(db):
    """为已有数据库补充新列与新表。"""
    db.create_all()
    columns = [
        ('messages', 'image_url', 'VARCHAR(256)'),
        ('users', 'is_student_verified', 'BOOLEAN NOT NULL DEFAULT 0'),
        ('users', 'student_verified_at', 'DATETIME'),
    ]
    # 每个字段独立获取连接并处理，避免前一次 commit 后连接失效，
    # 同时保证某个字段补充失败时不会影响其他字段。
    for table, col, spec in columns:
        try:
            conn = db.session.connection()
            _ensure_column(conn, db, table, col, spec)
        except Exception:
            db.session.rollback()


def _ensure_column(conn, db, table, col, spec):
    r = conn.execute(text(f'PRAGMA table_info({table})'))
    cols = [row[1] for row in r.fetchall()]
    if col not in cols:
        conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {col} {spec}'))
        db.session.commit()
