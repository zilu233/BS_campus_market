from flask import render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from app import db
from app.buyer import bp
from app.models import Product, Bounty, User, Review, Order, Favorite, Cart, Message, BrowsingHistory, ServiceConversation, Report, BountyApplicant
from app.forms import BountyForm, ReviewForm, OrderForm, ProfileForm, MessageForm, PriceOfferForm
from app.utils.chat import parse_chat_payload, message_type_for
from datetime import datetime
import random
import string

@bp.route('/')
def index():
    """
    买家端首页 - 支持关键字/语义搜索、筛选和分页
    """
    # 1. 获取筛选参数
    query = request.args.get('q', '')
    category = request.args.get('category', '')
    condition = request.args.get('condition', '')
    trade_method = request.args.get('trade_method', '')
    if condition not in Product.CONDITION_LABELS:
        condition = ''
    if trade_method not in Product.TRADE_METHOD_LABELS:
        trade_method = ''
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    sort_by = request.args.get('sort_by', 'latest')
    page = request.args.get('page', 1, type=int)
    per_page = 12
    use_semantic = request.args.get('semantic', type=str) in ('1', 'true', 'yes')

    products = []
    products_pagination = None
    semantic_search_used = False

    # 2. 语义搜索：有搜索词且勾选语义时，先改写/多意图拆分，再向量检索，最后按阈值过滤
    if use_semantic and query.strip():
        try:
            from app.vectors import semantic_search_ids, semantic_search_ids_multi, rewrite_search_query
            threshold = current_app.config.get('AI_SEMANTIC_SCORE_THRESHOLD', 0.5)
            min_results = current_app.config.get('AI_SEMANTIC_MIN_RESULTS', 5)
            top_k = current_app.config.get('AI_SEMANTIC_TOP_K', 60)
            sub_queries = rewrite_search_query(query.strip())
            if len(sub_queries) > 1:
                # 多意图时每种子查询多取一些，合并去重后总量才接近「分别搜三次加起来」
                top_k_per = min(80, max(50, top_k))
                id_scores = semantic_search_ids_multi(sub_queries, top_k_per_query=top_k_per)
                # 多意图合并后多保留一些，避免总数比单独搜少太多
                if len(id_scores) > top_k:
                    id_scores = id_scores[:min(len(id_scores), top_k * 2)]
            else:
                id_scores = semantic_search_ids(sub_queries[0] if sub_queries else query.strip(), top_k=top_k)
            # 按阈值过滤；若过滤后不足 min_results 条且原有结果非空，则至少保留前 min_results 条
            above = [(pid, s) for pid, s in id_scores if s >= threshold]
            if len(above) < min_results and id_scores:
                above = id_scores[:min_results]
            order_ids = [pid for pid, _ in above]
            if order_ids:
                in_sale_query = Product.query.filter(
                    Product.id.in_(order_ids),
                    Product.status == 1
                )
                if category:
                    in_sale_query = in_sale_query.filter_by(category=category)
                if min_price is not None:
                    in_sale_query = in_sale_query.filter(Product.price >= min_price)
                if max_price is not None:
                    in_sale_query = in_sale_query.filter(Product.price <= max_price)
                if condition:
                    in_sale_query = in_sale_query.filter(
                        db.func.json_extract(Product._attributes, '$.condition') == condition
                    )
                if trade_method:
                    in_sale_query = in_sale_query.filter(
                        db.func.json_extract(Product._attributes, '$.trade_method') == trade_method
                    )
                in_sale = in_sale_query.all()
                order_map = {pid: i for i, pid in enumerate(order_ids)}
                products_full = sorted(in_sale, key=lambda p: order_map.get(p.id, 9999))
                total = len(products_full)
                products = products_full[(page - 1) * per_page:page * per_page]
                semantic_search_used = True
                # 简单分页对象供模板使用
                class _SemanticPagination:
                    pass
                pager = _SemanticPagination()
                pager.items = products
                pager.page = page
                pager.per_page = per_page
                pager.total = total
                pager.pages = (total + per_page - 1) // per_page if total else 1
                pager.prev_num = page - 1 if page > 1 else None
                pager.next_num = page + 1 if page < pager.pages else None
                pager.has_prev = page > 1
                pager.has_next = page < pager.pages
                pager.iter_pages = lambda left_edge=1, right_edge=1, left_current=2, right_current=2: range(1, pager.pages + 1)
                products_pagination = pager
        except Exception:
            pass

    # 3. 未走语义搜索时：按关键字（知识图谱扩展同义/上下位）+ 筛选 + 分页
    if not semantic_search_used:
        products_query = Product.query.filter_by(status=1)
        if query:
            try:
                from app.kg import get_expanded_terms
                terms = get_expanded_terms(query)
                if len(terms) > 1:
                    from sqlalchemy import or_
                    products_query = products_query.filter(
                        or_(Product.title.contains(t) for t in terms)
                    )
                elif terms:
                    products_query = products_query.filter(Product.title.contains(terms[0]))
                else:
                    products_query = products_query.filter(Product.title.contains(query))
            except Exception:
                products_query = products_query.filter(Product.title.contains(query))
        if category:
            products_query = products_query.filter_by(category=category)
        if condition:
            products_query = products_query.filter(
                db.func.json_extract(Product._attributes, '$.condition') == condition
            )
        if trade_method:
            products_query = products_query.filter(
                db.func.json_extract(Product._attributes, '$.trade_method') == trade_method
            )
        if min_price is not None:
            products_query = products_query.filter(Product.price >= min_price)
        if max_price is not None:
            products_query = products_query.filter(Product.price <= max_price)
        if sort_by == 'price_asc':
            products_query = products_query.order_by(Product.price.asc())
        elif sort_by == 'price_desc':
            products_query = products_query.order_by(Product.price.desc())
        else:
            products_query = products_query.order_by(Product.timestamp.desc())
        products_pagination = products_query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        products = products_pagination.items

    # 4. 悬赏墙、统计、价格范围
    bounties = Bounty.query.filter_by(status=0).order_by(Bounty.created_at.desc()).limit(6).all()
    user_count = User.query.count()
    product_count = Product.query.count()
    bounty_count = Bounty.query.count()
    price_range = db.session.query(
        db.func.min(Product.price).label('min'),
        db.func.max(Product.price).label('max')
    ).filter_by(status=1).first()

    return render_template('index.html',
                           products=products,
                           pagination=products_pagination,
                           query=query,
                           category=category,
                           condition=condition,
                           trade_method=trade_method,
                           min_price=min_price,
                           max_price=max_price,
                           sort_by=sort_by,
                           price_range=price_range,
                           bounties=bounties,
                           user_count=user_count,
                           product_count=product_count,
                           bounty_count=bounty_count,
                           semantic_search_used=semantic_search_used)

