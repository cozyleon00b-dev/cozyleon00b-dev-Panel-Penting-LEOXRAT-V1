from flask import render_template, request, redirect, url_for, session, jsonify
from models import db, User, Device
from auth import login_required, owner_required
from utils import generate_api_key, format_datetime
from datetime import datetime

def register_routes(app):
    
    @app.route('/', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            email = request.form.get('email')
            password = request.form.get('password')
            
            user = User.query.filter_by(email=email).first()
            if user and user.check_password(password):
                if user.expired_at and user.expired_at < datetime.utcnow():
                    return render_template('login.html', error='Akun expired')
                
                session['user_id'] = user.id
                session['email'] = user.email
                session['role'] = user.role
                return redirect(url_for('dashboard'))
            else:
                return render_template('login.html', error='Email/password salah')
        
        return render_template('login.html')
    
    @app.route('/dashboard')
    @login_required
    def dashboard():
        user = User.query.get(session['user_id'])
        
        if user.is_owner():
            users = User.query.all()
            devices = Device.query.all()
        else:
            users = []
            devices = Device.query.filter_by(user_id=user.id).all()
        
        return render_template('dashboard.html', 
                             user=user, 
                             users=users, 
                             devices=devices,
                             format_datetime=format_datetime)
    
    @app.route('/device/<int:device_id>')
    @login_required
    def device_control(device_id):
        user = User.query.get(session['user_id'])
        device = Device.query.get_or_404(device_id)
        
        if not user.is_owner() and device.user_id != user.id:
            return redirect(url_for('dashboard'))
        
        return render_template('device.html', device=device)
    
    @app.route('/api/device/<int:device_id>/<action>', methods=['POST'])
    @login_required
    def device_action(device_id, action):
        user = User.query.get(session['user_id'])
        device = Device.query.get_or_404(device_id)
        
        if not user.is_owner() and device.user_id != user.id:
            return jsonify({'status': 'error', 'message': 'Access denied'})
        
        device.last_online = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'status': 'success', 'action': action})
    
    @app.route('/api/device/<int:device_id>/data/<data_type>')
    @login_required
    def device_data(device_id, data_type):
        user = User.query.get(session['user_id'])
        device = Device.query.get_or_404(device_id)
        
        if not user.is_owner() and device.user_id != user.id:
            return jsonify({'status': 'error', 'message': 'Access denied'})
        
        dummy = {
            'sms': [{'from':'0812xxx','text':'Halo','time':'10:00'}],
            'contacts': [{'name':'Budi','phone':'081234'}],
            'location': {'lat':-6.2,'lng':106.8,'address':'Jakarta'}
        }
        
        return jsonify({'status':'success','data':dummy.get(data_type,[])})
    
    @app.route('/admin/user/add', methods=['POST'])
    @owner_required
    def add_user():
        email = request.form.get('email')
        password = request.form.get('password')
        expired = request.form.get('expired')
        
        user = User(
            email=email,
            role='user',
            api_key=generate_api_key(),
            expired_at=datetime.strptime(expired, '%Y-%m-%d')
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return redirect(url_for('dashboard'))
    
    @app.route('/admin/user/delete/<int:user_id>', methods=['POST'])
    @owner_required
    def delete_user(user_id):
        if user_id != 1:
            user = User.query.get(user_id)
            if user:
                db.session.delete(user)
                db.session.commit()
        return redirect(url_for('dashboard'))
    
    @app.route('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))