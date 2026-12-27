# -*- coding: utf-8 -*-
"""知识图谱：概念、同义/上下位关系、商品-概念关联，用于检索扩展与可解释。"""
from .expansion import get_expanded_terms
from .build import seed_kg, sync_product_concepts

__all__ = ['get_expanded_terms', 'seed_kg', 'sync_product_concepts']
