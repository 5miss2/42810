from datetime import datetime, timedelta, date
from flask import render_template, redirect, url_for, flash, request, current_app, make_response
from flask_login import login_required, current_user
from sqlalchemy import func, and_
from . import reports
from app import db
from app.models import (
    Device, InspectionRecord, HiddenDanger, InspectionReport,
    DeviceType, Location, User, DangerLevel
)
from app.forms import ReportForm

@reports.route('/')
@login_required
def index():
    page = request.args.get('page', 1, type=int)
    per_page = 15
    
    query = InspectionReport.query
    
    report_type = request.args.get('report_type')
    if report_type:
        query = query.filter_by(report_type=report_type)
    
    start_date = request.args.get('start_date')
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(InspectionReport.start_date >= start_dt.date())
        except ValueError:
            pass
    
    end_date = request.args.get('end_date')
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d')
            query = query.filter(InspectionReport.end_date <= end_dt.date())
        except ValueError:
            pass
    
    pagination = query.order_by(InspectionReport.generated_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('reports/index.html',
        pagination=pagination,
        reports=pagination.items,
        current_filters={
            'report_type': report_type,
            'start_date': start_date,
            'end_date': end_date
        }
    )

@reports.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    form = ReportForm()
    
    if form.validate_on_submit():
        report_type = form.report_type.data
        start_date = form.start_date.data
        end_date = form.end_date.data
        
        if report_type == 'daily':
            today = date.today()
            start_date = today
            end_date = today
        elif report_type == 'weekly':
            today = date.today()
            start_date = today - timedelta(days=today.weekday())
            end_date = start_date + timedelta(days=6)
        elif report_type == 'monthly':
            today = date.today()
            start_date = today.replace(day=1)
            if today.month == 12:
                end_date = today.replace(year=today.year + 1, month=1, day=1) - timedelta(days=1)
            else:
                end_date = today.replace(month=today.month + 1, day=1) - timedelta(days=1)
        
        start_dt = datetime.combine(start_date, datetime.min.time())
        end_dt = datetime.combine(end_date, datetime.max.time())
        
        total_devices = Device.query.count()
        
        inspected_devices = db.session.query(
            func.count(func.distinct(InspectionRecord.device_id))
        ).filter(
            InspectionRecord.inspection_time >= start_dt,
            InspectionRecord.inspection_time <= end_dt
        ).scalar() or 0
        
        normal_devices = db.session.query(
            func.count(func.distinct(InspectionRecord.device_id))
        ).filter(
            InspectionRecord.inspection_time >= start_dt,
            InspectionRecord.inspection_time <= end_dt,
            InspectionRecord.status == 'normal'
        ).scalar() or 0
        
        abnormal_devices = db.session.query(
            func.count(func.distinct(InspectionRecord.device_id))
        ).filter(
            InspectionRecord.inspection_time >= start_dt,
            InspectionRecord.inspection_time <= end_dt,
            InspectionRecord.status == 'abnormal'
        ).scalar() or 0
        
        total_dangers = HiddenDanger.query.filter(
            HiddenDanger.reported_time >= start_dt,
            HiddenDanger.reported_time <= end_dt
        ).count()
        
        pending_dangers = HiddenDanger.query.filter(
            HiddenDanger.reported_time >= start_dt,
            HiddenDanger.reported_time <= end_dt,
            HiddenDanger.status == 'pending'
        ).count()
        
        rectifying_dangers = HiddenDanger.query.filter(
            HiddenDanger.reported_time >= start_dt,
            HiddenDanger.reported_time <= end_dt,
            HiddenDanger.status.in_(['rectifying', 'pending_verify'])
        ).count()
        
        closed_dangers = HiddenDanger.query.filter(
            HiddenDanger.reported_time >= start_dt,
            HiddenDanger.reported_time <= end_dt,
            HiddenDanger.status == 'closed'
        ).count()
        
        overdue_dangers = HiddenDanger.query.filter(
            HiddenDanger.reported_time >= start_dt,
            HiddenDanger.reported_time <= end_dt,
            HiddenDanger.status != 'closed',
            HiddenDanger.deadline < datetime.utcnow()
        ).count()
        
        report = InspectionReport(
            title=form.title.data,
            report_type=report_type,
            start_date=start_date,
            end_date=end_date,
            total_devices=total_devices,
            inspected_devices=inspected_devices,
            normal_devices=normal_devices,
            abnormal_devices=abnormal_devices,
            total_dangers=total_dangers,
            pending_dangers=pending_dangers,
            rectifying_dangers=rectifying_dangers,
            closed_dangers=closed_dangers,
            overdue_dangers=overdue_dangers,
            generated_by=current_user.id,
            generated_at=datetime.utcnow()
        )
        
        db.session.add(report)
        db.session.commit()
        
        flash(f'报告 {report.title} 生成成功！', 'success')
        return redirect(url_for('reports.detail', id=report.id))
    
    return render_template('reports/form.html', form=form, title='生成巡查报告')

@reports.route('/<int:id>')
@login_required
def detail(id):
    report = InspectionReport.query.get_or_404(id)
    
    device_type_stats = db.session.query(
        DeviceType.name,
        func.count(Device.id).label('total')
    ).join(Device).group_by(DeviceType.id).all()
    
    danger_level_stats = db.session.query(
        DangerLevel.name,
        func.count(HiddenDanger.id).label('count')
    ).join(HiddenDanger).filter(
        HiddenDanger.reported_time >= datetime.combine(report.start_date, datetime.min.time()) if report.start_date else True,
        HiddenDanger.reported_time <= datetime.combine(report.end_date, datetime.max.time()) if report.end_date else True
    ).group_by(DangerLevel.id).all()
    
    return render_template('reports/detail.html',
        report=report,
        device_type_stats=device_type_stats,
        danger_level_stats=danger_level_stats
    )

@reports.route('/dashboard')
@login_required
def dashboard():
    today = date.today()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    
    total_devices = Device.query.count()
    
    today_inspections = InspectionRecord.query.filter(
        InspectionRecord.inspection_time >= datetime.combine(today, datetime.min.time()),
        InspectionRecord.inspection_time <= datetime.combine(today, datetime.max.time())
    ).count()
    
    week_inspections = InspectionRecord.query.filter(
        InspectionRecord.inspection_time >= datetime.combine(week_ago, datetime.min.time())
    ).count()
    
    overdue_devices = Device.query.filter(
        Device.next_inspection_date < datetime.utcnow()
    ).count()
    
    upcoming_inspections = Device.query.filter(
        Device.next_inspection_date >= datetime.utcnow(),
        Device.next_inspection_date <= datetime.utcnow() + timedelta(days=7)
    ).count()
    
    total_dangers = HiddenDanger.query.count()
    pending_dangers = HiddenDanger.query.filter_by(status='pending').count()
    rectifying_dangers = HiddenDanger.query.filter(
        HiddenDanger.status.in_(['rectifying', 'pending_verify'])
    ).count()
    closed_dangers = HiddenDanger.query.filter_by(status='closed').count()
    overdue_dangers = HiddenDanger.query.filter(
        HiddenDanger.status != 'closed',
        HiddenDanger.deadline < datetime.utcnow()
    ).count()
    
    daily_inspections = db.session.query(
        func.strftime('%Y-%m-%d', InspectionRecord.inspection_time).label('date'),
        func.count(InspectionRecord.id).label('count')
    ).filter(
        InspectionRecord.inspection_time >= datetime.combine(week_ago, datetime.min.time())
    ).group_by('date').order_by('date').all()
    
    daily_dangers = db.session.query(
        func.strftime('%Y-%m-%d', HiddenDanger.reported_time).label('date'),
        func.count(HiddenDanger.id).label('count')
    ).filter(
        HiddenDanger.reported_time >= datetime.combine(week_ago, datetime.min.time())
    ).group_by('date').order_by('date').all()
    
    device_type_stats = db.session.query(
        DeviceType.name,
        func.count(Device.id).label('count')
    ).join(Device).group_by(DeviceType.id).all()
    
    danger_status_stats = db.session.query(
        HiddenDanger.status,
        func.count(HiddenDanger.id).label('count')
    ).group_by(HiddenDanger.status).all()
    
    return render_template('reports/dashboard.html',
        total_devices=total_devices,
        today_inspections=today_inspections,
        week_inspections=week_inspections,
        overdue_devices=overdue_devices,
        upcoming_inspections=upcoming_inspections,
        total_dangers=total_dangers,
        pending_dangers=pending_dangers,
        rectifying_dangers=rectifying_dangers,
        closed_dangers=closed_dangers,
        overdue_dangers=overdue_dangers,
        daily_inspections=daily_inspections,
        daily_dangers=daily_dangers,
        device_type_stats=device_type_stats,
        danger_status_stats=danger_status_stats
    )

@reports.route('/export/<int:id>')
@login_required
def export(id):
    report = InspectionReport.query.get_or_404(id)
    
    csv_content = f"""消防安全巡查报告
========================================

报告标题: {report.title}
报告类型: {report.report_type}
开始日期: {report.start_date}
结束日期: {report.end_date}
生成时间: {report.generated_at}

========================================
一、设备统计
========================================
总设备数: {report.total_devices}
已巡查设备数: {report.inspected_devices}
正常设备数: {report.normal_devices}
异常设备数: {report.abnormal_devices}

========================================
二、隐患统计
========================================
隐患总数: {report.total_dangers}
待处理: {report.pending_dangers}
整改中: {report.rectifying_dangers}
已关闭: {report.closed_dangers}
已逾期: {report.overdue_dangers}

========================================
"""
    
    response = make_response(csv_content)
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    response.headers['Content-Disposition'] = f'attachment; filename=report_{report.id}.csv'
    
    return response
