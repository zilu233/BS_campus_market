# -*- coding: utf-8 -*-
"""评价/举报内容敏感词检查，命中则标记待人工复核。"""
from flask import current_app


def need_review_by_sensitive(text):
    """若文本包含配置的敏感词则返回 True。"""
    if not text or not isinstance(text, str):
        return False
    text_lower = text.lower().strip()
    words = current_app.config.get('SENSITIVE_WORDS') or []
    for w in words:
        if w and w.lower() in text_lower:
            return True
    return False
