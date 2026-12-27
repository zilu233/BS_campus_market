# -*- coding: utf-8 -*-
"""基于 Chroma 的商品向量存储与语义检索。"""
from __future__ import annotations
import os
from typing import List, Tuple, Optional
from flask import current_app

COLLECTION_NAME = 'products'


def _product_to_text(title: str, category: str, desc: str) -> str:
    """将商品信息拼成用于向量化的文本。"""
    cat_cn = {'second': '二手闲置', 'creative': '校园文创', 'agri': '助农特产'}.get(category, category)
    return f"{title} {cat_cn} {desc}".strip()


def _get_client():
    path = current_app.config.get('CHROMA_DATA_DIR') or os.path.join(current_app.config.get('INSTANCE_PATH', '.'), 'chroma_data')
    os.makedirs(path, exist_ok=True)
    import chromadb
    return chromadb.PersistentClient(path=path)


def _get_collection():
    client = _get_client()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={'hnsw:space': 'cosine'},
    )


def add_product_to_index(product_id: int, title: str, category: str, desc: str = '') -> bool:
    """
    将单个商品加入向量库（新增或更新）。成功返回 True，向量化失败返回 False。
    """
    text = _product_to_text(title, category, desc or '')
    from .embedding import get_embedding
    emb = get_embedding(text)
    if emb is None:
        return False
    coll = _get_collection()
    coll.upsert(ids=[str(product_id)], embeddings=[emb])
    return True


def remove_product_from_index(product_id: int) -> None:
    """从向量库中移除指定商品。"""
    try:
        coll = _get_collection()
        coll.delete(ids=[str(product_id)])
    except Exception:
        pass


def get_all_vectors(ids=None):
    """
    获取向量库中 id 与 embedding，用于可视化。
    ids: 可选，商品 id 列表（str 或 int）。不传则尝试 limit 拉取（部分 Chroma 版本可能拿不到）。
    返回 (ids: List[str], embeddings: List[List[float]])，空或失败返回 ([], [])。
    """
    try:
        coll = _get_collection()
        if ids:
            id_strs = [str(i) for i in ids]
            data = coll.get(ids=id_strs, include=["embeddings"])
        else:
            data = coll.get(include=["embeddings"], limit=10000)
        ids_out = getattr(data, "ids", None)
        if ids_out is None and hasattr(data, "get"):
            ids_out = data.get("ids")
        embs = getattr(data, "embeddings", None)
        if embs is None and hasattr(data, "get"):
            embs = data.get("embeddings")
        return (list(ids_out or []), list(embs or []))
    except Exception:
        return ([], [])


def semantic_search_ids(query_text: str, top_k: int = 50) -> List[Tuple[int, float]]:
    """
    语义搜索：根据自然语言 query 在向量库中检索，返回 (product_id, score) 列表。
    score 为相似度（Chroma cosine 下为距离，越小越相似，这里转为 1 - distance 作为得分）。
    """
    if not query_text or not query_text.strip():
        return []
    from .embedding import get_embedding
    emb = get_embedding(query_text.strip())
    if emb is None:
        return []
    coll = _get_collection()
    try:
        res = coll.query(query_embeddings=[emb], n_results=min(top_k, 100))
    except Exception:
        return []
    ids = (res.get('ids') or [[]])[0]
    distances = (res.get('distances') or [[]])[0]
    out = []
    for i, id_str in enumerate(ids):
        try:
            pid = int(id_str)
            dist = float(distances[i]) if i < len(distances) else 0.0
            score = max(0.0, 1.0 - dist)
            out.append((pid, score))
        except (ValueError, TypeError):
            continue
    return out


def semantic_search_ids_multi(
    query_texts: List[str],
    top_k_per_query: int = 30,
) -> List[Tuple[int, float]]:
    """
    多子查询语义检索：对每条 query 分别检索，按 product_id 合并，同一商品保留各子查询中的最高分。
    返回按 score 降序的 (product_id, score) 列表。
    """
    if not query_texts:
        return []
    merged: dict[int, float] = {}
    for q in query_texts:
        if not (q or (q and q.strip())):
            continue
        for pid, score in semantic_search_ids(q.strip(), top_k=top_k_per_query):
            merged[pid] = max(merged.get(pid, 0.0), score)
    return sorted(merged.items(), key=lambda x: -x[1])


def rebuild_product_index(product_iter):
    """
    全量重建向量库：product_iter 为 (id, title, category, desc) 的可迭代对象。
    返回实际写入的向量条数（若 Embedding 全部失败则返回 0）。
    """
    client = _get_client()
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    coll = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={'hnsw:space': 'cosine'},
    )
    ids = []
    embeddings = []
    for product_id, title, category, desc in product_iter:
        text = _product_to_text(title, category, desc or '')
        from .embedding import get_embedding
        emb = get_embedding(text)
        if emb is not None:
            ids.append(str(product_id))
            embeddings.append(emb)
    if ids:
        coll.add(ids=ids, embeddings=embeddings)
    return len(ids)
