import os
from datetime import datetime, timedelta
from flask import render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from . import danger
from app import db
from app.models import HiddenDanger, Rectification, Device, DangerLevel, User
from app.forms import HiddenDangerForm, RectificationForm

def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@danger.route('/')
@login_required
def index():
    page = request.args.get('page', 1, type=int)
    per_page = 15
    
    query = HiddenDanger.query
    
    status = request.args.get('status')
    if status:
        query = query.filter_by(status=status)
    
    danger_level_id = request.args.get('danger_level_id', type=int)
    if danger_level_id:
        query = query.filter_by(danger_level_id=danger_level_id)
    
    device_id = request.args.get('device_id', type=int)
    if device_id:
        query = query.filter_by(device_id=device_id)
    
    is_overdue = request.args.get('is_overdue', type=int)
    if is_overdue:
        query = query.filter(
            HiddenDanger.status != 'closed',
            HiddenDanger.deadline < datetime.utcnow()
        )
    
    start_date = request.args.get('start_date')
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(HiddenDanger.reported_time >= start_dt)
        except ValueError:
            pass
    
    end_date = request.args.get('end_date')
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(HiddenDanger.reported_time < end_dt)
        except ValueError:
            pass
    
    pagination = query.order_by(HiddenDanger.reported_time.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    danger_levels = DangerLevel.query.order_by(DangerLevel.id).all()
    devices = Device.query.order_by(Device.name).all()
    
    stats = {
        'total': HiddenDanger.query.count(),
        'pending': HiddenDanger.query.filter_by(status='pending').count(),
        'rectifying': HiddenDanger.query.filter_by(status='rectifying').count(),
        'closed': HiddenDanger.query.filter_by(status='closed').count(),
        'overdue': HiddenDanger.query.filter(
            HiddenDanger.status != 'closed',
            HiddenDanger.deadline < datetime.utcnow()
        ).count()
    }
    
    return render_template('danger/index.html',
        pagination=pagination,
        dangers=pagination.items,
        danger_levels=danger_levels,
        devices=devices,
        stats=stats,
        current_filters={
            'status': status,
            'danger_level_id': danger_level_id,
            'device_id': device_id,
            'is_overdue': is_overdue,
            'start_date': start_date,
            'end_date': end_date
        }
    )

@danger.route('/<int:id>')
@login_required
def detail(id):
    danger_obj = HiddenDanger.query.get_or_404(id)
    rectifications = Rectification.query.filter_by(
        hidden_danger_id=id
    ).order_by(Rectification.handled_at.desc()).all()
    
    form = RectificationForm()
    
    return render_template('danger/detail.html',
        danger=danger_obj,
        rectifications=rectifications,
        form=form
    )

@danger.route('/create/<int:device_id>', methods=['GET', 'POST'])
@login_required
def create(device_id):
    device = Device.query.get_or_404(device_id)
    form = HiddenDangerForm()
    
    if form.validate_on_submit():
        danger_level = DangerLevel.query.get(form.danger_level_id.data)
        
        photo_urls = []
        if 'photos' in request.files:
            files = request.files.getlist('photos')
            for file in files:
                if file.filename and allowed_file(file.filename):
                    filename = secure_filename(
                        f'{datetime.utcnow().strftime("%Y%m%d%H%M%S")}_{file.filename}'
                    )
                    upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'dangers')
                    os.makedirs(upload_path, exist_ok=True)
                    file.save(os.path.join(upload_path, filename))
                    photo_urls.append(f'/uploads/dangers/{filename}')
        
        danger = HiddenDanger(
            device_id=device_id,
            reporter_id=current_user.id,
            danger_level_id=form.danger_level_id.data,
            title=form.title.data,
            description=form.description.data,
            photo_urls=','.join(photo_urls) if photo_urls else None,
            status='pending',
            reported_time=datetime.utcnow()
        )
        
        if danger_level:
            danger.deadline = datetime.utcnow() + timedelta(days=danger_level.rectification_days)
        
        db.session.add(danger)
        db.session.commit()
        
        flash(f'隐患已上报！标题: {danger.title}', 'success')
        return redirect(url_for('danger.index'))
    
    return render_template('danger/form.html', form=form, device=device, title='上报隐患')

@danger.route('/<int:id>/handle', methods=['POST'])
@login_required
def handle(id):
    danger_obj = HiddenDanger.query.get_or_404(id)
    form = RectificationForm()
    
    if form.validate_on_submit():
        action = form.action.data
        description = form.description.data
        
        photo_urls = []
        if 'photos' in request.files:
            files = request.files.getlist('photos')
            for file in files:
                if file.filename and allowed_file(file.filename):
                    filename = secure_filename(
                        f'{datetime.utcnow().strftime("%Y%m%d%H%M%S")}_{file.filename}'
                    )
                    upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'rectifications')
                    os.makedirs(upload_path, exist_ok=True)
                    file.save(os.path.join(upload_path, filename))
                    photo_urls.append(f'/uploads/rectifications/{filename}')
        
        rectification = Rectification(
            hidden_danger_id=id,
            handler_id=current_user.id,
            action=action,
            description=description,
            photo_urls=','.join(photo_urls) if photo_urls else None,
            handled_at=datetime.utcnow()
        )
        db.session.add(rectification)
        
        status_map = {
            'assign': 'rectifying',
            'rectify': 'pending_verify',
            'verify': 'closed',
            'reject': 'rectifying',
            'close': 'closed'
        }
        
        if action in status_map:
            danger_obj.status = status_map[action]
        
        db.session.commit()
        
        action_descriptions = {
            'assign': '已指派整改',
            'rectify': '已完成整改，待审核',
            'verify': '审核通过，隐患已关闭',
            'reject': '整改不合格，已驳回',
            'close': '隐患已关闭'
        }
        
        flash(action_descriptions.get(action, '操作成功'), 'success')
        return redirect(url_for('danger.detail', id=id))
    
    return redirect(url_for('danger.detail', id=id))

@danger.route('/overdue')
@login_required
def overdue():
    page = request.args.get('page', 1, type=int)
    per_page = 15
    
    query = HiddenDanger.query.filter(
        HiddenDanger.status != 'closed',
        HiddenDanger.deadline < datetime.utcnow()
    )
    
    pagination = query.order_by(HiddenDanger.deadline.asc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('danger/overdue.html',
        pagination=pagination,
        dangers=pagination.items
    )

@danger.route('/levels')
@login_required
def level_list():
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('danger.index'))
    
    levels = DangerLevel.query.order_by(DangerLevel.id).all()
    return render_template('danger/level_list.html', levels=levels)