@bp.route('/product/<int:product_id>')
def product_detail(product_id):
    """
    商品详情页
    """
    product = Product.query.get_or_404(product_id)
    
    # 记录浏览历史（仅登录用户）
    if current_user.is_authenticated:
        # 检查是否已有浏览记录
        existing_history = BrowsingHistory.query.filter_by(
            user_id=current_user.id,
            product_id=product_id
        ).first()
        
        if existing_history:
            # 更新浏览时间
            existing_history.viewed_at = datetime.utcnow()
        else:
            # 创建新的浏览记录
            history = BrowsingHistory(
                user_id=current_user.id,
                product_id=product_id
            )
            db.session.add(history)
        
        db.session.commit()
    
    # 获取该商品的所有评价
    reviews = product.reviews.order_by(Review.timestamp.desc()).all()
    
    # 检查是否已收藏
    is_favorited = False
    if current_user.is_authenticated:
        is_favorited = Favorite.query.filter_by(
            user_id=current_user.id, 
            product_id=product_id
        ).first() is not None
    
    # 检查是否已评价
    has_reviewed = False
    if current_user.is_authenticated:
        has_reviewed = Review.query.filter_by(
            buyer_id=current_user.id,
            product_id=product_id
        ).first() is not None
    
    # 获取与卖家的聊天记录
    messages = []
    if current_user.is_authenticated and current_user.id != product.seller_id:
        messages = Message.query.filter(
            ((Message.sender_id == current_user.id) & (Message.receiver_id == product.seller_id)) |
            ((Message.sender_id == product.seller_id) & (Message.receiver_id == current_user.id)),
            Message.product_id == product_id
        ).order_by(Message.created_at.asc()).all()
        
        # 标记消息为已读
        for msg in messages:
            if msg.receiver_id == current_user.id and not msg.is_read:
                msg.is_read = True
        db.session.commit()
    
    return render_template('product_detail.html', 
                         product=product, 
                         reviews=reviews,
                         is_favorited=is_favorited,
                         has_reviewed=has_reviewed,
                         messages=messages)

@bp.route('/suggest_bargain/<int:product_id>')
@login_required
def suggest_bargain(product_id):
    """议价助手：查库同分类在售价格区间，再交大模型生成 1～2 句建议。"""
    from flask import current_app
    from app.ai.bargain import get_bargain_suggestion
    try:
        product = Product.query.get_or_404(product_id)
        if product.seller_id == current_user.id:
            return jsonify({'success': False, 'message': '不能给自己商品看议价建议'})
        if product.status != 1:
            return jsonify({'success': False, 'message': '该商品暂未在售'})
        if not current_app.config.get('AI_API_KEY'):
            return jsonify({'success': False, 'message': '议价助手暂未配置', 'ai_available': False})
        suggestion = get_bargain_suggestion(product)
        if not suggestion:
            return jsonify({'success': False, 'message': '暂时无法生成建议，请稍后再试'})
        # 终端输出大模型回复，便于调试查看
        print('\n[AI 议价助手] 商品: %s (id=%s)' % (product.title, product_id))
        print('[AI 议价助手] 大模型回复: %s\n' % suggestion)
        return jsonify({'success': True, 'suggestion': suggestion, 'ai_available': True})
    except Exception as e:
        return jsonify({'success': False, 'message': f'服务异常: {str(e)}'}), 500


@bp.route('/send_message/<int:product_id>', methods=['POST'])
@login_required
def send_message(product_id):
    """发送消息给卖家"""
    product = Product.query.get_or_404(product_id)
    
    if product.seller_id == current_user.id:
        return jsonify({'success': False, 'message': '不能给自己发消息'})
    
    content, image_url = parse_chat_payload()
    if not content and not image_url:
        return jsonify({'success': False, 'message': '消息内容不能为空'})
    
    message = Message(
        product_id=product_id,
        sender_id=current_user.id,
        receiver_id=product.seller_id,
        content=content or '[图片]',
        image_url=image_url,
        message_type=message_type_for(content, image_url)
    )
    
    db.session.add(message)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '消息已发送',
        'data': {
            'id': message.id,
            'content': message.content,
            'created_at': message.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'sender_name': current_user.username
        }
    })

