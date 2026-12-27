# -*- coding: utf-8 -*-
"""悬赏与在售商品的 AI 语义匹配。"""
from __future__ import annotations
from typing import List, Tuple, Optional

from flask import current_app


def _bounty_query_text(title: str, desc: str = '') -> str:
    return f'{title} {desc or ""}'.strip()


def match_products_for_bounty(bounty, top_k: int = 5) -> List[Tuple[object, float]]:
    """
    为悬赏匹配在售商品：向量语义检索 + 预算与状态过滤。
    返回 [(Product, score), ...]
    """
    from app.models import Product
    from app.vectors.store import semantic_search_ids

    query = _bounty_query_text(bounty.title, bounty.desc)
    if not query:
        return []

    k = int(current_app.config.get('AI_BOUNTY_MATCH_TOP_K', top_k))
    fetch_k = max(k * 4, 20)
    hits = semantic_search_ids(query, top_k=fetch_k)
    budget = float(bounty.budget or 0)
    max_price = budget * float(current_app.config.get('AI_BOUNTY_MATCH_PRICE_RATIO', 1.25))

    results = []
    seen = set()
    for pid, score in hits:
        if pid in seen:
            continue
        seen.add(pid)
        p = Product.query.get(pid)
        if not p or p.status != 1:
            continue
        if p.seller_id == bounty.user_id:
            continue
        if budget > 0 and p.price > max_price:
            continue
        results.append((p, score))
        if len(results) >= k:
            break
    return results


def explain_match(bounty, product, score: float) -> str:
    """大模型生成一句匹配理由；失败则返回规则文案。"""
    from app.ai.client import chat

    desc = (product.attributes or {}).get('desc', '') if hasattr(product, 'attributes') else ''
    prompt = (
        f'求购：{bounty.title}，预算约¥{bounty.budget}，说明：{bounty.desc or "无"}。\n'
        f'在售：{product.title}，价格¥{product.price}，描述：{desc[:120] or "无"}。\n'
        f'相似度约{score:.2f}。请用一句话（不超过40字）说明为何可能满足需求，不要编造不存在的信息。'
    )
    reason = chat(
        '你是校园二手交易匹配助手，只做简短可解释的匹配说明。',
        prompt,
        max_tokens=80,
    )
    if reason:
        return reason
    return f'「{product.title}」与您的求购内容较为相近，售价 ¥{product.price}。'


def notify_bounty_matches(bounty, matches: List[Tuple[object, float]]) -> int:
    """
    站内信通知：告知发布者匹配结果，并通知相关卖家有人求购。
    返回发送消息条数。
    """
    if not matches:
        return 0

    from app import db
    from app.models import Message, User

    admin = User.query.filter_by(role='admin').first()
    sender_id = admin.id if admin else bounty.user_id
    count = 0

    lines = []
    for product, score in matches:
        reason = explain_match(bounty, product, score)
        lines.append(f'· {product.title}（¥{product.price}，卖家 {product.seller.username}）— {reason}')

    summary = (
        f'【AI 匹配】您的悬赏「{bounty.title}」找到 {len(matches)} 件可能符合的在售商品：\n'
        + '\n'.join(lines)
        + '\n\n您可在「我的悬赏」查看详情；也可等待卖家响应或主动沟通。'
    )
    db.session.add(Message(
        bounty_id=bounty.id,
        sender_id=sender_id,
        receiver_id=bounty.user_id,
        content=summary,
        message_type='system',
    ))
    count += 1

    for product, score in matches:
        if product.seller_id == bounty.user_id:
            continue
        reason = explain_match(bounty, product, score)
        db.session.add(Message(
            product_id=product.id,
            sender_id=sender_id,
            receiver_id=product.seller_id,
            content=(
                f'【AI 匹配】有用户发布悬赏「{bounty.title}」（预算 ¥{bounty.budget}），'
                f'与您在售的「{product.title}」较为匹配：{reason}。'
                f'可在首页许愿池响应悬赏。'
            ),
            message_type='system',
        ))
        count += 1

    db.session.commit()
    return count
