from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, SubmitField, FloatField, SelectField, TextAreaField, IntegerField, EmailField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired()])
    password = PasswordField('密码', validators=[DataRequired()])
    submit = SubmitField('登录')

class RegisterForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=2, max=20)])
    password = PasswordField('密码', validators=[DataRequired()])
    role = SelectField('注册角色', choices=[('buyer', '普通买家'), ('seller', '认证卖家')])
    submit = SubmitField('注册')

class ProductForm(FlaskForm):
    title = StringField('商品标题', validators=[DataRequired()])
    price = FloatField('价格', validators=[DataRequired()])
    category = SelectField('商品分类', choices=[
        ('second', '二手闲置 (孤品)'), 
        ('creative', '校园文创 (设计)'), 
        ('agri', '助农特产 (食品)')
    ])
    condition = SelectField('新旧程度', choices=[
        ('new', '全新未使用'),
        ('like_new', '九成新'),
        ('good', '八成新'),
        ('used', '七成新及以下'),
    ], validators=[DataRequired()])
    trade_method = SelectField('交易方式', choices=[
        ('meetup', '线下面交'),
        ('shipping', '邮寄'),
        ('negotiable', '双方协商'),
    ], validators=[DataRequired()])
    image_file = FileField('上传图片', validators=[Optional(), FileAllowed(['jpg', 'jpeg', 'png', 'webp', 'gif'], '仅支持图片文件')])
    image_url = StringField('图片链接（可选）', validators=[Optional()])
    desc = TextAreaField('商品描述 / 产地')
    submit = SubmitField('立即发布')

class BountyForm(FlaskForm):
    title = StringField('求购物品名称', validators=[DataRequired()])
    budget = FloatField('你的预算', validators=[DataRequired()])
    desc = TextAreaField('详细需求描述')
    submit = SubmitField('发布悬赏')

class ReviewForm(FlaskForm):
    rating = IntegerField('评分', validators=[DataRequired(), NumberRange(min=1, max=5, message='评分必须在1-5之间')])
    content = TextAreaField('评价内容', validators=[DataRequired(), Length(min=5, max=500)])
    submit = SubmitField('提交评价')

class ProfileForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=2, max=20)])
    email = EmailField('邮箱', validators=[Optional()])
    avatar = StringField('头像链接', validators=[Optional()])
    real_name = StringField('真实姓名', validators=[Optional(), Length(max=64)])
    phone = StringField('手机号', validators=[Optional(), Length(max=20)])
    student_id = StringField('学号', validators=[Optional(), Length(max=32)])
    address = StringField('地址', validators=[Optional(), Length(max=200)])
    bio = TextAreaField('个人简介', validators=[Optional(), Length(max=500)])
    # 校园学生信息
    enrollment_year = IntegerField('入学年份', validators=[Optional(), NumberRange(min=1990, max=2030, message='请填写合理年份')])
    graduation_year = IntegerField('毕业年份', validators=[Optional(), NumberRange(min=1990, max=2035, message='请填写合理年份')])
    college = StringField('学院', validators=[Optional(), Length(max=80)])
    major = StringField('专业', validators=[Optional(), Length(max=80)])
    student_type = SelectField('学历层次', choices=[
        ('', '请选择'),
        ('undergrad', '本科'),
        ('master', '硕士'),
        ('doctor', '博士'),
        ('other', '其他'),
    ], validators=[Optional()])
    submit = SubmitField('保存修改')

class OrderForm(FlaskForm):
    address = StringField('收货地址', validators=[DataRequired(), Length(min=5, max=200)])
    contact = StringField('联系方式', validators=[DataRequired(), Length(min=5, max=64)])
    submit = SubmitField('确认下单')
class MessageForm(FlaskForm):
    content = TextAreaField('消息内容', validators=[DataRequired(), Length(min=1, max=500)])
    submit = SubmitField('发送')

class PriceOfferForm(FlaskForm):
    offer_price = FloatField('议价金额', validators=[DataRequired(), NumberRange(min=0.01)])
    content = TextAreaField('留言说明', validators=[Optional(), Length(max=200)])
    submit = SubmitField('发送议价')