@bp.route('/send_price_offer/<int:product_id>', methods=['POST'])
@login_required
def send_price_offer(product_id):
    """发送议价请求"""
    product = Product.query.get_or_404(product_id)
    
    if product.seller_id == current_user.id:
        return jsonify({'success': False, 'message': '不能给自己议价'})
    
    offer_price = request.json.get('offer_price')
    content = request.json.get('content', '')
    
    if not offer_price or float(offer_price) <= 0:
        return jsonify({'success': False, 'message': '请输入有效的议价金额'})
    
    message = Message(
        product_id=product_id,
        sender_id=current_user.id,
        receiver_id=product.seller_id,
        content=content or f'我想以 ¥{offer_price} 的价格购买',
        message_type='price_offer',
        offer_price=float(offer_price)
    )
    
    db.session.add(message)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '议价请求已发送',
        'data': {
            'id': message.id,
            'offer_price': message.offer_price,
            'content': message.content,
            'created_at': message.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
    })

@bp.route('/post_bounty', methods=['GET', 'POST'])
@login_required
def post_bounty():
    """
    发布悬赏
    """
    form = BountyForm()
    if form.validate_on_submit():
        bounty = Bounty(
            title=form.title.data, 
            budget=form.budget.data, 
            desc=form.desc.data,
            user_id=current_user.id
        )
        db.session.add(bounty)
        db.session.commit()

        try:
            from app.ai.bounty_match import match_products_for_bounty, notify_bounty_matches
            matches = match_products_for_bounty(bounty)
            if matches:
                notify_bounty_matches(bounty, matches)
        except Exception:
            pass

        flash('✨ 悬赏发布成功！系统正在为您 AI 匹配在售商品…', 'success')
        return redirect(url_for('buyer.bounty_detail', bounty_id=bounty.id))
    
    return render_template('post_bounty.html', form=form)

@bp.route('/buy/<int:product_id>', methods=['GET', 'POST'])
@login_required
def buy_product(product_id):
    """
    购买商品 - 创建订单
    """
    product = Product.query.get_or_404(product_id)
    
    if product.status != 1:
        flash('⚠️ 手慢了！该商品已被抢走或下架。', 'warning')
        return redirect(url_for('buyer.product_detail', product_id=product_id))
    
    if product.seller_id == current_user.id:
        flash('🚫 您不能购买自己发布的商品。', 'info')
        return redirect(url_for('buyer.product_detail', product_id=product_id))
    
    form = OrderForm()
    if form.validate_on_submit():
        # 生成订单号
        order_no = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
        
        # 创建订单
        order = Order(
            order_no=order_no,
            buyer_id=current_user.id,
            seller_id=product.seller_id,
            product_id=product.id,
            price=product.price,
            address=form.address.data,
            contact=form.contact.data,
            status=1  # 待发货（模拟已付款）
        )
        
        # 更新商品状态
        product.status = 2  # 已下单
        
        db.session.add(order)
        db.session.commit()
        
        flash(f'✅ 订单创建成功！订单号：{order_no}', 'success')
        return redirect(url_for('buyer.my_orders'))
    
    return render_template('buy_product.html', product=product, form=form)

@bp.route('/favorite/<int:product_id>', methods=['POST'])
@login_required
def toggle_favorite(product_id):
    """收藏/取消收藏商品"""
    product = Product.query.get_or_404(product_id)
    favorite = Favorite.query.filter_by(
        user_id=current_user.id,
        product_id=product_id
    ).first()
    
    if favorite:
        db.session.delete(favorite)
        action = '取消收藏'
    else:
        favorite = Favorite(user_id=current_user.id, product_id=product_id)
        db.session.add(favorite)
        action = '收藏'
    
    db.session.commit()
    return jsonify({'success': True, 'action': action})


@bp.route('/report', methods=['POST'])
@login_required
def submit_report():
    """提交举报（商品/评价/用户）。支持表单 POST 与 JSON（AJAX）。"""
    if request.is_json:
        target_type = (request.json.get('target_type') or '').strip()
        target_id = request.json.get('target_id')
        reason = (request.json.get('reason') or '').strip()[:200]
    else:
        target_type = (request.form.get('target_type') or '').strip()
        target_id = request.form.get('target_id')
        reason = (request.form.get('reason') or '').strip()[:200]
    if target_type not in ('product', 'review', 'user') or not target_id:
        if request.is_json or request.wants_json():
            return jsonify({'success': False, 'message': '举报类型或对象无效'}), 400
        flash('举报类型或对象无效', 'warning')
        return redirect(request.referrer or url_for('buyer.index'))
    try:
        target_id = int(target_id)
    except (TypeError, ValueError):
        if request.is_json or request.wants_json():
            return jsonify({'success': False, 'message': '举报对象无效'}), 400
        flash('举报对象无效', 'warning')
        return redirect(request.referrer or url_for('buyer.index'))
    from app.utils.content_check import need_review_by_sensitive
    r = Report(
        reporter_id=current_user.id,
        target_type=target_type,
        target_id=target_id,
        reason=reason or None,
        need_review=need_review_by_sensitive(reason or '')
    )
    db.session.add(r)
    db.session.commit()
    if request.is_json or request.wants_json():
        return jsonify({'success': True, 'message': '举报已提交，管理员会尽快处理'})
    flash('举报已提交，管理员会尽快处理', 'success')
    return redirect(request.referrer or url_for('buyer.index'))


@bp.route('/my_favorites')
@login_required
def my_favorites():
    """我的收藏"""
    favorites = Favorite.query.filter_by(user_id=current_user.id).order_by(Favorite.created_at.desc()).all()
    products = [f.product for f in favorites if f.product.status == 1]
    return render_template('my_favorites.html', products=products)

