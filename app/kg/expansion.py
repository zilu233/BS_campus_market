# -*- coding: utf-8 -*-
"""基于知识图谱的查询扩展：同义词、上下位，返回扩展后的检索词列表。"""
from typing import List
from app import db
from app.models import Concept, ConceptRelation


def get_expanded_terms(query: str) -> List[str]:
    """
    根据用户搜索词做概念扩展，返回用于关键词检索的词列表（含原词与同义/上位）。
    若图谱为空或未命中概念，返回 [query]（原样）。
    """
    if not query or not query.strip():
        return []
    q = query.strip()
    terms = [q]
    try:
        all_concepts = Concept.query.all()
        if not all_concepts:
            return terms
        # 命中：用户输入包含的概念名（子串匹配）
        matched = [c for c in all_concepts if c.name and c.name in q]
        if not matched:
            return terms
        seen = {q}
        for c in matched:
            seen.add(c.name)
            # 同义、上位：source 或 target 为当前概念的另一端概念名加入
            rels = ConceptRelation.query.filter(
                db.or_(
                    ConceptRelation.source_id == c.id,
                    ConceptRelation.target_id == c.id
                ),
                ConceptRelation.relation_type.in_(['synonym', 'upper'])
            ).all()
            for r in rels:
                other = r.target if r.source_id == c.id else r.source
                if other and other.name and other.name not in seen:
                    seen.add(other.name)
                    terms.append(other.name)
        return terms
    except Exception:
        return [q]
