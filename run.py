from app import create_app, db
from app.models import User, Role, Device, InspectionItem, InspectionRecord, HiddenDanger, Rectification, InspectionReport
from flask_migrate import Migrate

app = create_app('development')
migrate = Migrate(app, db)

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Role': Role,
        'Device': Device,
        'InspectionItem': InspectionItem,
        'InspectionRecord': InspectionRecord,
        'HiddenDanger': HiddenDanger,
        'Rectification': Rectification,
        'InspectionReport': InspectionReport
    }

@app.cli.command()
def initdb():
    db.create_all()
    Role.init_roles()
    print('Database initialized!')

@app.cli.command()
def create_admin():
    from werkzeug.security import generate_password_hash
    admin_role = Role.query.filter_by(name='administrator').first()
    if not admin_role:
        Role.init_roles()
        admin_role = Role.query.filter_by(name='administrator').first()
    
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email='admin@example.com',
            password_hash=generate_password_hash('admin123'),
            name='系统管理员',
            phone='13800138000',
            role_id=admin_role.id,
            is_active=True
        )
        db.session.add(admin)
        db.session.commit()
        print('Admin user created! Username: admin, Password: admin123')
    else:
        print('Admin user already exists!')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