@bp.route('/browsing_history')
@login_required
def browsing_history():
    """浏览历史"""
    # 获取最近浏览的商品（去重，按最后浏览时间排序）
    history_records = db.session.query(BrowsingHistory).filter_by(
        user_id=current_user.id
    ).order_by(BrowsingHistory.viewed_at.desc()).all()
    
    # 去重：保留每个商品最新的浏览记录
    seen_products = set()
    unique_history = []
    for record in history_records:
        if record.product_id not in seen_products and record.product.status == 1:
            seen_products.add(record.product_id)
            unique_history.append(record)
    
    return render_template('browsing_history.html', history_records=unique_history)

@bp.route('/clear_history', methods=['POST'])
@login_required
def clear_history():
    """清空浏览历史"""
    BrowsingHistory.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    flash('浏览历史已清空', 'success')
    return redirect(url_for('buyer.browsing_history'))

@bp.route('/my_orders')
@login_required
def my_orders():
    """我的订单"""
    orders = Order.query.filter_by(buyer_id=current_user.id).order_by(Order.created_at.desc()).all()
    # 为每个订单检查是否已评价
    for order in orders:
        # 悬赏订单没有product_id，跳过评价检查
        if order.is_bounty_order or order.product_id is None:
            order.has_reviewed = False
        else:
            order.has_reviewed = Review.query.filter_by(
                buyer_id=current_user.id,
                product_id=order.product_id
            ).first() is not None
    return render_template('my_orders.html', orders=orders)

@bp.route('/cancel_order/<int:order_id>', methods=['POST'])
@login_required
def cancel_order(order_id):
    """取消订单"""
    order = Order.query.get_or_404(order_id)
    
    if order.buyer_id != current_user.id:
        return jsonify({'success': False, 'message': '无权操作'})
    
    if order.status not in [0, 1]:  # 只能取消待付款和待发货的订单
        return jsonify({'success': False, 'message': '当前订单状态不能取消'})
    
    order.status = 4  # 已取消
    
    # 恢复商品状态
    if order.product is not None and order.product.status == 2:
        order.product.status = 1# 恢复为在售
    
    db.session.commit()
    return jsonify({'success': True, 'message': '订单已取消'})

@bp.route('/review/<int:order_id>', methods=['GET', 'POST'])
@login_required
def review_order(order_id):
    """评价订单"""
    order = Order.query.get_or_404(order_id)
    
    if order.buyer_id != current_user.id:
        flash('无权访问', 'danger')
        return redirect(url_for('buyer.my_orders'))
    
    if order.status != 3:
        flash('订单未完成，无法评价', 'warning')
        return redirect(url_for('buyer.my_orders'))
    
    # 检查是否已评价
    existing_review = Review.query.filter_by(
        buyer_id=current_user.id,
        product_id=order.product_id
    ).first()
    
    if existing_review:
        flash('您已评价过该商品', 'info')
        return redirect(url_for('buyer.my_orders'))
    
    form = ReviewForm()
    if form.validate_on_submit():
        from app.utils.content_check import need_review_by_sensitive
        content = form.content.data or ''
        review = Review(
            buyer_id=current_user.id,
            seller_id=order.seller_id,
            product_id=order.product_id,
            rating=form.rating.data,
            content=content,
            need_review=need_review_by_sensitive(content)
        )
        
        # 更新卖家信誉分
        seller = order.seller
        if form.rating.data >= 4:
            seller.credit_score += 5
        elif form.rating.data <= 2:
            seller.credit_score = max(0, seller.credit_score - 5)
        
        db.session.add(review)
        db.session.commit()
        
        flash('评价提交成功！', 'success')
        return redirect(url_for('buyer.my_orders'))
    
    return render_template('review_order.html', order=order, form=form)

@bp.route('/confirm_receipt/<int:order_id>')
@login_required
def confirm_receipt(order_id):
    """确认收货"""
    order = Order.query.get_or_404(order_id)
    
    if order.buyer_id != current_user.id:
        flash('无权操作', 'danger')
        return redirect(url_for('buyer.my_orders'))
    
    if order.status != 2:
        flash('订单状态不正确', 'warning')
        return redirect(url_for('buyer.my_orders'))
    
    order.status = 3  # 已完成
    order.completed_at = datetime.utcnow()
    if order.product is not None:
        order.product.status = 3  # 普通商品订单更新为已售出# 已售出
    
    db.session.commit()
    flash('确认收货成功！', 'success')
    return redirect(url_for('buyer.my_orders'))

@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """个人中心"""
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        old_identity = (
            current_user.real_name or '',
            current_user.student_id or '',
            current_user.college or '',
        )
        current_user.username = form.username.data
        current_user.email = form.email.data or None
        current_user.avatar = form.avatar.data or current_user.avatar
        current_user.real_name = form.real_name.data.strip() or None
        current_user.phone = form.phone.data.strip() or None
        current_user.student_id = form.student_id.data.strip() or None
        current_user.address = form.address.data.strip() or None
        current_user.bio = form.bio.data.strip() or None
        current_user.enrollment_year = form.enrollment_year.data
        current_user.graduation_year = form.graduation_year.data
        current_user.college = form.college.data.strip() or None
        current_user.major = form.major.data.strip() or None
        current_user.student_type = form.student_type.data.strip() or None

        new_identity = (
            current_user.real_name or '',
            current_user.student_id or '',
            current_user.college or '',
        )
        verification_cancelled = current_user.is_student_verified and old_identity != new_identity
        if verification_cancelled:
            current_user.is_student_verified = False
            current_user.student_verified_at = None
        
        db.session.commit()
        if verification_cancelled:
            flash('个人资料更新成功；认证信息已变更，请等待管理员重新认证。', 'warning')
        else:
            flash('个人资料更新成功！', 'success')
        return redirect(url_for('buyer.profile'))
    
    # 统计数据
    my_orders_count = Order.query.filter_by(buyer_id=current_user.id).count()
    my_favorites_count = Favorite.query.filter_by(user_id=current_user.id).count()
    my_products_count = Product.query.filter_by(seller_id=current_user.id).count() if current_user.role == 'seller' else 0
    my_bounties_count = Bounty.query.filter_by(user_id=current_user.id).count()
    
    return render_template('profile.html', 
                         form=form,
                         orders_count=my_orders_count,
                         favorites_count=my_favorites_count,
                         products_count=my_products_count,
                         bounties_count=my_bounties_count)

