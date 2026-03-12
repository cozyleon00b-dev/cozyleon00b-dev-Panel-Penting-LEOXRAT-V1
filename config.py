import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'leox-rat-v1-super-secret-2026')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///leox.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Security
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    PERMANENT_SESSION_LIFETIME = 3600
    
    # Rate limiting
    RATELIMIT_ENABLED = True
    RATELIMIT_DEFAULT = "100/hour"
    
    # Discord & Telegram
    DISCORD_WEBHOOK = os.getenv('https://discord.com/api/webhooks/1481178735515533434/Vr0jt97dQfGi8TPzjsymh0p2FIo9itdhqPKQ9ZPBJPJLdJxxuZGIWC3zt3QNsRE7w0t4', '')
    TELEGRAM_BOT_TOKEN = os.getenv('8635369093:AAHXhYuapnoyeeKiGOxrj8JRqjN_Mu1e9to', '')
    TELEGRAM_CHAT_ID = os.getenv('8635369093', '')