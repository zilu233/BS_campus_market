# -*- coding: utf-8 -*-
"""聊天消息发送的通用解析。"""
from typing import Optional

from flask import request
from app.utils.upload import save_uploaded_image


def parse_chat_payload():
    """
    从 JSON 或 multipart 解析文本与图片。
    返回 (content, image_url)；至少一项非空才合法。
    """
    content = ''
    image_url = None
    if request.content_type and 'multipart/form-data' in request.content_type:
        content = (request.form.get('content') or '').strip()
        image_url = save_uploaded_image(request.files.get('image'), subdir='uploads/chat')
    else:
        data = request.get_json(silent=True) or {}
        content = (data.get('content') or '').strip()
        image_url = (data.get('image_url') or '').strip() or None
    return content, image_url


def message_type_for(content: str, image_url: Optional[str]) -> str:
    if image_url and not content:
        return 'image'
    return 'text'
