# -*- coding: utf-8 -*-
"""调用兼容 OpenAI 的 Embedding 接口（如阿里云 DashScope）生成文本向量。"""
from __future__ import annotations
from typing import List, Optional
from flask import current_app


def get_embedding(text: str) -> Optional[List[float]]:
    """
    将一段文本向量化，返回向量列表；未配置或失败返回 None，异常会向上抛出。
    """
    text = (text or '').strip()
    if not text:
        return None
    api_key = current_app.config.get('AI_API_KEY')
    base_url = current_app.config.get('AI_BASE_URL')
    model = current_app.config.get('AI_EMBEDDING_MODEL', 'text-embedding-v2')
    if not api_key:
        return None
    from openai import OpenAI
    kwargs = {'api_key': api_key}
    if base_url:
        kwargs['base_url'] = base_url
    client = OpenAI(**kwargs)
    resp = client.embeddings.create(model=model, input=text)
    if resp.data and len(resp.data) > 0:
        return list(resp.data[0].embedding)
    return None
