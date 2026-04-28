import os
from datetime import datetime, timedelta
from flask import render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from . import inspection
from app import db
from app.models import (
    Device, DeviceType, InspectionItem, InspectionRecord, InspectionDetail,
    HiddenDanger, DangerLevel
)
from app.forms import InspectionItemForm, HiddenDangerForm

def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@inspection.route('/items')
@login_required
def item_list():
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('main.index'))
    
    device_type_id = request.args.get('device_type_id', type=int)
    
    query = InspectionItem.query
    if device_type_id:
        query = query.filter_by(device_type_id=device_type_id)
    
    items = query.order_by(InspectionItem.order, InspectionItem.name).all()
    device_types = DeviceType.query.order_by(DeviceType.name).all()
    
    return render_template('inspection/item_list.html', 
        items=items, 
        device_types=device_types,
        current_device_type_id=device_type_id
    )

@inspection.route('/items/create', methods=['GET', 'POST'])
@login_required
def item_create():
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('main.index'))
    
    form = InspectionItemForm()
    if form.validate_on_submit():
        item = InspectionItem(
            name=form.name.data,
            device_type_id=form.device_type_id.data,
            check_type=form.check_type.data,
            check_options=form.check_options.data,
            required=form.required.data,
            order=form.order.data,
            description=form.description.data,
            is_active=form.is_active.data
        )
        db.session.add(item)
        db.session.commit()
        
        flash(f'检查项 {item.name} 添加成功！', 'success')
        return redirect(url_for('inspection.item_list'))
    
    return render_template('inspection/item_form.html', form=form, title='添加检查项')

@inspection.route('/items/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def item_edit(id):
    if not (current_user.has_role('administrator') or current_user.has_role('manager')):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('main.index'))
    
    item = InspectionItem.query.get_or_404(id)
    form = InspectionItemForm(obj=item)
    
    if form.validate_on_submit():
        item.name = form.name.data
        item.device_type_id = form.device_type_id.data
        item.check_type = form.check_type.data
        item.check_options = form.check_options.data
        item.required = form.required.data
        item.order = form.order.data
        item.description = form.description.data
        item.is_active = form.is_active.data
        
        db.session.commit()
        flash('检查项已更新', 'success')
        return redirect(url_for('inspection.item_list'))
    
    return render_template('inspection/item_form.html', form=form, title='编辑检查项')

@inspection.route('/items/<int:id>/delete', methods=['POST'])
@login_required
def item_delete(id):
    if not current_user.has_role('administrator'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('main.index'))
    
    item = InspectionItem.query.get_or_404(id)
    item_name = item.name
    
    if item.details.count() > 0:
        flash('该检查项已有巡查记录，无法删除', 'danger')
        return redirect(url_for('inspection.item_list'))
    
    db.session.delete(item)
    db.session.commit()
    
    flash(f'检查项 {item_name} 已删除', 'success')
    return redirect(url_for('inspection.item_list'))

@inspection.route('/scan')
@login_required
def scan():
    return render_template('inspection/scan.html')

@inspection.route('/scan/process', methods=['POST'])
@login_required
def scan_process():
    qr_data = request.form.get('qr_data', '')
    device_id = request.form.get('device_id', type=int)
    
    device = None
    
    if qr_data:
        if qr_data.startswith('device:'):
            parts = qr_data.split(':')
            if len(parts) >= 2:
                try:
                    device_id = int(parts[1])
                except ValueError:
                    device_code = parts[1] if len(parts) >= 2 else None
                    if device_code:
                        device = Device.query.filter_by(code=device_code).first()
    
    if not device and device_id:
        device = Device.query.get(device_id)
    
    if not device:
        flash('未找到设备，请检查二维码', 'danger')
        return redirect(url_for('inspection.scan'))
    
    return redirect(url_for('inspection.start', device_id=device.id))

