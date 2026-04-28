import os
import qrcode
from io import BytesIO
from datetime import datetime, timedelta
from flask import render_template, redirect, url_for, flash, request, current_app, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from . import devices
from app import db
from app.models import Device, DeviceType, Location, InspectionRecord, InspectionItem
from app.forms import DeviceForm, DeviceTypeForm, LocationForm

def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@devices.route('/')
@login_required
def index():
    page = request.args.get('page', 1, type=int)
    per_page = 15
    
    query = Device.query
    
    device_type_id = request.args.get('device_type_id', type=int)
    if device_type_id:
        query = query.filter_by(device_type_id=device_type_id)
    
    location_id = request.args.get('location_id', type=int)
    if location_id:
        query = query.filter_by(location_id=location_id)
    
    status = request.args.get('status')
    if status:
        query = query.filter_by(status=status)
    
    search = request.args.get('search', '').strip()
    if search:
        query = query.filter(
            db.or_(
                Device.name.contains(search),
                Device.code.contains(search),
                Device.model.contains(search)
            )
        )
    
    pagination = query.order_by(Device.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    device_types = DeviceType.query.order_by(DeviceType.name).all()
    locations = Location.query.order_by(Location.name).all()
    
    return render_template('devices/index.html',
        pagination=pagination,
        devices=pagination.items,
        device_types=device_types,
        locations=locations,
        current_filters={
            'device_type_id': device_type_id,
            'location_id': location_id,
            'status': status,
            'search': search
        }
    )

@devices.route('/<int:id>')
@login_required
def detail(id):
    device = Device.query.get_or_404(id)
    
    recent_inspections = InspectionRecord.query.filter_by(device_id=id).order_by(
        InspectionRecord.inspection_time.desc()
    ).limit(10).all()
    
    return render_template('devices/detail.html', device=device, recent_inspections=recent_inspections)

@devices.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    form = DeviceForm()
    if form.validate_on_submit():
        existing = Device.query.filter_by(code=form.code.data).first()
        if existing:
            flash('设备编号已存在', 'danger')
            return render_template('devices/form.html', form=form, title='添加设备')
        
        device = Device(
            name=form.name.data,
            code=form.code.data,
            device_type_id=form.device_type_id.data,
            location_id=form.location_id.data if form.location_id.data else None,
            model=form.model.data,
            manufacturer=form.manufacturer.data,
            purchase_date=form.purchase_date.data,
            install_date=form.install_date.data,
            inspection_cycle_days=form.inspection_cycle_days.data,
            status=form.status.data,
            description=form.description.data
        )
        
        if device.install_date:
            device.next_inspection_date = device.install_date + timedelta(days=device.inspection_cycle_days)
        
        db.session.add(device)
        db.session.commit()
        
        flash(f'设备 {device.name} 添加成功！', 'success')
        return redirect(url_for('devices.detail', id=device.id))
    
    return render_template('devices/form.html', form=form, title='添加设备')

@devices.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    device = Device.query.get_or_404(id)
    form = DeviceForm(obj=device)
    
    if form.validate_on_submit():
        if form.code.data != device.code:
            existing = Device.query.filter_by(code=form.code.data).first()
            if existing:
                flash('设备编号已存在', 'danger')
                return render_template('devices/form.html', form=form, title='编辑设备', device=device)
        
        device.name = form.name.data
        device.code = form.code.data
        device.device_type_id = form.device_type_id.data
        device.location_id = form.location_id.data if form.location_id.data else None
        device.model = form.model.data
        device.manufacturer = form.manufacturer.data
        device.purchase_date = form.purchase_date.data
        device.install_date = form.install_date.data
        device.inspection_cycle_days = form.inspection_cycle_days.data
        device.status = form.status.data
        device.description = form.description.data
        
        db.session.commit()
        flash('设备信息已更新', 'success')
        return redirect(url_for('devices.detail', id=device.id))
    
    return render_template('devices/form.html', form=form, title='编辑设备', device=device)

@devices.route('/<int:id>/delete', methods=['POST'])
@login_required
def delete(id):
    if not current_user.has_role('administrator'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    device = Device.query.get_or_404(id)
    device_name = device.name
    
    db.session.delete(device)
    db.session.commit()
    
    flash(f'设备 {device_name} 已删除', 'success')
    return redirect(url_for('devices.index'))

@devices.route('/<int:id>/qrcode')
@login_required
def qrcode_view(id):
    device = Device.query.get_or_404(id)
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    
    qr_data = f'device:{device.id}:{device.code}'
    qr.add_data(qr_data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color='black', back_color='white')
    
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    
    return send_file(buffer, mimetype='image/png')

@devices.route('/types')
@login_required
def type_list():
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    device_types = DeviceType.query.order_by(DeviceType.name).all()
    return render_template('devices/type_list.html', device_types=device_types)

@devices.route('/types/create', methods=['GET', 'POST'])
@login_required
def type_create():
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    form = DeviceTypeForm()
    if form.validate_on_submit():
        existing = DeviceType.query.filter_by(name=form.name.data).first()
        if existing:
            flash('设备类型已存在', 'danger')
            return render_template('devices/type_form.html', form=form, title='添加设备类型')
        
        device_type = DeviceType(
            name=form.name.data,
            description=form.description.data
        )
        db.session.add(device_type)
        db.session.commit()
        
        flash(f'设备类型 {device_type.name} 添加成功！', 'success')
        return redirect(url_for('devices.type_list'))
    
    return render_template('devices/type_form.html', form=form, title='添加设备类型')

@devices.route('/types/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def type_edit(id):
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    device_type = DeviceType.query.get_or_404(id)
    form = DeviceTypeForm(obj=device_type)
    
    if form.validate_on_submit():
        if form.name.data != device_type.name:
            existing = DeviceType.query.filter_by(name=form.name.data).first()
            if existing:
                flash('设备类型已存在', 'danger')
                return render_template('devices/type_form.html', form=form, title='编辑设备类型')
        
        device_type.name = form.name.data
        device_type.description = form.description.data
        db.session.commit()
        
        flash('设备类型已更新', 'success')
        return redirect(url_for('devices.type_list'))
    
    return render_template('devices/type_form.html', form=form, title='编辑设备类型')

@devices.route('/types/<int:id>/delete', methods=['POST'])
@login_required
def type_delete(id):
    if not current_user.has_role('administrator'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    device_type = DeviceType.query.get_or_404(id)
    
    if device_type.devices.count() > 0:
        flash('该设备类型下还有设备，无法删除', 'danger')
        return redirect(url_for('devices.type_list'))
    
    type_name = device_type.name
    db.session.delete(device_type)
    db.session.commit()
    
    flash(f'设备类型 {type_name} 已删除', 'success')
    return redirect(url_for('devices.type_list'))

@devices.route('/locations')
@login_required
def location_list():
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    locations = Location.query.order_by(Location.name).all()
    return render_template('devices/location_list.html', locations=locations)

@devices.route('/locations/create', methods=['GET', 'POST'])
@login_required
def location_create():
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    form = LocationForm()
    if form.validate_on_submit():
        location = Location(
            name=form.name.data,
            parent_id=form.parent_id.data if form.parent_id.data else None,
            description=form.description.data
        )
        db.session.add(location)
        db.session.commit()
        
        flash(f'位置 {location.name} 添加成功！', 'success')
        return redirect(url_for('devices.location_list'))
    
    return render_template('devices/location_form.html', form=form, title='添加位置')

@devices.route('/locations/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def location_edit(id):
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    location = Location.query.get_or_404(id)
    form = LocationForm(obj=location)
    
    if form.validate_on_submit():
        if form.parent_id.data == id:
            flash('不能将自己设为上级位置', 'danger')
            return render_template('devices/location_form.html', form=form, title='编辑位置')
        
        location.name = form.name.data
        location.parent_id = form.parent_id.data if form.parent_id.data else None
        location.description = form.description.data
        db.session.commit()
        
        flash('位置已更新', 'success')
        return redirect(url_for('devices.location_list'))
    
    return render_template('devices/location_form.html', form=form, title='编辑位置')

@devices.route('/locations/<int:id>/delete', methods=['POST'])
@login_required
def location_delete(id):
    if not current_user.has_role('administrator'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('devices.index'))
    
    location = Location.query.get_or_404(id)
    
    if location.children.count() > 0:
        flash('该位置下还有子位置，无法删除', 'danger')
        return redirect(url_for('devices.location_list'))
    
    if location.devices.count() > 0:
        flash('该位置下还有设备，无法删除', 'danger')
        return redirect(url_for('devices.location_list'))
    
    loc_name = location.name
    db.session.delete(location)
    db.session.commit()
    
    flash(f'位置 {loc_name} 已删除', 'success')
    return redirect(url_for('devices.location_list'))
