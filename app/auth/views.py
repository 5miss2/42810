from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.urls import url_parse
from . import auth
from app import db
from app.models import User, Role
from app.forms import LoginForm, RegistrationForm, UserEditForm

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.verify_password(form.password.data):
            flash('用户名或密码错误', 'danger')
            return redirect(url_for('auth.login'))
        
        if not user.is_active:
            flash('用户已被禁用，请联系管理员', 'warning')
            return redirect(url_for('auth.login'))
        
        login_user(user, remember=form.remember_me.data)
        next_page = request.args.get('next')
        if not next_page or url_parse(next_page).netloc != '':
            next_page = url_for('main.index')
        
        flash(f'欢迎回来，{user.name}！', 'success')
        return redirect(next_page)
    
    return render_template('auth/login.html', form=form)

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('您已成功退出登录', 'info')
    return redirect(url_for('auth.login'))

@auth.route('/register', methods=['GET', 'POST'])
@login_required
def register():
    if not current_user.has_role('administrator'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('main.index'))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            name=form.name.data,
            phone=form.phone.data,
            role_id=form.role_id.data,
            is_active=True
        )
        user.password = form.password.data
        db.session.add(user)
        db.session.commit()
        flash(f'用户 {user.username} 创建成功！', 'success')
        return redirect(url_for('auth.user_list'))
    
    return render_template('auth/register.html', form=form)

@auth.route('/users')
@login_required
def user_list():
    if not current_user.has_role('administrator'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('main.index'))
    
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('auth/user_list.html', users=users)

@auth.route('/users/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def user_edit(id):
    if not current_user.has_role('administrator') and current_user.id != id:
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('main.index'))
    
    user = User.query.get_or_404(id)
    form = UserEditForm(obj=user)
    
    if form.validate_on_submit():
        user.username = form.username.data
        user.email = form.email.data
        user.name = form.name.data
        user.phone = form.phone.data
        
        if current_user.has_role('administrator'):
            user.role_id = form.role_id.data
            user.is_active = form.is_active.data
        
        db.session.commit()
        flash('用户信息已更新', 'success')
        return redirect(url_for('auth.user_list') if current_user.has_role('administrator') else url_for('main.index'))
    
    return render_template('auth/user_edit.html', form=form, user=user)

@auth.route('/users/<int:id>/delete', methods=['POST'])
@login_required
def user_delete(id):
    if not current_user.has_role('administrator'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('main.index'))
    
    if current_user.id == id:
        flash('不能删除自己的账户', 'warning')
        return redirect(url_for('auth.user_list'))
    
    user = User.query.get_or_404(id)
    db.session.delete(user)
    db.session.commit()
    flash(f'用户 {user.username} 已删除', 'success')
    return redirect(url_for('auth.user_list'))