@inspection.route('/start/<int:device_id>')
@login_required
def start(device_id):
    device = Device.query.get_or_404(device_id)
    
    items = InspectionItem.query.filter_by(
        device_type_id=device.device_type_id,
        is_active=True
    ).order_by(InspectionItem.order, InspectionItem.name).all()
    
    return render_template('inspection/start.html', device=device, items=items)

@inspection.route('/submit/<int:device_id>', methods=['POST'])
@login_required
def submit(device_id):
    device = Device.query.get_or_404(device_id)
    
    items = InspectionItem.query.filter_by(
        device_type_id=device.device_type_id,
        is_active=True
    ).order_by(InspectionItem.order, InspectionItem.name).all()
    
    record = InspectionRecord(
        device_id=device_id,
        inspector_id=current_user.id,
        inspection_time=datetime.utcnow(),
        status='normal',
        notes=request.form.get('notes', '')
    )
    db.session.add(record)
    
    has_abnormal = False
    
    for item in items:
        result = request.form.get(f'item_{item.id}', '')
        is_pass = request.form.get(f'pass_{item.id}', '1') == '1'
        notes = request.form.get(f'notes_{item.id}', '')
        
        photo_url = None
        photo_file = request.files.get(f'photo_{item.id}')
        if photo_file and photo_file.filename and allowed_file(photo_file.filename):
            filename = secure_filename(
                f'{datetime.utcnow().strftime("%Y%m%d%H%M%S")}_{photo_file.filename}'
            )
            upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'inspection')
            os.makedirs(upload_path, exist_ok=True)
            photo_file.save(os.path.join(upload_path, filename))
            photo_url = f'/uploads/inspection/{filename}'
        
        detail = InspectionDetail(
            inspection_record_id=record.id,
            inspection_item_id=item.id,
            result=result,
            is_pass=is_pass,
            notes=notes,
            photo_url=photo_url
        )
        db.session.add(detail)
        
        if not is_pass:
            has_abnormal = True
    
    if has_abnormal:
        record.status = 'abnormal'
    
    device.last_inspection_date = datetime.utcnow()
    device.next_inspection_date = datetime.utcnow() + timedelta(days=device.inspection_cycle_days)
    
    db.session.commit()
    
    if has_abnormal:
        flash(f'巡查完成，发现异常！设备: {device.name}', 'warning')
        return redirect(url_for('inspection.report_danger', record_id=record.id))
    else:
        flash(f'巡查完成，设备: {device.name}', 'success')
        return redirect(url_for('inspection.history'))

@inspection.route('/report-danger/<int:record_id>', methods=['GET', 'POST'])
@login_required
def report_danger(record_id):
    record = InspectionRecord.query.get_or_404(record_id)
    device = record.device
    
    abnormal_details = InspectionDetail.query.filter_by(
        inspection_record_id=record_id,
        is_pass=False
    ).all()
    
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
            device_id=device.id,
            reporter_id=current_user.id,
            danger_level_id=form.danger_level_id.data,
            inspection_record_id=record_id,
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
    
    return render_template('inspection/report_danger.html',
        form=form,
        record=record,
        device=device,
        abnormal_details=abnormal_details
    )

