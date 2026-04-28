from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, SelectField, TextAreaField, DateField, IntegerField, FileField
from wtforms.validators import DataRequired, Length, Email, EqualTo, Optional, NumberRange
from flask_wtf.file import FileAllowed, FileRequired
from app.models import User, Role, DeviceType, Location, DangerLevel

class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(1, 64)])
    password = PasswordField('密码', validators=[DataRequired()])
    remember_me = BooleanField('记住我')
    submit = SubmitField('登录')

class RegistrationForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(1, 64)])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    name = StringField('姓名', validators=[DataRequired(), Length(1, 64)])
    phone = StringField('电话', validators=[Length(0, 20)])
    role_id = SelectField('角色', coerce=int, validators=[DataRequired()])
    password = PasswordField('密码', validators=[
        DataRequired(),
        EqualTo('password2', message='两次输入的密码必须一致')
    ])
    password2 = PasswordField('确认密码', validators=[DataRequired()])
    submit = SubmitField('注册')
    
    def __init__(self, *args, **kwargs):
        super(RegistrationForm, self).__init__(*args, **kwargs)
        self.role_id.choices = [(role.id, role.name) for role in Role.query.order_by(Role.name).all()]

class UserEditForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(1, 64)])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    name = StringField('姓名', validators=[DataRequired(), Length(1, 64)])
    phone = StringField('电话', validators=[Length(0, 20)])
    role_id = SelectField('角色', coerce=int, validators=[DataRequired()])
    is_active = BooleanField('是否激活')
    submit = SubmitField('保存')
    
    def __init__(self, *args, **kwargs):
        super(UserEditForm, self).__init__(*args, **kwargs)
        self.role_id.choices = [(role.id, role.name) for role in Role.query.order_by(Role.name).all()]

class DeviceTypeForm(FlaskForm):
    name = StringField('设备类型名称', validators=[DataRequired(), Length(1, 64)])
    description = TextAreaField('描述', validators=[Length(0, 500)])
    submit = SubmitField('保存')

class LocationForm(FlaskForm):
    name = StringField('位置名称', validators=[DataRequired(), Length(1, 128)])
    parent_id = SelectField('上级位置', coerce=int, validators=[Optional()])
    description = TextAreaField('描述', validators=[Length(0, 500)])
    submit = SubmitField('保存')
    
    def __init__(self, *args, **kwargs):
        super(LocationForm, self).__init__(*args, **kwargs)
        self.parent_id.choices = [(0, '无')] + [(loc.id, loc.name) for loc in Location.query.order_by(Location.name).all()]

class DeviceForm(FlaskForm):
    name = StringField('设备名称', validators=[DataRequired(), Length(1, 128)])
    code = StringField('设备编号', validators=[DataRequired(), Length(1, 64)])
    device_type_id = SelectField('设备类型', coerce=int, validators=[DataRequired()])
    location_id = SelectField('存放位置', coerce=int, validators=[Optional()])
    model = StringField('型号', validators=[Length(0, 64)])
    manufacturer = StringField('生产厂家', validators=[Length(0, 128)])
    purchase_date = DateField('购买日期', validators=[Optional()])
    install_date = DateField('安装日期', validators=[Optional()])
    inspection_cycle_days = IntegerField('巡查周期(天)', validators=[NumberRange(min=1)], default=30)
    status = SelectField('状态', choices=[('normal', '正常'), ('maintenance', '维护中'), ('fault', '故障')], default='normal')
    description = TextAreaField('描述', validators=[Length(0, 1000)])
    submit = SubmitField('保存')
    
    def __init__(self, *args, **kwargs):
        super(DeviceForm, self).__init__(*args, **kwargs)
        self.device_type_id.choices = [(dt.id, dt.name) for dt in DeviceType.query.order_by(DeviceType.name).all()]
        self.location_id.choices = [(0, '无')] + [(loc.id, loc.name) for loc in Location.query.order_by(Location.name).all()]

class InspectionItemForm(FlaskForm):
    name = StringField('检查项名称', validators=[DataRequired(), Length(1, 128)])
    device_type_id = SelectField('适用设备类型', coerce=int, validators=[DataRequired()])
    check_type = SelectField('检查类型', choices=[('boolean', '是/否'), ('text', '文本'), ('select', '选择')], default='boolean')
    check_options = TextAreaField('选项(每行一个)', validators=[Length(0, 500)])
    required = BooleanField('必填', default=True)
    order = IntegerField('排序', default=0)
    description = TextAreaField('描述', validators=[Length(0, 500)])
    is_active = BooleanField('启用', default=True)
    submit = SubmitField('保存')
    
    def __init__(self, *args, **kwargs):
        super(InspectionItemForm, self).__init__(*args, **kwargs)
        self.device_type_id.choices = [(dt.id, dt.name) for dt in DeviceType.query.order_by(DeviceType.name).all()]

class HiddenDangerForm(FlaskForm):
    title = StringField('隐患标题', validators=[DataRequired(), Length(1, 256)])
    danger_level_id = SelectField('隐患等级', coerce=int, validators=[DataRequired()])
    description = TextAreaField('隐患描述', validators=[DataRequired(), Length(1, 2000)])
    photos = FileField('照片', validators=[
        FileAllowed(['jpg', 'jpeg', 'png', 'gif'], '只允许上传图片文件')
    ], multiple=True)
    submit = SubmitField('上报隐患')
    
    def __init__(self, *args, **kwargs):
        super(HiddenDangerForm, self).__init__(*args, **kwargs)
        self.danger_level_id.choices = [(dl.id, dl.name) for dl in DangerLevel.query.order_by(DangerLevel.id).all()]

class RectificationForm(FlaskForm):
    action = SelectField('处理方式', choices=[('assign', '指派整改'), ('rectify', '完成整改'), ('verify', '审核通过'), ('reject', '驳回'), ('close', '关闭')], validators=[DataRequired()])
    description = TextAreaField('处理说明', validators=[DataRequired(), Length(1, 2000)])
    photos = FileField('整改照片', validators=[
        FileAllowed(['jpg', 'jpeg', 'png', 'gif'], '只允许上传图片文件')
    ], multiple=True)
    submit = SubmitField('提交')

class ReportForm(FlaskForm):
    title = StringField('报告标题', validators=[DataRequired(), Length(1, 256)])
    report_type = SelectField('报告类型', choices=[('daily', '日报'), ('weekly', '周报'), ('monthly', '月报'), ('custom', '自定义')], default='daily')
    start_date = DateField('开始日期', validators=[Optional()])
    end_date = DateField('结束日期', validators=[Optional()])
    submit = SubmitField('生成报告')
