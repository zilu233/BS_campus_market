# -*- coding: utf-8 -*-
"""大模型调用封装，支持 OpenAI 及阿里云等兼容接口。"""
from __future__ import annotations
from typing import Optional
from flask import current_app


def _available():
    return bool(current_app.config.get('AI_API_KEY'))


def chat(system_prompt: str, user_message: str, max_tokens: Optional[int] = None) -> Optional[str]:
    """单轮对话，返回模型回复文本，失败或未配置返回 None。异常会向上抛出便于接口返回具体错误。"""
    if not _available():
        return None
    from openai import OpenAI
    api_key = current_app.config.get('AI_API_KEY')
    base_url = current_app.config.get('AI_BASE_URL')
    model = current_app.config.get('AI_MODEL', 'qwen-turbo')
    max_tokens = max_tokens or current_app.config.get('AI_MAX_TOKENS', 256)
    kwargs = {'api_key': api_key}
    if base_url:
        kwargs['base_url'] = base_url
    client = OpenAI(**kwargs)
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': user_message},
        ],
        max_tokens=max_tokens,
    )
    if resp.choices and len(resp.choices) > 0:
        return (resp.choices[0].message.content or '').strip()
    return None
