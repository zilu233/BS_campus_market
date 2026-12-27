# -*- coding: utf-8 -*-
"""将用户整句搜索改写为多条子查询（多意图拆分），便于向量检索。"""
from __future__ import annotations
from typing import List
from flask import current_app


def rewrite_search_query(user_query: str) -> List[str]:
    """
    把用户输入改写成一条或多条简短检索词（多意图时拆成多条）。
    例如：「我想买个轻便的车或者一个相机」 -> ["轻便 自行车 代步", "相机 数码"]
    失败或未配置时返回 [user_query.strip()]，即用原句检索。
    """
    q = (user_query or '').strip()
    if not q:
        return []
    api_key = current_app.config.get('AI_API_KEY')
    base_url = current_app.config.get('AI_BASE_URL')
    model = current_app.config.get('AI_MODEL', 'qwen-turbo')
    if not api_key:
        return [q]
    try:
        from openai import OpenAI
        kwargs = {'api_key': api_key}
        if base_url:
            kwargs['base_url'] = base_url
        client = OpenAI(**kwargs)
        prompt = """用户输入的是一句购物搜索，可能包含多种商品意图。请提取并输出对应的检索关键词。
规则：
1. 每种想买的商品或意图单独一行，用简短关键词表示（如：轻便 自行车 女生、相机 预算一千）。
2. 若用户说的是抽象类别（如：美术、运动、学习、文艺），请展开为具体可检索的商品关键词（例如：美术→手绘 绘画 明信片 文创 艺术 画；运动→球 健身 瑜伽 跑步；学习→教材 书 笔记本 台灯）。
3. 若只有一种意图，也只输出一行关键词。
4. 只输出关键词行，每行一种意图，不要编号、不要解释、不要其他文字。
用户输入：
"""
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你只输出多行检索关键词，每行一种商品意图。抽象概念要展开为具体商品关键词，无其他内容。"},
                {"role": "user", "content": prompt + q},
            ],
            max_tokens=current_app.config.get('AI_MAX_TOKENS', 256),
        )
        text = (resp.choices[0].message.content or '').strip()
        if not text:
            return [q]
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return lines if lines else [q]
    except Exception:
        return [q]
