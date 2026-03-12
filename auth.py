from flask import session, request, jsonify
from functools import wraps
from models import User, Log, db
from datetime import datetime
import hashlib
import hmac
from config import Config

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated_function

def owner_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
        user = User.query.get(session['user_id'])
        if not user or not user.is_owner():
            return jsonify({'status': 'error', 'message': 'Forbidden'}), 403
        return f(*args, **kwargs)
    return decorated_function

def pt_or_owner_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
        user = User.query.get(session['user_id'])
        if not user or (not user.is_owner() and not user.is_pt()):
            return jsonify({'status': 'error', 'message': 'Forbidden'}), 403
        return f(*args, **kwargs)
    return decorated_function

def rs_or_above_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
        user = User.query.get(session['user_id'])
        if not user or (not user.is_owner() and not user.is_pt() and not user.is_rs()):
            return jsonify({'status': 'error', 'message': 'Forbidden'}), 403
        return f(*args, **kwargs)
    return decorated_function

def log_action(user_id, action, details=''):
    log = Log(
        user_id=user_id,
        action=action,
        details=details,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent', '')
    )
    db.session.add(log)
    db.session.commit()

def verify_api_key(api_key):
    user = User.query.filter_by(api_key=api_key, is_active=True).first()
    if user and user.expired_at > datetime.utcnow():
        return user
    return None

def generate_device_token(device_id, api_key):
    secret = Config.SECRET_KEY
    message = f"{device_id}:{api_key}:{datetime.utcnow().timestamp()}"
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()