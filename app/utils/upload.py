# -*- coding: utf-8 -*-
"""聊天与商品共用的图片上传。"""
import os
import uuid
from flask import url_for, current_app
from werkzeug.utils import secure_filename

ALLOWED_IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}


def save_uploaded_image(file_storage, subdir='uploads'):
    """
    保存上传图片，返回可用于 Message.image_url / Product.image_url 的静态 URL。
  subdir: 相对 static 的子目录，聊天图片使用 uploads/chat。
    """
    if not file_storage or not getattr(file_storage, 'filename', ''):
        return None
    filename = secure_filename(file_storage.filename)
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_IMAGE_EXTS:
        return None

    if subdir == 'uploads':
        upload_dir = current_app.config.get('UPLOAD_FOLDER')
    else:
        upload_dir = os.path.join(
            current_app.root_path, 'static', subdir.replace('/', os.sep)
        )
    if not upload_dir:
        return None
    os.makedirs(upload_dir, exist_ok=True)

    new_name = f'{uuid.uuid4().hex}{ext}'
    abs_path = os.path.join(upload_dir, new_name)
    file_storage.save(abs_path)
    return url_for('static', filename=f'{subdir}/{new_name}')
