from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

class Role(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    description = db.Column(db.String(256))
    users = db.relationship('User', backref='role', lazy='dynamic')
    
    @staticmethod
    def init_roles():
        roles = {
            'administrator': '系统管理员，拥有全部权限',
            'manager': '管理人员，可以查看和管理所有数据',
            'inspector': '巡查人员，可以进行巡查和上报隐患',
            'rectifier': '整改人员，可以处理整改任务'
        }
        for role_name, desc in roles.items():
            role = Role.query.filter_by(name=role_name).first()
            if not role:
                role = Role(name=role_name, description=desc)
                db.session.add(role)
        db.session.commit()
    
    def __repr__(self):
        return f'<Role {self.name}>'

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True, nullable=False)
    email = db.Column(db.String(120), unique=True, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(64), nullable=False)
    phone = db.Column(db.String(20))
    role_id = db.Column(db.Integer, db.ForeignKey('role.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    inspection_records = db.relationship('InspectionRecord', backref='inspector', lazy='dynamic')
    hidden_dangers = db.relationship('HiddenDanger', backref='reporter', lazy='dynamic')
    rectifications = db.relationship('Rectification', backref='handler', lazy='dynamic')
    
    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')
    
    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_role(self, role_name):
        return self.role and self.role.name == role_name
    
    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class DeviceType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    description = db.Column(db.Text)
    devices = db.relationship('Device', backref='device_type', lazy='dynamic')
    inspection_items = db.relationship('InspectionItem', backref='device_type', lazy='dynamic')
    
    def __repr__(self):
        return f'<DeviceType {self.name}>'

class Location(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('location.id'))
    description = db.Column(db.Text)
    children = db.relationship('Location', backref=db.backref('parent', remote_side=[id]), lazy='dynamic')
    devices = db.relationship('Device', backref='location', lazy='dynamic')
    
    def __repr__(self):
        return f'<Location {self.name}>'

class Device(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    code = db.Column(db.String(64), unique=True, index=True, nullable=False)
    qr_code = db.Column(db.String(256))
    device_type_id = db.Column(db.Integer, db.ForeignKey('device_type.id'), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey('location.id'))
    model = db.Column(db.String(64))
    manufacturer = db.Column(db.String(128))
    purchase_date = db.Column(db.Date)
    install_date = db.Column(db.Date)
    last_inspection_date = db.Column(db.DateTime)
    next_inspection_date = db.Column(db.DateTime)
    inspection_cycle_days = db.Column(db.Integer, default=30)
    status = db.Column(db.String(20), default='normal')
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    inspection_records = db.relationship('InspectionRecord', backref='device', lazy='dynamic')
    hidden_dangers = db.relationship('HiddenDanger', backref='device', lazy='dynamic')
    
    def is_overdue(self):
        if self.next_inspection_date:
            return datetime.utcnow() > self.next_inspection_date
        return False
    
    def __repr__(self):
        return f'<Device {self.name} ({self.code})>'

class InspectionItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    device_type_id = db.Column(db.Integer, db.ForeignKey('device_type.id'), nullable=False)
    check_type = db.Column(db.String(20), default='boolean')
    check_options = db.Column(db.Text)
    required = db.Column(db.Boolean, default=True)
    order = db.Column(db.Integer, default=0)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<InspectionItem {self.name}>'

class InspectionRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey('device.id'), nullable=False)
    inspector_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    inspection_time = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='normal')
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    details = db.relationship('InspectionDetail', backref='record', lazy='dynamic')
    
    def __repr__(self):
        return f'<InspectionRecord {self.id}>'

class InspectionDetail(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    inspection_record_id = db.Column(db.Integer, db.ForeignKey('inspection_record.id'), nullable=False)
    inspection_item_id = db.Column(db.Integer, db.ForeignKey('inspection_item.id'), nullable=False)
    result = db.Column(db.Text, nullable=False)
    is_pass = db.Column(db.Boolean, default=True)
    notes = db.Column(db.Text)
    photo_url = db.Column(db.String(256))
    
    inspection_item = db.relationship('InspectionItem', backref='details')
    
    def __repr__(self):
        return f'<InspectionDetail {self.id}>'

class DangerLevel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    color = db.Column(db.String(20), default='yellow')
    rectification_days = db.Column(db.Integer, default=7)
    description = db.Column(db.Text)
    hidden_dangers = db.relationship('HiddenDanger', backref='danger_level', lazy='dynamic')
    
    @staticmethod
    def init_levels():
        levels = [
            {'name': '一般隐患', 'color': 'yellow', 'rectification_days': 15, 'description': '一般性安全隐患，需要在15天内整改'},
            {'name': '较大隐患', 'color': 'orange', 'rectification_days': 7, 'description': '较大安全隐患，需要在7天内整改'},
            {'name': '重大隐患', 'color': 'red', 'rectification_days': 3, 'description': '重大安全隐患，需要在3天内整改'}
        ]
        for level_data in levels:
            level = DangerLevel.query.filter_by(name=level_data['name']).first()
            if not level:
                level = DangerLevel(**level_data)
                db.session.add(level)
        db.session.commit()
    
    def __repr__(self):
        return f'<DangerLevel {self.name}>'

class HiddenDanger(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey('device.id'), nullable=False)
    reporter_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    danger_level_id = db.Column(db.Integer, db.ForeignKey('danger_level.id'), nullable=False)
    inspection_record_id = db.Column(db.Integer, db.ForeignKey('inspection_record.id'))
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text, nullable=False)
    photo_urls = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    reported_time = db.Column(db.DateTime, default=datetime.utcnow)
    deadline = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    rectifications = db.relationship('Rectification', backref='danger', lazy='dynamic')
    
    def is_overdue(self):
        if self.deadline and self.status != 'closed':
            return datetime.utcnow() > self.deadline
        return False
    
    def __repr__(self):
        return f'<HiddenDanger {self.title}>'

class Rectification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    hidden_danger_id = db.Column(db.Integer, db.ForeignKey('hidden_danger.id'), nullable=False)
    handler_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    action = db.Column(db.String(20), nullable=False)
    description = db.Column(db.Text, nullable=False)
    photo_urls = db.Column(db.Text)
    handled_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Rectification {self.id}>'

class InspectionReport(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(256), nullable=False)
    report_type = db.Column(db.String(20), default='daily')
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    total_devices = db.Column(db.Integer, default=0)
    inspected_devices = db.Column(db.Integer, default=0)
    normal_devices = db.Column(db.Integer, default=0)
    abnormal_devices = db.Column(db.Integer, default=0)
    total_dangers = db.Column(db.Integer, default=0)
    pending_dangers = db.Column(db.Integer, default=0)
    rectifying_dangers = db.Column(db.Integer, default=0)
    closed_dangers = db.Column(db.Integer, default=0)
    overdue_dangers = db.Column(db.Integer, default=0)
    generated_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    pdf_url = db.Column(db.String(256))
    
    def __repr__(self):
        return f'<InspectionReport {self.title}>'
