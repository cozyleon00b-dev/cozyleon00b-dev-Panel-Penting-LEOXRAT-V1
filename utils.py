import requests
import json
from datetime import datetime
import secrets
import string
import re

def send_discord_notification(webhook_url, title, message, color=0x00ff00):
    if not webhook_url:
        return
    
    data = {
        "embeds": [{
            "title": title,
            "description": message,
            "color": color,
            "timestamp": datetime.utcnow().isoformat(),
            "footer": {"text": "LEOXRAT V1 - Security System"}
        }]
    }
    
    try:
        requests.post(webhook_url, json=data, timeout=5)
    except:
        pass

def send_telegram_notification(bot_token, chat_id, message):
    if not bot_token or not chat_id:
        return
    
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    data = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML"
    }
    
    try:
        requests.post(url, json=data, timeout=5)
    except:
        pass

def generate_secure_password(length=12):
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def sanitize_input(text):
    if not text:
        return ''
    dangerous = ['<', '>', '"', "'", '&', 'script', 'javascript', 'onerror', 'onload']
    for item in dangerous:
        text = text.replace(item, '')
    return text

def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_username(username):
    pattern = r'^[a-zA-Z0-9_]{3,20}$'
    return re.match(pattern, username) is not None

def get_client_ip():
    from flask import request
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0]
    return request.remote_addr

def generate_api_key():
    return secrets.token_hex(32)

def format_datetime(dt):
    if not dt:
        return '-'
    return dt.strftime('%Y-%m-%d %H:%M:%S')