@bp.route('/my_products')
@login_required
def my_products():
    """我的发布（买家查看自己发布的商品）"""
    products = Product.query.filter_by(seller_id=current_user.id).order_by(Product.timestamp.desc()).all()
    return render_template('my_products.html', products=products)

@bp.route('/cart')
@login_required
def cart():
    """购物车页面"""
    cart_items = Cart.query.filter_by(user_id=current_user.id).all()
    # 过滤掉已下架或已售出的商品
    valid_items = [item for item in cart_items if item.product.status == 1]
    total_price = sum([item.product.price * item.quantity for item in valid_items])
    return render_template('cart.html', cart_items=valid_items, total_price=total_price)

@bp.route('/add_to_cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    """添加商品到购物车"""
    product = Product.query.get_or_404(product_id)
    
    if product.status != 1:
        return jsonify({'success': False, 'message': '商品已下架或已售出'})
    
    if product.seller_id == current_user.id:
        return jsonify({'success': False, 'message': '不能购买自己发布的商品'})
    
    # 检查是否已在购物车中
    cart_item = Cart.query.filter_by(
        user_id=current_user.id,
        product_id=product_id
    ).first()
    
    if cart_item:
        cart_item.quantity += 1
        cart_item.updated_at = datetime.utcnow()
    else:
        cart_item = Cart(
            user_id=current_user.id,
            product_id=product_id,
            quantity=1
        )
        db.session.add(cart_item)
    
    db.session.commit()
    return jsonify({'success': True, 'message': '已添加到购物车'})

@bp.route('/remove_from_cart/<int:cart_id>', methods=['POST'])
@login_required
def remove_from_cart(cart_id):
    """从购物车移除商品"""
    cart_item = Cart.query.get_or_404(cart_id)
    
    if cart_item.user_id != current_user.id:
        flash('无权操作', 'danger')
        return redirect(url_for('buyer.cart'))
    
    db.session.delete(cart_item)
    db.session.commit()
    flash('已从购物车移除', 'success')
    return redirect(url_for('buyer.cart'))

@bp.route('/update_cart/<int:cart_id>', methods=['POST'])
@login_required
def update_cart(cart_id):
    """更新购物车商品数量"""
    cart_item = Cart.query.get_or_404(cart_id)
    
    if cart_item.user_id != current_user.id:
        return jsonify({'success': False, 'message': '无权操作'})
    
    quantity = request.json.get('quantity', 1)
    if quantity < 1:
        quantity = 1
    
    cart_item.quantity = quantity
    cart_item.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'quantity': quantity,
        'subtotal': cart_item.product.price * quantity
    })

@bp.route('/cart/checkout', methods=['GET', 'POST'])
@login_required
def cart_checkout():
    """购物车结算"""
    cart_items = Cart.query.filter_by(user_id=current_user.id).all()
    valid_items = [item for item in cart_items if item.product.status == 1]
    
    if not valid_items:
        flash('购物车为空', 'warning')
        return redirect(url_for('buyer.cart'))
    
    form = OrderForm()
    if form.validate_on_submit():
        # 为每个商品创建订单
        order_nos = []
        for item in valid_items:
            order_no = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
            order = Order(
                order_no=order_no,
                buyer_id=current_user.id,
                seller_id=item.product.seller_id,
                product_id=item.product_id,
                price=item.product.price * item.quantity,
                address=form.address.data,
                contact=form.contact.data,
                status=1  # 待发货
            )
            # 更新商品状态
            item.product.status = 2  # 已下单
            # 删除购物车项
            db.session.delete(item)
            db.session.add(order)
            order_nos.append(order_no)
        
        db.session.commit()
        flash(f'✅ 成功创建 {len(order_nos)} 个订单！', 'success')
        return redirect(url_for('buyer.my_orders'))
    
    total_price = sum([item.product.price * item.quantity for item in valid_items])
    return render_template('cart_checkout.html', cart_items=valid_items, total_price=total_price, form=form)

@bp.route('/cart/count')
@login_required
def cart_count():
    """获取购物车商品数量（用于AJAX）"""
    count = Cart.query.filter_by(user_id=current_user.id).count()
    return jsonify({'count': count})

