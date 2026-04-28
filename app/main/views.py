from datetime import datetime, timedelta
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from sqlalchemy import func
from . import main
from app import db
from app.models import Device, InspectionRecord, HiddenDanger, DeviceType, Location, User

@main.route('/')
@login_required
def index():
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    
    total_devices = Device.query.count()
    
    today_inspections = InspectionRecord.query.filter(
        InspectionRecord.inspection_time >= today_start,
        InspectionRecord.inspection_time <= today_end
    ).count()
    
    pending_dangers = HiddenDanger.query.filter(
        HiddenDanger.status.in_(['pending', 'rectifying'])
    ).count()
    
    overdue_dangers = HiddenDanger.query.filter(
        HiddenDanger.status != 'closed',
        HiddenDanger.deadline < datetime.utcnow()
    ).count()
    
    recent_inspections = InspectionRecord.query.order_by(
        InspectionRecord.inspection_time.desc()
    ).limit(10).all()
    
    recent_dangers = HiddenDanger.query.order_by(
        HiddenDanger.reported_time.desc()
    ).limit(10).all()
    
    overdue_devices = Device.query.filter(
        Device.next_inspection_date < datetime.utcnow()
    ).count()
    
    upcoming_inspections = Device.query.filter(
        Device.next_inspection_date >= datetime.utcnow(),
        Device.next_inspection_date <= datetime.utcnow() + timedelta(days=7)
    ).count()
    
    device_stats = db.session.query(
        DeviceType.name,
        func.count(Device.id).label('count')
    ).join(Device).group_by(DeviceType.id).all()
    
    danger_status_stats = db.session.query(
        HiddenDanger.status,
        func.count(HiddenDanger.id).label('count')
    ).group_by(HiddenDanger.status).all()
    
    return render_template('index.html',
        total_devices=total_devices,
        today_inspections=today_inspections,
        pending_dangers=pending_dangers,
        overdue_dangers=overdue_dangers,
        recent_inspections=recent_inspections,
        recent_dangers=recent_dangers,
        overdue_devices=overdue_devices,
        upcoming_inspections=upcoming_inspections,
        device_stats=device_stats,
        danger_status_stats=danger_status_stats
    )

@main.route('/dashboard')
@login_required
def dashboard():
    return redirect(url_for('main.index'))
