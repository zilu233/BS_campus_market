# -*- coding: utf-8 -*-
"""商品描述智能生成：根据标题、分类生成合规文案。"""
from __future__ import annotations
from typing import Optional
from app.ai.client import chat


SYSTEM_PROMPT = """你是校园集市平台的助手。根据用户提供的商品标题、分类和可选补充信息，生成一段简短、客观、合规的商品描述。
要求：50～150 字；只描述商品本身（成色、规格、使用场景等），不包含联系方式、外链、违禁用语；语气中性，适合校园二手/文创/助农场景。
只输出描述正文，不要加「描述：」等前缀。"""


def generate_product_description(title: str, category: str, extra: str = '') -> Optional[str]:
    """
    根据标题、分类（及可选补充）生成商品描述。
    category 为 second / creative / agri 之一。
    """
    if not title or not title.strip():
        return None
    cat_cn = {'second': '二手闲置', 'creative': '校园文创', 'agri': '助农特产'}.get(category, category)
    user_msg = '商品标题：%s\n分类：%s' % (title.strip(), cat_cn)
    if extra and extra.strip():
        user_msg += '\n补充信息：%s' % extra.strip()
    user_msg += '\n请生成一段商品描述。'
    return chat(SYSTEM_PROMPT, user_msg, max_tokens=256)