@bp.route('/messages')
@login_required
def my_messages():
    """我的消息列表：含按商品分组的买卖家对话 + 与客服的对话"""
    # 获取与我相关的所有对话（按商品分组）
    sent_messages = Message.query.filter_by(sender_id=current_user.id).all()
    received_messages = Message.query.filter_by(receiver_id=current_user.id).all()
    
    # 按商品和对话对象分组
    conversations = {}
    for msg in sent_messages + received_messages:
        # 跳过商品或用户已被删除的消息（与客服的对话在下面单独处理）
        if msg.product is None:
            continue
        
        other_user = msg.sender if msg.sender_id != current_user.id else msg.receiver
        if other_user is None:
            continue
        
        key = (msg.product_id, msg.sender_id if msg.sender_id != current_user.id else msg.receiver_id)
        if key not in conversations:
            conversations[key] = {
                'product': msg.product,
                'other_user': other_user,
                'last_message': msg,
                'unread_count': 0,
                'is_service': False
            }
        else:
            if msg.created_at > conversations[key]['last_message'].created_at:
                conversations[key]['last_message'] = msg
        
        if msg.receiver_id == current_user.id and not msg.is_read:
            conversations[key]['unread_count'] += 1
    
    conversation_list = list(conversations.values())
    
    # 增加与客服的对话（无商品关联的消息）
    kefu = _get_service_user()
    if kefu:
        service_msgs = Message.query.filter(
            Message.product_id.is_(None),
            Message.bounty_id.is_(None),
            ((Message.sender_id == current_user.id) & (Message.receiver_id == kefu.id)) |
            ((Message.sender_id == kefu.id) & (Message.receiver_id == current_user.id))
        ).order_by(Message.created_at.desc()).all()
        if service_msgs:
            last = service_msgs[0]
            unread = sum(1 for m in service_msgs if m.receiver_id == current_user.id and not m.is_read)
            conversation_list.append({
                'product': None,
                'other_user': kefu,
                'last_message': last,
                'unread_count': unread,
                'is_service': True
            })
    
    # 按最后消息时间排序
    conversation_list.sort(key=lambda x: x['last_message'].created_at, reverse=True)
    
    return render_template('my_messages.html', conversations=conversation_list)


def _get_service_user():
    """获取客服账号（第一个 role=service 的用户）。"""
    return User.query.filter_by(role='service').first()


@bp.route('/service_feedback', methods=['GET', 'POST'])
@login_required
def service_feedback():
    """联系客服 / 问题反馈：买家或卖家与客服的对话（无商品关联）。"""
    kefu = _get_service_user()
    if not kefu:
        flash('客服功能暂未开放', 'warning')
        return redirect(url_for('buyer.index'))
    # 仅买家、卖家可反馈；客服与管理员用各自后台
    if current_user.role not in ('buyer', 'seller'):
        flash('请使用客服工作台或管理员后台', 'info')
        return redirect(url_for('buyer.index'))
    messages = Message.query.filter(
        Message.product_id.is_(None),
        Message.bounty_id.is_(None),
        ((Message.sender_id == current_user.id) & (Message.receiver_id == kefu.id)) |
        ((Message.sender_id == kefu.id) & (Message.receiver_id == current_user.id))
    ).order_by(Message.created_at.asc()).all()
    # 标记为已读
    for m in messages:
        if m.receiver_id == current_user.id and not m.is_read:
            m.is_read = True
    db.session.commit()
    form = MessageForm()
    if form.validate_on_submit():
        content = form.content.data.strip()
        image_url = None
        from app.utils.upload import save_uploaded_image
        if 'image' in request.files:
            image_url = save_uploaded_image(request.files.get('image'), subdir='uploads/chat')
        if not content and not image_url:
            flash('请输入文字或选择图片', 'warning')
            return redirect(url_for('buyer.service_feedback'))
        msg = Message(
            sender_id=current_user.id,
            receiver_id=kefu.id,
            content=content or '[图片]',
            image_url=image_url,
            message_type=message_type_for(content, image_url),
            product_id=None,
            bounty_id=None
        )
        db.session.add(msg)
        # 确保该用户与客服的工单存在，并可选更新分类
        conv = ServiceConversation.query.filter_by(user_id=current_user.id).first()
        if not conv:
            conv = ServiceConversation(user_id=current_user.id, status='pending')
            db.session.add(conv)
        cat = (request.form.get('category') or '').strip()
        if cat in ('order', 'product', 'account', 'other'):
            conv.category = {'order': '订单问题', 'product': '商品问题', 'account': '账号问题', 'other': '其他'}[cat]
        db.session.commit()
        flash('已发送，客服会尽快回复', 'success')
        return redirect(url_for('buyer.service_feedback'))
    return render_template('service_feedback.html', messages=messages, service_user=kefu, form=form)


@bp.route('/send_service_message', methods=['POST'])
@login_required
def send_service_message():
    """AJAX 发送一条消息给客服。"""
    kefu = _get_service_user()
    if not kefu or current_user.role not in ('buyer', 'seller'):
        return jsonify({'success': False, 'message': '无权操作'})
    data = request.get_json(silent=True) or {}
    content, image_url = parse_chat_payload()
    if not content and not image_url:
        content = (data.get('content') or '').strip()
    if not content and not image_url:
        return jsonify({'success': False, 'message': '消息内容不能为空'})
    msg = Message(
        sender_id=current_user.id,
        receiver_id=kefu.id,
        content=content or '[图片]',
        image_url=image_url,
        message_type=message_type_for(content, image_url),
        product_id=None,
        bounty_id=None
    )
    db.session.add(msg)
    db.session.commit()
    return jsonify({
        'success': True,
        'message': '已发送',
        'msg': {'id': msg.id, 'content': msg.content, 'created_at': msg.created_at.strftime('%Y-%m-%d %H:%M:%S')}
    })


# ==================== 悬赏接单相关功能 ====================

