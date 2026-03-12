from models import db, User
from datetime import datetime, timedelta
import secrets

def init_db(app):
    with app.app_context():
        db.create_all()
        
        # Create owner if not exists
        owner = User.query.filter_by(email='cozyleon00b@gmail.com').first()
        if not owner:
            owner = User(
                email='cozyleon00b@gmail.com',
                username='cozyleon',
                role='owner',
                api_key='281235',
                expired_at=datetime(2099, 12, 31),
                duration_type='permanent'
            )
            owner.set_password('Cozyleonoob')
            db.session.add(owner)
            db.session.commit()
            print('✅ Owner created')
        
        # Create sample PT user (dibuat oleh owner)
        pt = User.query.filter_by(email='pt@leox.com').first()
        if not pt:
            pt = User(
                email='pt@leox.com',
                username='partnership',
                role='PT',
                api_key=secrets.token_hex(16),
                expired_at=datetime.utcnow() + timedelta(days=3650),
                duration_type='permanent',
                created_by=owner.id
            )
            pt.set_password('pt123456')
            db.session.add(pt)
            db.session.commit()
            print('✅ PT user created')
        
        # Create sample RS user (dibuat oleh owner)
        rs = User.query.filter_by(email='rs@leox.com').first()
        if not rs:
            rs = User(
                email='rs@leox.com',
                username='reseller',
                role='RS',
                api_key=secrets.token_hex(16),
                expired_at=datetime.utcnow() + timedelta(days=30),
                duration_type='month1',
                created_by=owner.id
            )
            rs.set_password('rs123456')
            db.session.add(rs)
            db.session.commit()
            print('✅ RS user created')
        
        # Create sample B user (dibuat oleh owner)
        buyer = User.query.filter_by(email='buyer@leox.com').first()
        if not buyer:
            buyer = User(
                email='buyer@leox.com',
                username='buyer',
                role='B',
                api_key=secrets.token_hex(16),
                expired_at=datetime.utcnow() + timedelta(days=30),
                duration_type='month1',
                created_by=owner.id
            )
            buyer.set_password('buyer123')
            db.session.add(buyer)
            db.session.commit()
            print('✅ Buyer user created')