@inspection.route('/history')
@login_required
def history():
    page = request.args.get('page', 1, type=int)
    per_page = 15
    
    query = InspectionRecord.query
    
    device_id = request.args.get('device_id', type=int)
    if device_id:
        query = query.filter_by(device_id=device_id)
    
    inspector_id = request.args.get('inspector_id', type=int)
    if inspector_id:
        query = query.filter_by(inspector_id=inspector_id)
    
    status = request.args.get('status')
    if status:
        query = query.filter_by(status=status)
    
    start_date = request.args.get('start_date')
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(InspectionRecord.inspection_time >= start_dt)
        except ValueError:
            pass
    
    end_date = request.args.get('end_date')
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(InspectionRecord.inspection_time < end_dt)
        except ValueError:
            pass
    
    pagination = query.order_by(InspectionRecord.inspection_time.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    devices = Device.query.order_by(Device.name).all()
    
    return render_template('inspection/history.html',
        pagination=pagination,
        records=pagination.items,
        devices=devices,
        current_filters={
            'device_id': device_id,
            'inspector_id': inspector_id,
            'status': status,
            'start_date': start_date,
            'end_date': end_date
        }
    )

@inspection.route('/history/<int:id>')
@login_required
def history_detail(id):
    record = InspectionRecord.query.get_or_404(id)
    details = InspectionDetail.query.filter_by(inspection_record_id=id).all()
    
    return render_template('inspection/history_detail.html', record=record, details=details)

@inspection.route('/api/devices/search')
@login_required
def api_search_devices():
    query = request.args.get('q', '').strip()
    limit = request.args.get('limit', 10, type=int)
    
    if not query or len(query) < 1:
        return jsonify({
            'success': True,
            'devices': []
        })
    
    devices = Device.query.filter(
        db.or_(
            Device.name.contains(query),
            Device.code.contains(query),
            Device.model.contains(query)
        )
    ).order_by(Device.name).limit(limit).all()
    
    result = []
    for device in devices:
        result.append({
            'id': device.id,
            'name': device.name,
            'code': device.code,
            'type': device.device_type.name if device.device_type else '',
            'location': device.location.name if device.location else '',
            'status': device.status,
            'next_inspection_date': device.next_inspection_date.strftime('%Y-%m-%d') if device.next_inspection_date else None,
            'is_overdue': device.is_overdue()
        })
    
    return jsonify({
        'success': True,
        'devices': result
    })

@inspection.route('/api/devices/<int:device_id>/info')
@login_required
def api_device_info(device_id):
    device = Device.query.get_or_404(device_id)
    
    items = InspectionItem.query.filter_by(
        device_type_id=device.device_type_id,
        is_active=True
    ).order_by(InspectionItem.order, InspectionItem.name).all()
    
    recent_inspections = InspectionRecord.query.filter_by(
        device_id=device_id
    ).order_by(InspectionRecord.inspection_time.desc()).limit(3).all()
    
    items_data = []
    for item in items:
        options = []
        if item.check_options:
            options = [opt.strip() for opt in item.check_options.strip().split('\n') if opt.strip()]
        
        items_data.append({
            'id': item.id,
            'name': item.name,
            'check_type': item.check_type,
            'options': options,
            'required': item.required,
            'order': item.order,
            'description': item.description
        })
    
    recent_data = []
    for rec in recent_inspections:
        recent_data.append({
            'id': rec.id,
            'time': rec.inspection_time.strftime('%Y-%m-%d %H:%M'),
            'status': rec.status,
            'inspector': rec.inspector.name
        })
    
    return jsonify({
        'success': True,
        'device': {
            'id': device.id,
            'name': device.name,
            'code': device.code,
            'type': device.device_type.name if device.device_type else '',
            'location': device.location.name if device.location else '',
            'model': device.model,
            'status': device.status,
            'last_inspection_date': device.last_inspection_date.strftime('%Y-%m-%d %H:%M') if device.last_inspection_date else None,
            'next_inspection_date': device.next_inspection_date.strftime('%Y-%m-%d') if device.next_inspection_date else None,
            'is_overdue': device.is_overdue()
        },
        'items': items_data,
        'recent_inspections': recent_data
    })

@inspection.route('/api/validate', methods=['POST'])
@login_required
def api_validate_inspection():
    data = request.get_json()
    device_id = data.get('device_id')
    item_values = data.get('items', {})
    
    device = Device.query.get_or_404(device_id)
    
    items = InspectionItem.query.filter_by(
        device_type_id=device.device_type_id,
        is_active=True
    ).all()
    
    errors = []
    missing_required = []
    
    for item in items:
        if item.required:
            if item.check_type == 'boolean':
                pass_value = item_values.get(f'pass_{item.id}')
                if pass_value is None:
                    missing_required.append(item.name)
            elif item.check_type == 'select':
                    select_value = item_values.get(f'item_{item.id}')
                    if not select_value:
                        missing_required.append(item.name)
            elif item.check_type == 'text':
                    text_value = item_values.get(f'item_{item.id}')
                    if not text_value:
                        missing_required.append(item.name)
    
    has_abnormal = False
    abnormal_items = []
    for item in items:
        if item.check_type == 'boolean':
            pass_value = item_values.get(f'pass_{item.id}', '1')
            if pass_value == '0':
                has_abnormal = True
                abnormal_items.append({
                    'id': item.id,
                    'name': item.name
                })
    
    if missing_required:
        return jsonify({
            'success': False,
            'error_type': 'missing_required',
            'message': f'以下必填项未完成：{", ".join(missing_required)}',
            'missing_items': missing_required
        })
    
    return jsonify({
        'success': True,
        'has_abnormal': has_abnormal,
        'abnormal_items': abnormal_items,
        'message': '验证通过'
    })

@inspection.route('/api/quick-submit/<int:device_id>', methods=['POST'])
@login_required
def api_quick_submit(device_id):
    device = Device.query.get_or_404(device_id)
    
    items = InspectionItem.query.filter_by(
        device_type_id=device.device_type_id,
        is_active=True
    ).order_by(InspectionItem.order, InspectionItem.name).all()
    
    try:
        record = InspectionRecord(
            device_id=device_id,
            inspector_id=current_user.id,
            inspection_time=datetime.utcnow(),
            status='normal',
            notes=request.form.get('notes', '')
        )
        db.session.add(record)
        
        has_abnormal = False
        
        for item in items:
            result = request.form.get(f'item_{item.id}', '')
            is_pass = request.form.get(f'pass_{item.id}', '1') == '1'
            notes = request.form.get(f'notes_{item.id}', '')
            
            photo_url = None
            photo_file = request.files.get(f'photo_{item.id}')
            if photo_file and photo_file.filename and allowed_file(photo_file.filename):
                filename = secure_filename(
                    f'{datetime.utcnow().strftime("%Y%m%d%H%M%S")}_{photo_file.filename}'
                )
                upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'inspection')
                os.makedirs(upload_path, exist_ok=True)
                photo_file.save(os.path.join(upload_path, filename))
                photo_url = f'/uploads/inspection/{filename}'
            
            detail = InspectionDetail(
                inspection_record_id=record.id,
                inspection_item_id=item.id,
                result=result,
                is_pass=is_pass,
                notes=notes,
                photo_url=photo_url
            )
            db.session.add(detail)
            
            if not is_pass:
                has_abnormal = True
        
        if has_abnormal:
            record.status = 'abnormal'
        
        device.last_inspection_date = datetime.utcnow()
        device.next_inspection_date = datetime.utcnow() + timedelta(days=device.inspection_cycle_days)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'record_id': record.id,
            'has_abnormal': has_abnormal,
            'message': '巡查提交成功'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'提交失败：{str(e)}'
        }), 500

@inspection.route('/api/recent-scans')
@login_required
def api_recent_scans():
    recent_records = InspectionRecord.query.filter_by(
        inspector_id=current_user.id
    ).order_by(InspectionRecord.inspection_time.desc()).limit(10).all()
    
    device_ids = set()
    for rec in recent_records:
        device_ids.add(rec.device_id)
    
    devices = Device.query.filter(Device.id.in_(device_ids)).all()
    device_map = {d.id: d for d in devices}
    
    result = []
    seen_devices = set()
    
    for rec in recent_records:
        if rec.device_id not in seen_devices:
            device = device_map.get(rec.device_id)
            if device:
                result.append({
                    'device_id': device.id,
                    'name': device.name,
                    'code': device.code,
                    'last_scan_time': rec.inspection_time.strftime('%Y-%m-%d %H:%M'),
                    'status': rec.status
                })
                seen_devices.add(rec.device_id)
            
            if len(result) >= 5:
                break
    
    return jsonify({
        'success': True,
        'recent_devices': result
    })