@bp.route('/apply_bounty/<int:bounty_id>', methods=['POST'])
@login_required
def apply_bounty(bounty_id):
    """响应悬赏：多人可同时申请，由发布者选定一人。"""
    bounty = Bounty.query.get_or_404(bounty_id)

    if bounty.status != 0:
        return jsonify({'success': False, 'message': '该悬赏已有人沟通或已结束，无法响应'})

    if bounty.user_id == current_user.id:
        return jsonify({'success': False, 'message': '不能响应自己发布的悬赏'})

    existing = BountyApplicant.query.filter_by(bounty_id=bounty_id, user_id=current_user.id).first()
    if existing:
        return jsonify({'success': False, 'message': '您已响应过该悬赏，请等待发布者选择'})

    data = request.get_json(silent=True) or {}
    product_id = data.get('product_id')
    note = (data.get('message') or '').strip()

    product = None
    if product_id:
        product = Product.query.get(int(product_id))
        if not product or product.seller_id != current_user.id or product.status != 1:
            return jsonify({'success': False, 'message': '请选择您本人在售的有效商品'})

    applicant = BountyApplicant(
        bounty_id=bounty.id,
        user_id=current_user.id,
        product_id=product.id if product else None,
        message=note or (f'我想响应您的悬赏，可提供「{product.title}」' if product else '我想响应您的悬赏'),
        status='pending',
    )
    db.session.add(applicant)

    tip = f'用户 {current_user.username} 响应了您的悬赏「{bounty.title}」'
    if product:
        tip += f'，关联在售商品「{product.title}」（¥{product.price}）'
    if note:
        tip += f'。留言：{note}'
    tip += '。请在「我的悬赏」中查看并选择合适卖家。'

    db.session.add(Message(
        bounty_id=bounty.id,
        sender_id=current_user.id,
        receiver_id=bounty.user_id,
        content=tip,
        message_type='system',
    ))
    db.session.commit()

    return jsonify({
        'success': True,
        'message': '响应成功！发布者将从所有响应者中选定一人，请留意消息通知',
        'bounty_id': bounty.id,
        'applicant_count': bounty.applicants.filter_by(status='pending').count(),
    })


@bp.route('/accept_bounty/<int:bounty_id>', methods=['POST'])
@login_required
def accept_bounty(bounty_id):
    """兼容旧前端：等同于 apply_bounty。"""
    return apply_bounty(bounty_id)


@bp.route('/select_applicant/<int:applicant_id>', methods=['POST'])
@login_required
def select_applicant(applicant_id):
    """发布者从多名响应者中选定一人进入沟通。"""
    applicant = BountyApplicant.query.get_or_404(applicant_id)
    bounty = applicant.bounty

    if bounty.user_id != current_user.id:
        return jsonify({'success': False, 'message': '只有发布者可以选择响应者'})
    if bounty.status != 0:
        return jsonify({'success': False, 'message': '该悬赏已进入沟通或已结束'})
    if applicant.status != 'pending':
        return jsonify({'success': False, 'message': '该响应已处理'})

    bounty.status = 1
    bounty.accepter_id = applicant.user_id
    bounty.accepted_at = datetime.utcnow()
    applicant.status = 'selected'

    for other in bounty.applicants.filter(BountyApplicant.id != applicant.id).all():
        if other.status == 'pending':
            other.status = 'rejected'
            db.session.add(Message(
                bounty_id=bounty.id,
                sender_id=bounty.user_id,
                receiver_id=other.user_id,
                content=f'悬赏「{bounty.title}」发布者已选择其他卖家，感谢您的响应。',
                message_type='system',
            ))

    db.session.add(Message(
        bounty_id=bounty.id,
        sender_id=bounty.user_id,
        receiver_id=applicant.user_id,
        content=f'您已被选为悬赏「{bounty.title}」的卖家，请与发布者沟通细节。',
        message_type='text',
    ))
    db.session.commit()

    return jsonify({
        'success': True,
        'message': '已选定卖家，可进入沟通',
        'bounty_id': bounty.id,
    })


@bp.route('/bounty/<int:bounty_id>')
@login_required
def bounty_detail(bounty_id):
    """悬赏详情：AI 匹配商品、响应者列表（发布者）。"""
    bounty = Bounty.query.get_or_404(bounty_id)
    is_author = bounty.user_id == current_user.id
    is_accepter = bounty.accepter_id == current_user.id
    my_application = BountyApplicant.query.filter_by(
        bounty_id=bounty_id, user_id=current_user.id
    ).first()

    if not is_author and not is_accepter and not my_application and bounty.status != 0:
        flash('无权查看该悬赏', 'warning')
        return redirect(url_for('buyer.index'))

    ai_matches = []
    if is_author or bounty.status == 0:
        try:
            from app.ai.bounty_match import match_products_for_bounty, explain_match
            raw = match_products_for_bounty(bounty)
            ai_matches = [
                {'product': p, 'score': s, 'reason': explain_match(bounty, p, s)}
                for p, s in raw
            ]
        except Exception:
            ai_matches = []

    applicants = []
    if is_author and bounty.status == 0:
        applicants = bounty.applicants.filter_by(status='pending').order_by(
            BountyApplicant.created_at.asc()
        ).all()

    my_products = []
    if current_user.role == 'seller' and bounty.status == 0 and not is_author:
        my_products = Product.query.filter_by(seller_id=current_user.id, status=1).order_by(
            Product.timestamp.desc()
        ).limit(30).all()

    return render_template(
        'bounty_detail.html',
        bounty=bounty,
        is_author=is_author,
        ai_matches=ai_matches,
        applicants=applicants,
        my_application=my_application,
        my_products=my_products,
    )

