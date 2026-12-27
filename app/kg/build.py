# -*- coding: utf-8 -*-
"""知识图谱构建：种子概念与关系、商品-概念关联同步。"""
from app import db
from app.models import Concept, ConceptRelation, ProductConcept, Product


# 概念种子：校园集市常见检索概念（含同义关系用到的词）
CONCEPTS = [
    '考研', '教材', '高数', '高等数学', '耳机', '耳麦', '显示器', '数码', '书籍', '文创', '毕业',
    '二手', '宿舍', '台灯', '键盘', '鼠标', '电脑', '笔记本', '平板', '平板电脑', '手机', '相机', '蓝牙', '收纳',
    '英语', '四级', '英语四级', '六级', '英语六级', '真题', '真题册', '政治', '肖秀荣', '毕业季', '明信片', '帆布包',
    '书签', '徽章', '钥匙扣', '马克杯', '冰箱贴', '特产', '水果', '农家', '有机', '食品',
]

# 同义/别称关系 (source_name, target_name, 'synonym')
SYNONYMS = [
    ('高数', '高等数学'),
    ('耳麦', '耳机'),
    ('电脑', '笔记本'),
    ('平板', '平板电脑'),
    ('四级', '英语四级'),
    ('六级', '英语六级'),
]

# 上下位 (子概念, 父概念)
UPPERS = [
    ('教材', '书籍'),
    ('耳机', '数码'),
    ('显示器', '数码'),
    ('键盘', '数码'),
    ('鼠标', '数码'),
]


def _get_or_create_concept(name: str) -> Concept:
    c = Concept.query.filter_by(name=name).first()
    if not c:
        c = Concept(name=name)
        db.session.add(c)
    return c


def seed_kg() -> tuple:
    """
    初始化概念表与概念关系表。幂等。
    返回 (concepts_created, relations_created)。
    """
    count_c, count_r = 0, 0
    for name in CONCEPTS:
        c = Concept.query.filter_by(name=name).first()
        if not c:
            db.session.add(Concept(name=name))
            count_c += 1
    db.session.commit()

    for s_name, t_name in SYNONYMS:
        sc = Concept.query.filter_by(name=s_name).first()
        tc = Concept.query.filter_by(name=t_name).first()
        if not sc or not tc:
            continue
        exists = ConceptRelation.query.filter_by(
            source_id=sc.id, target_id=tc.id, relation_type='synonym'
        ).first()
        if not exists:
            db.session.add(ConceptRelation(source_id=sc.id, target_id=tc.id, relation_type='synonym'))
            count_r += 1
        # 反向同义也加一条，便于双向扩展
        exists2 = ConceptRelation.query.filter_by(
            source_id=tc.id, target_id=sc.id, relation_type='synonym'
        ).first()
        if not exists2:
            db.session.add(ConceptRelation(source_id=tc.id, target_id=sc.id, relation_type='synonym'))
            count_r += 1

    for child_name, parent_name in UPPERS:
        child = Concept.query.filter_by(name=child_name).first()
        parent = Concept.query.filter_by(name=parent_name).first()
        if not child or not parent:
            continue
        exists = ConceptRelation.query.filter_by(
            source_id=child.id, target_id=parent.id, relation_type='upper'
        ).first()
        if not exists:
            db.session.add(ConceptRelation(source_id=child.id, target_id=parent.id, relation_type='upper'))
            count_r += 1

    db.session.commit()
    return (count_c, count_r)


def sync_product_concepts() -> int:
    """
    根据商品标题与描述，用概念名做关键词匹配，写入 product_concepts。幂等（先清再建）。
    返回本次关联的商品数（有至少一个概念的商品数）。
    """
    concepts = {c.name: c for c in Concept.query.all()}
    if not concepts:
        return 0
    # 清空现有关联（可选：也可增量更新，这里简单清空后全量重建）
    ProductConcept.query.delete()
    db.session.commit()

    linked_products = 0
    for p in Product.query.all():
        title = (p.title or '').strip()
        desc = (p.attributes.get('desc') or '') if getattr(p, 'attributes', None) else ''
        if isinstance(desc, dict):
            desc = desc.get('desc', '') or ''
        text = (title + ' ' + str(desc)).strip()
        if not text:
            continue
        added = False
        for name, concept in concepts.items():
            if name in text:
                db.session.add(ProductConcept(product_id=p.id, concept_id=concept.id))
                added = True
        if added:
            linked_products += 1
    db.session.commit()
    return linked_products
