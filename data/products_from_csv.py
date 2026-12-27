# -*- coding: utf-8 -*-
"""从 tmall-com-2026-03-14.csv 与 taobao-com-2026-03-14.csv 读取全部有效商品数据。"""
from __future__ import annotations
import csv
import os


def _infer_category(title: str) -> str:
    """根据标题推断分类：agri / creative / second。"""
    t = title or ''
    agri_kw = (
        '米', '水果', '蔬菜', '鸡蛋', '农', '粮', '茶叶', '蜂蜜', '杂粮', '豆', '枣', '橙',
        '苹果', '草莓', '玉米', '姜', '蒜', '黄瓜', '番茄', '笋', '核桃', '花生', '葡萄',
        '芒果', '樱桃', '蓝莓', '猕猴桃', '梨', '桃', '枇杷', '蟹', '生蚝', '木耳', '香菇',
        '腊肠', '豆腐', '芝麻', '高粱', '小米', '红薯', '紫薯', '山药', '五谷', '粗粮',
        '土鸡蛋', '脐橙', '青稞', '蜜饯', '果干', '鸭梨', '血橙', '青团', '豆沙', '芝麻酱',
        '豆腐乳', '酸豆角', '枸杞', '银耳', '莲子', '百合', '桂圆', '葡萄干', '种子', '苗',
        '直发', '包邮', '斤装', '真空', '即食', '零食', '糕点', '饼干', '酸奶', '牛奶',
        '罐头', '酱', '调料', '食用油', '大米', '面粉', '面条', '挂面', '蜂蜜', '果酱',
    )
    creative_kw = (
        '手绘', '文创', '定制', '明信片', '校徽', '校训', '校园', '毕业', '纪念', '帆布包',
        '书签', '钥匙扣', '相框', '贴纸', '手账', '胶带', '徽章', '印章', '冰箱贴', '礼盒',
        '毛绒', '玩偶', '周边', '盲盒', 'diy', '手工', '创意', '海报', '装饰',
    )
    for k in agri_kw:
        if k in t:
            return 'agri'
    for k in creative_kw:
        if k in t:
            return 'creative'
    return 'second'


def _load_from_csv(filepath: str):
    """从单个 CSV 读取全部有效商品。"""
    rows = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    price = float(str(row.get('price', '0')).strip())
                except ValueError:
                    continue
                if price < 0.5 or price > 8000:
                    continue
                title = (row.get('title') or '').strip()
                if len(title) < 2:
                    continue
                skip = ('专拍', '先用后付', '0元', 'U先', '兑换', '卡密', '自动发', '代下单', '代找', '代练', '脚本', '外挂', '刷')
                if any(s in title for s in skip):
                    continue
                if title in ('1', '直播专拍链接', '直播间专拍链接'):
                    continue
                image = (row.get('image') or '').strip()
                if not image or not image.startswith('http'):
                    continue
                rows.append({
                    'title': title[:80],
                    'price': round(price, 2),
                    'category': _infer_category(title),
                    'image': image,
                    'desc': title[:120] + ('…' if len(title) > 120 else ''),
                })
    except Exception:
        pass
    return rows


def load_products_from_csv():
    """从 tmall 与 taobao 两个 CSV 读取全部有效商品（去重仅按顺序合并）。"""
    base = os.path.dirname(os.path.abspath(__file__))
    tmall_path = os.path.join(base, 'tmall-com-2026-03-14.csv')
    taobao_path = os.path.join(base, 'taobao-com-2026-03-14.csv')
    out = []
    out.extend(_load_from_csv(tmall_path))
    out.extend(_load_from_csv(taobao_path))
    return out


# CSV 全部有效数据，供 init_data 合并使用
PRODUCTS_FROM_CSV = load_products_from_csv()