@bp.route('/bounty_chat/<int:bounty_id>')
@login_required
def bounty_chat(bounty_id):
    """悬赏聊天页面"""
    bounty = Bounty.query.get_or_404(bounty_id)
    
    # 检查权限：只有发布者和接单者可以查看
    if bounty.user_id != current_user.id and bounty.accepter_id != current_user.id:
        flash('无权访问该悬赏对话', 'danger')
        return redirect(url_for('buyer.index'))
    
    # 获取聊天记录
    messages = Message.query.filter_by(bounty_id=bounty_id).order_by(Message.created_at.asc()).all()
    
    # 标记消息为已读
    for msg in messages:
        if msg.receiver_id == current_user.id and not msg.is_read:
            msg.is_read = True
    db.session.commit()
    
    # 判断当前用户角色
    is_author = (bounty.user_id == current_user.id)
    other_user = bounty.accepter if is_author else bounty.author
    
    return render_template('bounty_chat.html',
                         bounty=bounty,
                         messages=messages,
                         is_author=is_author,
                         other_user=other_user)

@bp.route('/send_bounty_message/<int:bounty_id>', methods=['POST'])
@login_required
def send_bounty_message(bounty_id):
    """发送悬赏聊天消息"""
    bounty = Bounty.query.get_or_404(bounty_id)
    
    # 检查权限
    if bounty.user_id != current_user.id and bounty.accepter_id != current_user.id:
        return jsonify({'success': False, 'message': '无权发送消息'})
    
    content, image_url = parse_chat_payload()
    if not content and not image_url:
        return jsonify({'success': False, 'message': '消息内容不能为空'})
    
    receiver_id = bounty.user_id if current_user.id == bounty.accepter_id else bounty.accepter_id
    
    message = Message(
        bounty_id=bounty_id,
        sender_id=current_user.id,
        receiver_id=receiver_id,
        content=content or '[图片]',
        image_url=image_url,
        message_type=message_type_for(content, image_url)
    )
    
    db.session.add(message)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '消息已发送',
        'data': {
            'id': message.id,
            'content': message.content,
            'created_at': message.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'sender_name': current_user.username
        }
    })

@bp.route('/create_bounty_order/<int:bounty_id>', methods=['POST'])
@login_required
def create_bounty_order(bounty_id):
    """创建悬赏订单（从聊天页面）"""
    bounty = Bounty.query.get_or_404(bounty_id)
    
    # 只有悬赏发布者可以创建订单
    if bounty.user_id != current_user.id:
        return jsonify({'success': False, 'message': '只有发布者可以创建订单'})
    
    if bounty.status != 1:
        return jsonify({'success': False, 'message': '悬赏状态不正确'})
    
    # 获取表单数据
    data = request.json
    final_price = data.get('price', bounty.budget)
    address = data.get('address', '').strip()
    contact = data.get('contact', '').strip()
    
    if not address or not contact:
        return jsonify({'success': False, 'message': '请填写完整的收货信息'})
    
    # 生成订单号
    order_no = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
    
    # 创建订单
    order = Order(
        order_no=order_no,
        buyer_id=bounty.user_id,  # 发布者是买家
        seller_id=bounty.accepter_id,  # 接单者是卖家
        product_id=None,  # 悬赏订单没有关联商品
        price=float(final_price),
        address=address,
        contact=contact,
        status=1,  # 待发货（模拟已付款）
        is_bounty_order=True
    )
    
    # 更新悬赏状态
    bounty.status = 2  # 已完成
    bounty.order_id = order.id
    
    db.session.add(order)
    db.session.commit()
    
    # 关联订单
    bounty.order_id = order.id
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'订单创建成功！订单号：{order_no}',
        'order_no': order_no
    })

@bp.route('/bounty/<int:bounty_id>/ai_matches')
@login_required
def bounty_ai_matches(bounty_id):
    """API：悬赏 AI 匹配在售商品。"""
    bounty = Bounty.query.get_or_404(bounty_id)
    if bounty.user_id != current_user.id and bounty.status != 0:
        return jsonify({'success': False, 'message': '无权查看'}), 403
    try:
        from app.ai.bounty_match import match_products_for_bounty, explain_match
        raw = match_products_for_bounty(bounty)
        items = []
        for p, score in raw:
            items.append({
                'product_id': p.id,
                'title': p.title,
                'price': p.price,
                'image_url': p.image_url,
                'seller': p.seller.username,
                'score': round(score, 3),
                'reason': explain_match(bounty, p, score),
            })
        return jsonify({'success': True, 'matches': items})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/my_bounties')
@login_required
def my_bounties():
    """我的悬赏（发布的和接单的）"""
    # 我发布的悬赏
    posted_bounties = Bounty.query.filter_by(user_id=current_user.id).order_by(Bounty.created_at.desc()).all()
    for b in posted_bounties:
        b._pending_applicants = b.applicants.filter_by(status='pending').order_by(
            BountyApplicant.created_at.asc()
        ).all()
    
    accepted_bounties = Bounty.query.filter_by(accepter_id=current_user.id).order_by(Bounty.accepted_at.desc()).all()
    
    return render_template('my_bounties.html',
                         posted_bounties=posted_bounties,
                         accepted_bounties=accepted_bounties)

@bp.route('/cancel_bounty/<int:bounty_id>', methods=['POST'])
@login_required
def cancel_bounty(bounty_id):
    """取消悬赏"""
    bounty = Bounty.query.get_or_404(bounty_id)
    
    # 只有发布者可以取消
    if bounty.user_id != current_user.id:
        return jsonify({'success': False, 'message': '只有发布者可以取消悬赏'})
    
    # 只有待接单状态可以取消
    if bounty.status != 0:
        return jsonify({'success': False, 'message': '该悬赏无法取消'})
    
    bounty.status = 3  # 已取消
    db.session.commit()
    
    return jsonify({'success': True, 'message': '悬赏已取消'})
