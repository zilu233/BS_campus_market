# -*- coding: utf-8 -*-
"""
议价助手：先查库获取同分类在售商品价格区间，再交给大模型生成 1～2 句议价建议。
"""
from __future__ import annotations
from typing import Optional
from app import db
from app.models import Product
from app.ai.client import chat


BARGAIN_SYSTEM = """你是校园集市平台的议价助手。根据「当前商品价格」和「同分类在售商品的价格区间与数量」，用 1～2 句话给买家一句简短的议价建议（例如可尝试的价位区间、是否值得议价等）。只输出建议正文，不要称呼、不要编号。"""


def get_bargain_suggestion(product) -> Optional[str]:
    """
    根据商品信息与库内同类型在售商品价格区间，调用大模型生成议价建议。
    product: Product 实例，需 status=1（在售）。
    """
    if not product or product.status != 1:
        return None

    # 同分类、在售、排除当前商品，查价格区间
    stats = db.session.query(
        db.func.min(Product.price).label('min_p'),
        db.func.max(Product.price).label('max_p'),
        db.func.count(Product.id).label('cnt'),
    ).filter(
        Product.category == product.category,
        Product.status == 1,
        Product.id != product.id,
    ).first()

    price_range_text = '暂无同类型在售商品可参考'
    if stats and stats.cnt and stats.min_p is not None and stats.max_p is not None:
        price_range_text = f'共 {stats.cnt} 件，价格区间约 ¥{stats.min_p:.0f}～¥{stats.max_p:.0f}'

    # 终端输出：数据库查到的同类型在售价格区间
    print('[AI 议价助手] 数据库查询(同分类在售): %s' % price_range_text)

    cat_cn = {'second': '二手闲置', 'creative': '校园文创', 'agri': '助农特产'}.get(product.category, product.category)
    user_msg = f"""当前商品：{product.title}
分类：{cat_cn}
当前标价：¥{product.price}
同分类在售商品：{price_range_text}

请给出 1～2 句议价建议。"""

    # 终端输出：发给大模型的完整输入
    print('[AI 议价助手] 发给大模型的输入:\n%s' % user_msg)

    return chat(BARGAIN_SYSTEM, user_msg, max_tokens=200)
