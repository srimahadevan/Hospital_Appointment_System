"""
Run this ONCE to create an admin account.
Usage: python create_admin.py
"""
from app import app, db
from models import User

with app.app_context():
    admin = User(name='Admin', email='admin@hospital.com',
                 age=30, gender='Other', phone='0000000000', is_admin=True)
    admin.set_password('admin123')
    db.session.add(admin)
    db.session.commit()
    print("Admin created: admin@hospital.com / admin123")
