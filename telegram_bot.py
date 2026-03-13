import requests
import json
import logging
import asyncio
import time
import os
import sys
import signal
import random
from datetime import datetime, timedelta
import secrets
import re

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# ========== HANDLE SHUTDOWN GRACEFULLY ==========
def signal_handler(sig, frame):
    logger.info("🛑 Bot shutting down...")
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# ========== KONFIGURASI ==========
BOT_TOKEN = os.environ.get('BOT_TOKEN', '8507698352:AAFjmgU-adIqpZGKdppqOoJ-rqc1Cbbo4H0')
API_BASE_URL = os.environ.get('API_BASE_URL', 'https://cozyleon00bxrat.pythonanywhere.com')
OWNER_API_KEY = os.environ.get('OWNER_API_KEY', '281235')
OWNER_USERNAME = os.environ.get('OWNER_USERNAME', '@Cozy_Store_official')
OWNER_LINK = os.environ.get('OWNER_LINK', 'https://t.me/Cozy_Store_official')
GROUP_LINK = os.environ.get('GROUP_LINK', 'https://t.me/CozystoreID')
OWNER_ID = int(os.environ.get('OWNER_ID', '8507698352'))

# ========== NOMOR PEMBAYARAN ==========
GOPAY_NUMBER = os.environ.get('GOPAY_NUMBER', '082132405651')
DANA_NUMBER = os.environ.get('DANA_NUMBER', '082132405651')

# ========== LOGGING SETUP ==========
LOG_FILE = "bot_activity.log"
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ========== STATUS PEMBAYARAN ==========
pending_payments = {}
completed_payments = {}

# ========== DATA SEMENTARA UNTUK ADD RS/PT ==========
add_rs_data = {}

# ========== HARGA ==========
PRICES = {
    'B': {
        'month1': 35000,
        'month2': 40000,
        'year': 45000,
        'permanent': 50000
    },
    'RS': {
        'month1': 40000,
        'month2': 45000,
        'year': 50000,
        'permanent': 55000
    },
    'PT': {
        'permanent': 60000
    }
}

# ========== NAMA ROLE ==========
ROLE_NAMES = {
    'B': '👤 BUYER',
    'RS': '🔄 RESELLER',
    'PT': '💼 PARTNERSHIP'
}

DURATION_NAMES = {
    'month1': '1 Bulan',
    'month2': '2 Bulan',
    'year': '1 Tahun',
    'permanent': 'Permanent'
}

# ========== FUNGSI GENERATE ID PEMBAYARAN ==========
def generate_payment_id(user_id):
    """Generate ID pembayaran unik"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = secrets.token_hex(3).upper()
    return f"TRX-{user_id}-{timestamp}-{random_str}"

# ========== FUNGSI FORMAT WAKTU ==========
def format_datetime_detail(dt):
    """Format datetime lengkap dengan hari, jam, menit, detik"""
    hari = dt.strftime('%A')
    tgl = dt.strftime('%Y-%m-%d')
    jam = dt.strftime('%H')
    menit = dt.strftime('%M')
    detik = dt.strftime('%S')
    
    # Translate hari ke Indonesia
    hari_indonesia = {
        'Monday': 'Senin',
        'Tuesday': 'Selasa',
        'Wednesday': 'Rabu',
        'Thursday': 'Kamis',
        'Friday': 'Jumat',
        'Saturday': 'Sabtu',
        'Sunday': 'Minggu'
    }
    hari = hari_indonesia.get(hari, hari)
    
    return {
        'hari': hari,
        'tanggal': tgl,
        'jam': jam,
        'menit': menit,
        'detik': detik
    }

# ========== FUNGSI GET ESTIMASI VERIFIKASI ==========
def get_verif_estimate():
    """Random pilih estimasi waktu (kadang fast, kadang normal)"""
    if random.random() < 0.3:
        return "2 HARI ATAU KURANG"
    else:
        return "5 HARI"

# ========== FUNGSI DATABASE KE LEOXRAT ==========
def add_user_to_leoxrat(email, username, role, duration, password=None):
    """Tambah user baru ke database LEOXRAT via API"""
    try:
        data = {
            'email': email,
            'username': username,
            'role': role,
            'duration': duration,
            'api_key': OWNER_API_KEY
        }
        if password:
            data['password'] = password
            
        response = requests.post(f"{API_BASE_URL}/api/telegram/add_user", json=data, timeout=10)
        
        if response.status_code == 200:
            logger.info(f"✅ User added via API: {email} ({role})")
            return response.json()
        else:
            logger.error(f"❌ API Error: {response.status_code}")
            return {'status': 'error', 'message': f'API Error: {response.status_code}'}
    except Exception as e:
        logger.error(f"❌ Exception in add_user_to_leoxrat: {e}")
        return {'status': 'error', 'message': str(e)}

def update_user_role(email, new_role, duration):
    """Update role user yang sudah ada (contoh: dari BUYER ke RS/PT)"""
    try:
        data = {
            'email': email,
            'role': new_role,
            'duration': duration,
            'api_key': OWNER_API_KEY
        }
        response = requests.post(f"{API_BASE_URL}/api/telegram/update_role", json=data, timeout=10)
        
        if response.status_code == 200:
            logger.info(f"✅ User role updated: {email} -> {new_role}")
            return response.json()
        else:
            logger.error(f"❌ API Error updating role: {response.status_code}")
            return {'status': 'error', 'message': f'API Error: {response.status_code}'}
    except Exception as e:
        logger.error(f"❌ Exception in update_user_role: {e}")
        return {'status': 'error', 'message': str(e)}

def check_user_exists(email):
    """Cek apakah user sudah ada di database"""
    try:
        response = requests.get(f"{API_BASE_URL}/api/telegram/check_user", 
                               params={'email': email, 'api_key': OWNER_API_KEY},
                               timeout=5)
        return response.json()
    except:
        return {'exists': False}

def get_user_by_telegram_id(telegram_id):
    """Ambil data user berdasarkan telegram ID"""
    try:
        response = requests.get(f"{API_BASE_URL}/api/telegram/get_user_by_telegram_id",
                               params={'telegram_id': telegram_id, 'api_key': OWNER_API_KEY},
                               timeout=5)
        return response.json()
    except Exception as e:
        logger.error(f"❌ Error getting user by telegram ID: {e}")
        return None

def update_user_telegram_id(email, telegram_id, telegram_username):
    """Update telegram ID user setelah beli"""
    try:
        data = {
            'email': email,
            'telegram_id': telegram_id,
            'telegram_username': telegram_username,
            'api_key': OWNER_API_KEY
        }
        response = requests.post(f"{API_BASE_URL}/api/telegram/update_telegram_id", json=data, timeout=10)
        return response.status_code == 200
    except:
        return False

def generate_username_from_email(email):
    """Generate username dari email (ambil sebelum @)"""
    username = email.split('@')[0]
    username = re.sub(r'[^a-zA-Z0-9_]', '', username)
    if len(username) > 20:
        username = username[:20]
    if len(username) < 3:
        username = f"user{secrets.token_hex(2)}"
    return username

def generate_username_from_telegram(username):
    """Generate username dari telegram username"""
    clean = re.sub(r'[^a-zA-Z0-9_]', '', username)
    if len(clean) > 20:
        clean = clean[:20]
    if len(clean) < 3:
        clean = f"user{secrets.token_hex(2)}"
    return clean

# ========== COMMAND: /ADDRS (OWNER ONLY) ==========
async def addrs_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tambah Reseller (OWNER ONLY)"""
    user = update.effective_user
    
    # Cek apakah user adalah OWNER
    if user.id != OWNER_ID:
        await update.message.reply_text("❌ Hanya OWNER yang bisa menggunakan command ini!")
        return
    
    # Cek format command
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format Salah!*\n\n"
            "`/AddRS <link_telegram>`\n\n"
            "*Contoh:*\n"
            "`/AddRS https://t.me/username`\n"
            "`/AddRS @username`\n\n"
            "Setelah itu pilih durasi dengan tombol di bawah.",
            parse_mode='Markdown'
        )
        return
    
    telegram_link = args[0]
    
    # Extract username dari link
    username = telegram_link.strip()
    if 't.me/' in username:
        username = username.split('t.me/')[-1].split('/')[0]
    elif username.startswith('@'):
        username = username[1:]
    
    # Simpan data sementara
    add_rs_data[user.id] = {
        'telegram_username': username,
        'telegram_link': telegram_link,
        'role': 'RS'
    }
    
    # Buat tombol pilihan durasi
    keyboard = [
        [InlineKeyboardButton("1 Bulan - Rp 40.000", callback_data='addrs_duration_month1')],
        [InlineKeyboardButton("2 Bulan - Rp 45.000", callback_data='addrs_duration_month2')],
        [InlineKeyboardButton("1 Tahun - Rp 50.000", callback_data='addrs_duration_year')],
        [InlineKeyboardButton("Permanent - Rp 55.000", callback_data='addrs_duration_permanent')],
        [InlineKeyboardButton("❌ BATAL", callback_data='addrs_cancel')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"🔄 *TAMBAH RESELLER*\n\n"
        f"Username: @{username}\n"
        f"Link: {telegram_link}\n\n"
        f"Pilih durasi untuk akun ini:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ========== COMMAND: /ADDPT (OWNER ONLY) ==========
async def addpt_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tambah Partnership (OWNER ONLY) - LANGSUNG PERMANENT"""
    user = update.effective_user
    
    # Cek apakah user adalah OWNER
    if user.id != OWNER_ID:
        await update.message.reply_text("❌ Hanya OWNER yang bisa menggunakan command ini!")
        return
    
    # Cek format command
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format Salah!*\n\n"
            "`/AddPT <link_telegram>`\n\n"
            "*Contoh:*\n"
            "`/AddPT https://t.me/username`\n"
            "`/AddPT @username`",
            parse_mode='Markdown'
        )
        return
    
    telegram_link = args[0]
    
    # Extract username dari link
    username = telegram_link.strip()
    if 't.me/' in username:
        username = username.split('t.me/')[-1].split('/')[0]
    elif username.startswith('@'):
        username = username[1:]
    
    # Generate email dan password
    email = f"{username}@telegram.user"
    clean_username = generate_username_from_telegram(username)
    password = secrets.token_hex(6)
    
    # Cek apakah user sudah ada
    check = check_user_exists(email)
    
    if check.get('exists'):
        # User sudah ada, update role ke PT
        loading_msg = await update.message.reply_text("⏳ *User sudah ada, mengupdate role ke PT...*", parse_mode='Markdown')
        result = update_user_role(email, 'PT', 'permanent')
        
        if result.get('status') == 'success':
            success_message = (
                f"✅ *USER DIUPGRADE KE PARTNERSHIP!*\n\n"
                f"📧 *Email:* `{email}`\n"
                f"🎭 *Role Baru:* {ROLE_NAMES['PT']}\n"
                f"⏰ *Durasi:* Permanent\n"
                f"🔗 *Telegram:* {telegram_link}\n\n"
                f"User sudah di-upgrade dari role sebelumnya!"
            )
            await loading_msg.edit_text(success_message, parse_mode='Markdown')
            logger.info(f"✅ Owner upgraded user to PT: {email}")
        else:
            await loading_msg.edit_text(f"❌ Gagal upgrade user: {result.get('message')}")
        
    else:
        # User belum ada, buat baru
        loading_msg = await update.message.reply_text("⏳ *Menambahkan Partnership baru...*", parse_mode='Markdown')
        result = add_user_to_leoxrat(email, clean_username, 'PT', 'permanent', password)
        
        if result.get('status') == 'success':
            success_message = (
                f"✅ *BERHASIL MEMBUAT AKUN PARTNERSHIP!*\n\n"
                f"📧 *Email:* `{email}`\n"
                f"👤 *Username:* `{clean_username}`\n"
                f"🔑 *Password:* `{password}`\n"
                f"🎭 *Role:* {ROLE_NAMES['PT']}\n"
                f"⏰ *Durasi:* Permanent\n"
                f"🔗 *Telegram:* {telegram_link}\n\n"
                f"⚠️ *Tolong jaga pesan ini agar bisa login ke LEOXRAT*\n"
                f"🌐 *Login di:* {API_BASE_URL}"
            )
            await loading_msg.edit_text(success_message, parse_mode='Markdown')
            logger.info(f"✅ Owner added new PT: {email}")
        else:
            await loading_msg.edit_text(f"❌ Gagal membuat akun: {result.get('message')}")

# ========== HANDLER UNTUK DURASI ADDRS ==========
async def addrs_duration_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle pilihan durasi untuk AddRS"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    # Cek apakah user adalah OWNER
    if user_id != OWNER_ID:
        await query.edit_message_text("❌ Hanya OWNER yang bisa menggunakan fitur ini!")
        return
    
    # Cek apakah ada data sementara
    if user_id not in add_rs_data:
        await query.edit_message_text("❌ Session expired. Mulai lagi /AddRS")
        return
    
    data = add_rs_data[user_id]
    
    if query.data == 'addrs_cancel':
        del add_rs_data[user_id]
        await query.edit_message_text("❌ *Dibatalkan.*", parse_mode='Markdown')
        return
    
    # Extract durasi
    duration = query.data.replace('addrs_duration_', '')
    
    # Generate email dan password
    email = f"{data['telegram_username']}@telegram.user"
    clean_username = generate_username_from_telegram(data['telegram_username'])
    password = secrets.token_hex(6)
    
    # Cek apakah user sudah ada
    check = check_user_exists(email)
    
    if check.get('exists'):
        # User sudah ada, update role ke RS
        await query.edit_message_text("⏳ *User sudah ada, mengupdate role ke RESELLER...*", parse_mode='Markdown')
        result = update_user_role(email, 'RS', duration)
        
        if result.get('status') == 'success':
            success_message = (
                f"✅ *USER DIUPGRADE KE RESELLER!*\n\n"
                f"📧 *Email:* `{email}`\n"
                f"🎭 *Role Baru:* {ROLE_NAMES['RS']}\n"
                f"⏰ *Durasi:* {DURATION_NAMES[duration]}\n"
                f"🔗 *Telegram:* {data['telegram_link']}\n\n"
                f"User sudah di-upgrade dari role sebelumnya!"
            )
            await query.edit_message_text(success_message, parse_mode='Markdown')
            logger.info(f"✅ Owner upgraded user to RS: {email}")
        else:
            await query.edit_message_text(f"❌ Gagal upgrade user: {result.get('message')}")
        
    else:
        # User belum ada, buat baru
        await query.edit_message_text("⏳ *Menambahkan Reseller baru...*", parse_mode='Markdown')
        result = add_user_to_leoxrat(email, clean_username, 'RS', duration, password)
        
        if result.get('status') == 'success':
            success_message = (
                f"✅ *BERHASIL MEMBUAT AKUN RESELLER!*\n\n"
                f"📧 *Email:* `{email}`\n"
                f"👤 *Username:* `{clean_username}`\n"
                f"🔑 *Password:* `{password}`\n"
                f"🎭 *Role:* {ROLE_NAMES['RS']}\n"
                f"⏰ *Durasi:* {DURATION_NAMES[duration]}\n"
                f"🔗 *Telegram:* {data['telegram_link']}\n\n"
                f"⚠️ *Tolong jaga pesan ini agar bisa login ke LEOXRAT*\n"
                f"🌐 *Login di:* {API_BASE_URL}"
            )
            await query.edit_message_text(success_message, parse_mode='Markdown')
            logger.info(f"✅ Owner added new RS: {email}")
        else:
            await query.edit_message_text(f"❌ Gagal membuat akun: {result.get('message')}")
    
    # Hapus data sementara
    del add_rs_data[user_id]

# ========== COMMAND: /APPROVE (OWNER ONLY) ==========
async def approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Approve pembayaran berdasarkan ID (OWNER ONLY)
       - Jika user baru → buat akun baru
       - Jika user sudah ada (beli RS/PT) → update role
    """
    user = update.effective_user
    
    # Cek apakah user adalah OWNER
    if user.id != OWNER_ID:
        await update.message.reply_text("❌ Hanya OWNER yang bisa menggunakan command ini!")
        return
    
    # Cek format command
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format Salah!*\n\n"
            "`/approve <ID_PEMBAYARAN>`\n\n"
            "*Contoh:*\n"
            "`/approve TRX-123456-20250312-123456-ABC123`",
            parse_mode='Markdown'
        )
        return
    
    payment_id = args[0]
    
    # Cari payment di pending_payments
    if payment_id not in pending_payments:
        await update.message.reply_text(
            f"❌ *ID Pembayaran tidak ditemukan!*\n\n"
            f"ID: `{payment_id}`\n\n"
            f"Pastikan ID benar atau payment sudah diproses.",
            parse_mode='Markdown'
        )
        return
    
    payment = pending_payments[payment_id]
    
    # Kirim loading
    loading_msg = await update.message.reply_text("⏳ *Memproses persetujuan...*", parse_mode='Markdown')
    
    # Cek apakah user sudah punya akun dengan email ini
    check = check_user_exists(payment['email'])
    
    if check.get('exists'):
        # User sudah ada, berarti ini pembelian upgrade role (RS/PT)
        # Update role sesuai yang dibeli
        result = update_user_role(payment['email'], payment['role'], payment['duration'])
        
        if result.get('status') == 'success':
            user_message = (
                f"✅ *AKUN DIUPGRADE!*\n\n"
                f"📧 *Email:* `{payment['email']}`\n"
                f"🎭 *Role Baru:* {ROLE_NAMES[payment['role']]}\n"
                f"⏰ *Durasi:* {DURATION_NAMES[payment['duration']]}\n\n"
                f"🌐 *Login di:* {API_BASE_URL}\n\n"
                f"⚠️ *Role akun Anda telah diupgrade!*\n"
                f"Silakan login dengan email yang sama."
            )
            
            # Kirim notifikasi ke user
            try:
                await context.bot.send_message(
                    payment['user_id'],
                    user_message,
                    parse_mode='Markdown'
                )
                logger.info(f"✅ User upgraded: {payment['email']} -> {payment['role']}")
            except Exception as e:
                logger.error(f"Failed to notify user: {e}")
            
            # Update status payment
            payment['status'] = 'completed'
            payment['activated_by'] = user.id
            payment['activated_at'] = datetime.utcnow().isoformat()
            
            # Pindahkan ke completed_payments
            completed_payments[payment_id] = payment
            del pending_payments[payment_id]
            
            await loading_msg.edit_text(
                f"✅ *USER DIUPGRADE!*\n\n"
                f"ID: `{payment_id}`\n"
                f"User: @{payment['username'] or 'no username'}\n"
                f"Email: `{payment['email']}`\n"
                f"Role Baru: {ROLE_NAMES[payment['role']]}\n\n"
                f"User sudah mendapat notifikasi.",
                parse_mode='Markdown'
            )
            
        else:
            await loading_msg.edit_text(f"❌ Gagal upgrade user: {result.get('message')}")
        
    else:
        # User belum ada, buat akun baru
        password = secrets.token_hex(6)
        result = add_user_to_leoxrat(
            payment['email'], 
            payment['user_input_username'], 
            payment['role'], 
            payment['duration'], 
            password
        )
        
        if result.get('status') == 'success':
            user_message = (
                f"✅ *BERHASIL MEMBUAT AKUN!*\n\n"
                f"📧 *Email:* `{payment['email']}`\n"
                f"🔑 *Password:* `{password}`\n"
                f"🎭 *Role:* {ROLE_NAMES[payment['role']]}\n"
                f"⏰ *Durasi:* {DURATION_NAMES[payment['duration']]}\n\n"
                f"🌐 *Login di:* {API_BASE_URL}\n\n"
                f"⚠️ *Tolong jaga pesan ini agar bisa login ke LEOXRAT*\n"
                f"📞 Jika ada kendala, hubungi yang melakukan transaksi dengan anda!"
            )
            
            try:
                await context.bot.send_message(
                    payment['user_id'],
                    user_message,
                    parse_mode='Markdown'
                )
                logger.info(f"Account activated for {payment['email']} by owner via /approve")
            except Exception as e:
                logger.error(f"Failed to notify user: {e}")
            
            # Update status payment
            payment['status'] = 'completed'
            payment['activated_by'] = user.id
            payment['activated_at'] = datetime.utcnow().isoformat()
            
            # Pindahkan ke completed_payments
            completed_payments[payment_id] = payment
            del pending_payments[payment_id]
            
            await loading_msg.edit_text(
                f"✅ *AKUN BERHASIL DIBUAT!*\n\n"
                f"ID: `{payment_id}`\n"
                f"User: @{payment['username'] or 'no username'}\n"
                f"Email: `{payment['email']}`\n"
                f"Password: `{password}`\n\n"
                f"User sudah mendapat notifikasi.",
                parse_mode='Markdown'
            )
            
        else:
            await loading_msg.edit_text(
                f"❌ *GAGAL MEMBUAT AKUN*\n\n"
                f"Error: {result.get('message', 'Unknown error')}",
                parse_mode='Markdown'
            )

# ========== COMMAND: /DECLINE (OWNER ONLY) ==========
async def decline_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tolak pembayaran berdasarkan ID (OWNER ONLY)"""
    user = update.effective_user
    
    # Cek apakah user adalah OWNER
    if user.id != OWNER_ID:
        await update.message.reply_text("❌ Hanya OWNER yang bisa menggunakan command ini!")
        return
    
    # Cek format command
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format Salah!*\n\n"
            "`/decline <ID_PEMBAYARAN>`\n\n"
            "*Contoh:*\n"
            "`/decline TRX-123456-20250312-123456-ABC123`",
            parse_mode='Markdown'
        )
        return
    
    payment_id = args[0]
    
    # Cari payment di pending_payments
    if payment_id not in pending_payments:
        await update.message.reply_text(
            f"❌ *ID Pembayaran tidak ditemukan!*\n\n"
            f"ID: `{payment_id}`",
            parse_mode='Markdown'
        )
        return
    
    payment = pending_payments[payment_id]
    
    # Kirim notifikasi ke user
    try:
        await context.bot.send_message(
            payment['user_id'],
            "❌ *PEMBAYARAN DITOLAK*\n\n"
            "Mohon hubungi owner untuk informasi lebih lanjut.\n\n"
            "Kemungkinan:\n"
            "• Bukti transfer tidak valid\n"
            "• Nominal tidak sesuai\n"
            "• Transfer ke rekening salah",
            parse_mode='Markdown'
        )
    except:
        pass
    
    # Update status
    payment['status'] = 'rejected'
    payment['rejected_by'] = user.id
    payment['rejected_at'] = datetime.utcnow().isoformat()
    
    # Pindahkan ke completed (rejected) atau hapus
    completed_payments[payment_id] = payment
    del pending_payments[payment_id]
    
    await update.message.reply_text(
        f"❌ *PEMBAYARAN DITOLAK*\n\n"
        f"ID: `{payment_id}`\n"
        f"User: @{payment['username'] or 'no username'}\n"
        f"Email: `{payment['email']}`",
        parse_mode='Markdown'
    )
    
    logger.info(f"Payment rejected: {payment_id} by owner via /decline")

# ========== COMMAND: /ADDUSER (OWNER, PT, RS) ==========
async def adduser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tambah user manual (untuk OWNER, PT, RS)"""
    user = update.effective_user
    
    # Cek apakah user terdaftar
    user_data = get_user_by_telegram_id(user.id)
    
    if not user_data:
        await update.message.reply_text("❌ Kamu tidak terdaftar sebagai reseller/PT/owner!")
        return
    
    user_role = user_data.get('role')
    daily_remaining = user_data.get('daily_remaining', 0)
    daily_limit = user_data.get('daily_limit', 0)
    
    # Cek apakah user punya hak
    if user_role not in ['owner', 'PT', 'RS']:
        await update.message.reply_text("❌ Hanya OWNER, PT, dan RESELLER yang bisa menambah user!")
        return
    
    # Cek format command
    args = context.args
    if len(args) < 4:
        await update.message.reply_text(
            "❌ *Format Salah!*\n\n"
            "`/adduser <email> <username> <role> <duration>`\n\n"
            "*Contoh:*\n"
            "`/adduser buyer@email.com buyer B month1`\n\n"
            "*Role:* Hanya B (BUYER) yang bisa dibuat\n"
            "*Duration:* month1, month2, year, permanent\n\n"
            f"*Sisa hari ini:* {daily_remaining}/{daily_limit}",
            parse_mode='Markdown'
        )
        return
    
    email = args[0]
    username = args[1]
    new_role = args[2].upper()
    duration = args[3]
    
    # Validasi role baru (hanya bisa bikin BUYER untuk PT/RS, owner bisa apa aja)
    if user_role == 'owner':
        if new_role not in ['B', 'RS', 'PT']:
            await update.message.reply_text("❌ Role harus B, RS, atau PT!")
            return
    else:
        if new_role != 'B':
            await update.message.reply_text("❌ Kamu hanya bisa membuat user dengan role BUYER!")
            return
    
    # Validasi email
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        await update.message.reply_text("❌ Email tidak valid!")
        return
    
    # Validasi username
    if not re.match(r'^[a-zA-Z0-9_]{3,20}$', username):
        await update.message.reply_text("❌ Username harus 3-20 karakter (huruf, angka, _)")
        return
    
    # Validasi duration
    if duration not in ['month1', 'month2', 'year', 'permanent']:
        await update.message.reply_text("❌ Duration harus month1, month2, year, atau permanent!")
        return
    
    # Cek limit harian (kecuali owner)
    if user_role != 'owner':
        if daily_remaining <= 0:
            await update.message.reply_text(f"❌ Limit harian habis! ({daily_limit}/{daily_limit})")
            return
    
    # Cek apakah user sudah ada
    check = check_user_exists(email)
    if check.get('exists'):
        await update.message.reply_text("❌ Email sudah terdaftar!")
        return
    
    # Generate password random
    password = secrets.token_hex(6)
    
    # Kirim loading
    loading_msg = await update.message.reply_text("⏳ *Menambahkan user...*", parse_mode='Markdown')
    
    # Add user ke database
    result = add_user_to_leoxrat(email, username, new_role, duration, password)
    
    if result.get('status') == 'success':
        logger.info(f"✅ {user_role} {user.id} added user: {email} ({new_role})")
        
        # Format pesan sukses sesuai permintaan
        success_message = (
            f"✅ *BERHASIL MEMBUAT AKUN!*\n\n"
            f"📧 *Email:* `{email}`\n"
            f"🔑 *Password:* `{password}`\n"
            f"🎭 *Role:* {ROLE_NAMES[new_role]}\n"
            f"⏰ *Durasi:* {DURATION_NAMES[duration]}\n\n"
            f"⚠️ *Tolong jaga pesan ini agar bisa login ke LEOXRAT*\n"
            f"🌐 *Login di:* {API_BASE_URL}\n\n"
            f"📞 Jika ada kendala, hubungi yang melakukan transaksi dengan anda!"
        )
        
        await loading_msg.edit_text(success_message, parse_mode='Markdown')
        
    else:
        logger.error(f"❌ Failed to add user: {result.get('message')}")
        await loading_msg.edit_text(
            f"❌ *GAGAL MEMBUAT AKUN*\n\n"
            f"Error: {result.get('message', 'Unknown error')}",
            parse_mode='Markdown'
        )

# ========== COMMAND: /DELETEUSER (OWNER ONLY) ==========
async def deleteuser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Hapus user (hanya OWNER)"""
    user = update.effective_user
    
    # Cek apakah user adalah OWNER
    user_data = get_user_by_telegram_id(user.id)
    
    if not user_data or user_data.get('role') != 'owner':
        await update.message.reply_text("❌ Hanya OWNER yang bisa menghapus user!")
        return
    
    # Cek format command
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format Salah!*\n\n"
            "`/deleteuser <email>`\n\n"
            "*Contoh:*\n"
            "`/deleteuser buyer@email.com`",
            parse_mode='Markdown'
        )
        return
    
    email = args[0]
    
    # Validasi email
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        await update.message.reply_text("❌ Email tidak valid!")
        return
    
    # Kirim loading
    loading_msg = await update.message.reply_text("⏳ *Menghapus user...*", parse_mode='Markdown')
    
    # Panggil API delete user
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/telegram/delete_user",
            json={'email': email, 'api_key': OWNER_API_KEY},
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get('status') == 'success':
                await loading_msg.edit_text(
                    f"✅ *USER BERHASIL DIHAPUS!*\n\n"
                    f"📧 Email: `{email}`",
                    parse_mode='Markdown'
                )
                logger.info(f"✅ Owner {user.id} deleted user: {email}")
            else:
                await loading_msg.edit_text(
                    f"❌ *GAGAL MENGHAPUS USER*\n\n"
                    f"Error: {result.get('message', 'Unknown error')}",
                    parse_mode='Markdown'
                )
        else:
            await loading_msg.edit_text(
                f"❌ *GAGAL MENGHAPUS USER*\n\n"
                f"Error: API Error {response.status_code}",
                parse_mode='Markdown'
            )
    except Exception as e:
        logger.error(f"❌ Error deleting user: {e}")
        await loading_msg.edit_text(
            f"❌ *GAGAL MENGHAPUS USER*\n\n"
            f"Error: {str(e)}",
            parse_mode='Markdown'
        )

# ========== COMMAND: /LOGS (OWNER ONLY) ==========
async def logs_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lihat log aktivitas bot (OWNER ONLY)"""
    user = update.effective_user
    
    # Cek apakah user adalah OWNER
    user_data = get_user_by_telegram_id(user.id)
    
    if not user_data or user_data.get('role') != 'owner':
        await update.message.reply_text("❌ Hanya OWNER yang bisa melihat log!")
        return
    
    # Cek apakah ada argumen (jumlah baris)
    args = context.args
    lines = 20  # default
    
    if len(args) > 0:
        try:
            lines = int(args[0])
            if lines < 1 or lines > 100:
                lines = 20
        except:
            pass
    
    # Baca file log
    try:
        if not os.path.exists(LOG_FILE):
            await update.message.reply_text("📝 *Log file belum ada.*", parse_mode='Markdown')
            return
        
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            all_logs = f.readlines()
        
        # Ambil N baris terakhir
        last_logs = all_logs[-lines:] if len(all_logs) > lines else all_logs
        
        if not last_logs:
            await update.message.reply_text("📝 *Log kosong.*", parse_mode='Markdown')
            return
        
        # Format pesan
        log_text = f"📋 *{len(last_logs)} Log Terakhir:*\n\n"
        for log in last_logs:
            # Potong log kalo kepanjangan
            log = log.strip()
            if len(log) > 100:
                log = log[:100] + "..."
            log_text += f"`{log}`\n"
        
        # Split kalo kepanjangan
        if len(log_text) > 4000:
            log_text = log_text[:4000] + "...\n*(Log dipotong, terlalu panjang)*"
        
        await update.message.reply_text(log_text, parse_mode='Markdown')
        logger.info(f"✅ Owner {user.id} viewed logs")
        
    except Exception as e:
        logger.error(f"❌ Error reading logs: {e}")
        await update.message.reply_text(f"❌ Error membaca log: {e}")

# ========== COMMAND: /START ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Welcome message + menu utama"""
    user = update.effective_user
    logger.info(f"User @{user.username or user.id} started bot")
    
    # Cek apakah user sudah terdaftar di database
    user_data = get_user_by_telegram_id(user.id)
    
    welcome_text = (
        f"🌟 *SELAMAT DATANG DI LEOXRAT STORE* 🌟\n\n"
        f"Halo {user.first_name}! 👋\n\n"
        f"🔥 *LEOXRAT V1* adalah panel kontrol real attack dengan fitur lengkap:\n"
        f"✅ Unlimited Devices\n"
        f"✅ 20+ Real Attack Methods\n"
        f"✅ Anti DDoS Protection\n"
        f"✅ Free Update Selamanya\n\n"
    )
    
    if user_data:
        welcome_text += (
            f"📊 *Status Akun:*\n"
            f"Role: {ROLE_NAMES.get(user_data.get('role'), 'Unknown')}\n"
            f"Sisa Add User: {user_data.get('daily_remaining', 0)}/{user_data.get('daily_limit', 0)}\n\n"
        )
    else:
        welcome_text += f"💡 *Kamu belum punya akun!* Silakan beli paket di bawah.\n\n"
    
    welcome_text += f"👇 *Klik tombol di bawah untuk memulai!*"
    
    keyboard = [
        [InlineKeyboardButton("🛒 BELI PAKET", callback_data='menu_buy')],
        [InlineKeyboardButton("📋 CEK HARGA", callback_data='menu_prices')],
        [InlineKeyboardButton("❓ CARA ORDER", callback_data='menu_help')],
        [InlineKeyboardButton("📞 HUBUNGI OWNER", callback_data='contact_owner')]
    ]
    
    # Kalo user adalah RESELLER/PT, tampilkan info tambahan
    if user_data and user_data.get('role') in ['RS', 'PT']:
        keyboard.insert(1, [InlineKeyboardButton("📊 CEK SISA ADD USER", callback_data='check_daily_limit')])
    
    # Kalo user adalah OWNER, tampilkan command khusus
    if user_data and user_data.get('role') == 'owner':
        keyboard.insert(1, [InlineKeyboardButton("👑 ADMIN PANEL", callback_data='admin_panel')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')

# ========== CEK DAILY LIMIT ==========
async def check_daily_limit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cek sisa daily limit"""
    query = update.callback_query
    await query.answer()
    
    user_data = get_user_by_telegram_id(query.from_user.id)
    
    if not user_data or user_data.get('role') not in ['RS', 'PT', 'owner']:
        await query.edit_message_text("❌ Fitur ini hanya untuk RESELLER, PT, dan OWNER!")
        return
    
    await query.edit_message_text(
        f"📊 *SISA ADD USER HARI INI*\n\n"
        f"Role: {ROLE_NAMES.get(user_data.get('role'))}\n"
        f"Sisa: {user_data.get('daily_remaining', 0)}/{user_data.get('daily_limit', 0)}\n\n"
        f"Reset setiap jam 00:00 WIB",
        parse_mode='Markdown'
    )

# ========== ADMIN PANEL (UNTUK OWNER) ==========
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Panel admin untuk owner"""
    query = update.callback_query
    await query.answer()
    
    user_data = get_user_by_telegram_id(query.from_user.id)
    
    if not user_data or user_data.get('role') != 'owner':
        await query.edit_message_text("❌ Hanya OWNER yang bisa akses panel ini!")
        return
    
    # Hitung jumlah pending payments
    pending_count = len(pending_payments)
    
    text = (
        "👑 *ADMIN PANEL*\n\n"
        "🔹 *Command untuk OWNER:*\n"
        "`/adduser <email> <username> B <duration>` - Tambah user\n"
        "`/AddRS <link>` - Tambah Reseller (pilih durasi via tombol)\n"
        "`/AddPT <link>` - Tambah Partnership (langsung permanent)\n"
        "`/deleteuser <email>` - Hapus user\n"
        "`/logs [jumlah]` - Lihat log bot\n"
        "`/approve <ID>` - Setujui pembayaran\n"
        "`/decline <ID>` - Tolak pembayaran\n"
        "`/stats` - Statistik bot\n\n"
        f"🔹 *Pending Payments:* {pending_count}\n\n"
        "🔹 *Untuk PT & RESELLER:*\n"
        "• Limit PT: 10x/hari\n"
        "• Limit RS: 3x/hari\n"
        "• Mereka hanya bisa membuat role BUYER via /adduser\n"
    )
    
    # Tampilkan daftar pending payments
    if pending_payments:
        text += "\n🔹 *Daftar Pending Payments:*\n"
        for pid, pay in list(pending_payments.items())[:5]:  # Max 5
            waktu = datetime.fromisoformat(pay['created_at']).strftime('%d/%m %H:%M')
            text += f"• `{pid[:16]}...` - {pay['email']} - Rp {pay['price']:,} ({waktu})\n"
        if len(pending_payments) > 5:
            text += f"• ... dan {len(pending_payments)-5} lainnya\n"
    
    keyboard = [[InlineKeyboardButton("◀️ KEMBALI", callback_data='back_to_main')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')

# ========== COMMAND: /HELP ==========
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan bantuan"""
    user = update.effective_user
    user_data = get_user_by_telegram_id(user.id)
    
    help_text = (
        "📋 *DAFTAR COMMAND*\n\n"
        "*Untuk Semua User:*\n"
        "`/start` - Mulai bot\n"
        "`/help` - Tampilkan bantuan ini\n\n"
    )
    
    # Command untuk RESELLER/PT
    if user_data and user_data.get('role') in ['RS', 'PT']:
        help_text += (
            "*Untuk RESELLER/PT:*\n"
            "`/adduser <email> <username> B <duration>` - Tambah user (limit: "
            f"{user_data.get('daily_limit', 0)}x/hari)\n"
            "`/ceksisa` - Cek sisa add user\n\n"
        )
    
    # Command khusus OWNER
    if user_data and user_data.get('role') == 'owner':
        help_text += (
            "*Khusus OWNER:*\n"
            "`/adduser <email> <username> B <duration>` - Tambah user\n"
            "`/AddRS <link>` - Tambah Reseller\n"
            "`/AddPT <link>` - Tambah Partnership\n"
            "`/deleteuser <email>` - Hapus user\n"
            "`/logs [jumlah]` - Lihat log aktivitas\n"
            "`/approve <ID>` - Setujui pembayaran\n"
            "`/decline <ID>` - Tolak pembayaran\n"
            "`/stats` - Lihat statistik bot\n"
            "`/broadcast <pesan>` - Kirim pesan ke semua user\n\n"
            "*Contoh:*\n"
            "`/approve TRX-123456-20250312-123456-ABC123`\n"
            "`/AddRS @username`\n"
            "`/deleteuser test@email.com`\n"
            "`/logs 50`\n"
        )
    
    help_text += "\n❓ Ada kendala? Hubungi owner."
    
    keyboard = [[InlineKeyboardButton("📞 HUBUNGI OWNER", url=OWNER_LINK)]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(help_text, reply_markup=reply_markup, parse_mode='Markdown')

# ========== COMMAND: /STATS (OWNER ONLY) ==========
async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lihat statistik bot (OWNER ONLY)"""
    user = update.effective_user
    
    user_data = get_user_by_telegram_id(user.id)
    
    if not user_data or user_data.get('role') != 'owner':
        await update.message.reply_text("❌ Hanya OWNER yang bisa menggunakan command ini!")
        return
    
    # Hitung statistik
    try:
        # Hitung jumlah pending payments
        pending_count = len(pending_payments)
        completed_count = len(completed_payments)
        
        # Hitung ukuran file log
        log_size = 0
        if os.path.exists(LOG_FILE):
            log_size = os.path.getsize(LOG_FILE)
        
        # Ambil info dari API
        try:
            response = requests.get(f"{API_BASE_URL}/api/telegram/stats", 
                                   params={'api_key': OWNER_API_KEY},
                                   timeout=5)
            if response.status_code == 200:
                api_stats = response.json()
                total_users = api_stats.get('total_users', '?')
                total_devices = api_stats.get('total_devices', '?')
            else:
                total_users = '?'
                total_devices = '?'
        except:
            total_users = '?'
            total_devices = '?'
        
        stats_text = (
            f"📊 *STATISTIK BOT*\n\n"
            f"*Database LEOXRAT:*\n"
            f"👥 Total Users: {total_users}\n"
            f"📱 Total Devices: {total_devices}\n\n"
            f"*Transaksi:*\n"
            f"⏳ Pending: {pending_count}\n"
            f"✅ Completed: {completed_count}\n\n"
            f"*Bot:*\n"
            f"📝 Log File: {log_size/1024:.1f} KB\n\n"
        )
        
        await update.message.reply_text(stats_text, parse_mode='Markdown')
        logger.info(f"✅ Owner {user.id} viewed stats")
        
    except Exception as e:
        logger.error(f"❌ Error in stats: {e}")
        await update.message.reply_text(f"❌ Error: {e}")

# ========== COMMAND: /BROADCAST (OWNER ONLY) ==========
async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kirim pesan ke semua user (butuh database user)"""
    user = update.effective_user
    
    user_data = get_user_by_telegram_id(user.id)
    
    if not user_data or user_data.get('role') != 'owner':
        await update.message.reply_text("❌ Hanya OWNER yang bisa menggunakan command ini!")
        return
    
    if not context.args:
        await update.message.reply_text("❌ Masukkan pesan! Contoh: `/broadcast Halo semua`", parse_mode='Markdown')
        return
    
    message = ' '.join(context.args)
    
    await update.message.reply_text(
        f"📢 *Broadcast terkirim!*\n\n"
        f"Pesan: {message}\n\n"
        f"*(Fitur broadcast membutuhkan database user)*",
        parse_mode='Markdown'
    )

# ========== COMMAND: /CEKSISA ==========
async def ceksisa_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cek sisa daily limit untuk RESELLER/PT"""
    user = update.effective_user
    
    user_data = get_user_by_telegram_id(user.id)
    
    if not user_data:
        await update.message.reply_text("❌ Kamu belum terdaftar sebagai RESELLER/PT!")
        return
    
    if user_data.get('role') not in ['RS', 'PT', 'owner']:
        await update.message.reply_text("❌ Fitur ini hanya untuk RESELLER dan PT!")
        return
    
    await update.message.reply_text(
        f"📊 *SISA ADD USER HARI INI*\n\n"
        f"Role: {ROLE_NAMES.get(user_data.get('role'))}\n"
        f"Sisa: {user_data.get('daily_remaining', 0)}/{user_data.get('daily_limit', 0)}\n\n"
        f"Reset setiap jam 00:00 WIB",
        parse_mode='Markdown'
    )

# ========== MENU: HARGA ==========
async def show_prices(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan semua harga"""
    query = update.callback_query
    await query.answer()
    
    text = "💰 *DAFTAR HARGA LEOXRAT V1*\n\n"
    
    for role, role_prices in PRICES.items():
        text += f"*{ROLE_NAMES[role]}*\n"
        for duration, price in role_prices.items():
            text += f"  • {DURATION_NAMES[duration]}: Rp {price:,}\n"
        
        text += f"  ✅ Akses LEOXRAT V1\n"
        text += f"  ✅ Free Update\n"
        if role in ['RS', 'PT']:
            text += f"  ✅ Bisa Add User ({'10' if role=='PT' else '3'}x/hari)\n"
            text += f"  ✅ Dapat Keuntungan\n"
        text += "\n"
    
    keyboard = [
        [InlineKeyboardButton("🛒 BELI", callback_data='menu_buy')],
        [InlineKeyboardButton("◀️ KEMBALI", callback_data='back_to_main')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')
    logger.info(f"User {query.from_user.id} viewed prices")

# ========== MENU: BELI ==========
async def buy_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pilih role untuk dibeli"""
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("👤 BUYER", callback_data='select_role_B')],
        [InlineKeyboardButton("🔄 RESELLER", callback_data='select_role_RS')],
        [InlineKeyboardButton("💼 PARTNERSHIP", callback_data='select_role_PT')],
        [InlineKeyboardButton("◀️ KEMBALI", callback_data='back_to_main')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "🛒 *PILIH PAKET*\n\n"
        "Silakan pilih role yang ingin dibeli:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    logger.info(f"User {query.from_user.id} entered buy menu")

# ========== PILIH ROLE ==========
async def select_role(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pilih role, tampilkan durasi"""
    query = update.callback_query
    await query.answer()
    
    role = query.data.replace('select_role_', '')
    context.user_data['selected_role'] = role
    
    keyboard = []
    for duration in PRICES[role]:
        keyboard.append([InlineKeyboardButton(
            f"{DURATION_NAMES[duration]} - Rp {PRICES[role][duration]:,}",
            callback_data=f"select_duration_{duration}"
        )])
    
    keyboard.append([InlineKeyboardButton("◀️ KEMBALI", callback_data='menu_buy')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        f"🛒 *BELI {ROLE_NAMES[role]}*\n\n"
        f"Pilih durasi:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ========== PILIH DURASI ==========
async def select_duration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pilih durasi, minta data user"""
    query = update.callback_query
    await query.answer()
    
    duration = query.data.replace('select_duration_', '')
    role = context.user_data.get('selected_role')
    
    if not role:
        await query.edit_message_text("❌ Session expired. Mulai lagi /start")
        return
    
    price = PRICES[role][duration]
    context.user_data['selected_duration'] = duration
    context.user_data['price'] = price
    
    await query.edit_message_text(
        f"📝 *FORM ORDER*\n\n"
        f"Role: {ROLE_NAMES[role]}\n"
        f"Durasi: {DURATION_NAMES[duration]}\n"
        f"Total: Rp {price:,}\n\n"
        f"Silakan kirimkan email kamu:\n"
        f"`email@example.com`\n\n"
        f"Username akan dibuat otomatis dari email.",
        parse_mode='Markdown'
    )
    
    context.user_data['awaiting'] = 'order_email'

# ========== PROSES ORDER (MENERIMA EMAIL) ==========
async def process_order_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Proses order, menerima email dari user"""
    if context.user_data.get('awaiting') != 'order_email':
        return
    
    user = update.effective_user
    email = update.message.text.strip()
    
    # Validasi email
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        await update.message.reply_text("❌ Email tidak valid! Kirim email yang benar.")
        return
    
    # Cek apakah user sudah ada
    check = check_user_exists(email)
    if check.get('exists'):
        await update.message.reply_text("❌ Email sudah terdaftar! Gunakan email lain.")
        return
    
    # Generate username dari email
    username = generate_username_from_email(email)
    
    # Simpan data
    context.user_data['order_email'] = email
    context.user_data['order_username'] = username
    
    role = context.user_data['selected_role']
    duration = context.user_data['selected_duration']
    price = context.user_data['price']
    
    logger.info(f"User {user.id} ordering: {email} ({role}) - username: {username}")
    
    # Tampilkan pilihan metode pembayaran
    keyboard = [
        [InlineKeyboardButton("💚 GOPAY", callback_data='payment_gopay')],
        [InlineKeyboardButton("💙 DANA", callback_data='payment_dana')],
        [InlineKeyboardButton("🔳 QRIS (Hubungi Owner)", callback_data='payment_qris')],
        [InlineKeyboardButton("❌ BATAL", callback_data='cancel_order')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"💳 *PILIH METODE PEMBAYARAN*\n\n"
        f"*Detail Order:*\n"
        f"Role: {ROLE_NAMES[role]}\n"
        f"Durasi: {DURATION_NAMES[duration]}\n"
        f"Total: Rp {price:,}\n"
        f"Email: `{email}`\n"
        f"Username: `{username}`\n\n"
        f"Silakan pilih metode pembayaran:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    
    context.user_data['awaiting'] = 'payment_method'

# ========== PILIH METODE PEMBAYARAN ==========
async def select_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pilih metode pembayaran"""
    query = update.callback_query
    await query.answer()
    
    payment_method = query.data.replace('payment_', '')
    context.user_data['payment_method'] = payment_method
    
    role = context.user_data['selected_role']
    duration = context.user_data['selected_duration']
    email = context.user_data['order_email']
    username = context.user_data['order_username']
    price = context.user_data['price']
    user = query.from_user
    
    if payment_method == 'gopay':
        text = (
            f"💚 *PEMBAYARAN VIA GOPAY*\n\n"
            f"*Detail Order:*\n"
            f"Role: {ROLE_NAMES[role]}\n"
            f"Durasi: {DURATION_NAMES[duration]}\n"
            f"Email: `{email}`\n"
            f"Username: `{username}`\n"
            f"Total: Rp {price:,}\n\n"
            f"*Nomor GOPAY:*\n"
            f"`{GOPAY_NUMBER}`\n\n"
            f"*Cara Pembayaran:*\n"
            f"1️⃣ Transfer ke nomor di atas\n"
            f"2️⃣ Screenshot bukti transfer\n"
            f"3️⃣ Kirim FOTO bukti ke bot ini\n\n"
            f"⏳ *Setelah transfer, KIRIM FOTO BUKTI!*"
        )
        
    elif payment_method == 'dana':
        text = (
            f"💙 *PEMBAYARAN VIA DANA*\n\n"
            f"*Detail Order:*\n"
            f"Role: {ROLE_NAMES[role]}\n"
            f"Durasi: {DURATION_NAMES[duration]}\n"
            f"Email: `{email}`\n"
            f"Username: `{username}`\n"
            f"Total: Rp {price:,}\n\n"
            f"*Nomor DANA:*\n"
            f"`{DANA_NUMBER}`\n\n"
            f"*Cara Pembayaran:*\n"
            f"1️⃣ Transfer ke nomor di atas\n"
            f"2️⃣ Screenshot bukti transfer\n"
            f"3️⃣ Kirim FOTO bukti ke bot ini\n\n"
            f"⏳ *Setelah transfer, KIRIM FOTO BUKTI!*"
        )
        
    else:  # qris
        text = (
            f"🔳 *PEMBAYARAN VIA QRIS*\n\n"
            f"*Detail Order:*\n"
            f"Role: {ROLE_NAMES[role]}\n"
            f"Durasi: {DURATION_NAMES[duration]}\n"
            f"Email: `{email}`\n"
            f"Username: `{username}`\n"
            f"Total: Rp {price:,}\n\n"
            f"*QRIS WAJIB HUBUNGI OWNER!*\n\n"
            f"Silakan chat owner untuk mendapatkan kode QRIS.\n\n"
            f"Owner akan memberikan QRIS dan mengaktifkan akun setelah transfer."
        )
        
        keyboard = [
            [InlineKeyboardButton("📞 CHAT OWNER", url=OWNER_LINK)],
            [InlineKeyboardButton("❌ BATAL", callback_data='cancel_order')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')
        
        # Simpan data pembayaran
        payment_id = generate_payment_id(user.id)
        pending_payments[payment_id] = {
            'user_id': user.id,
            'username': user.username,
            'email': email,
            'user_input_username': username,
            'role': role,
            'duration': duration,
            'price': price,
            'payment_method': payment_method,
            'status': 'pending',
            'created_at': datetime.utcnow().isoformat()
        }
        context.user_data['payment_id'] = payment_id
        return
    
    # Untuk GOPAY/DANA, minta user kirim bukti
    keyboard = [
        [InlineKeyboardButton("❌ BATAL", callback_data='cancel_order')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')
    
    # Simpan data pembayaran
    payment_id = generate_payment_id(user.id)
    pending_payments[payment_id] = {
        'user_id': user.id,
        'username': user.username,
        'email': email,
        'user_input_username': username,
        'role': role,
        'duration': duration,
        'price': price,
        'payment_method': payment_method,
        'status': 'pending',
        'created_at': datetime.utcnow().isoformat()
    }
    context.user_data['payment_id'] = payment_id
    context.user_data['awaiting'] = 'payment_proof'
    logger.info(f"Payment pending: {payment_id} - {email}")

# ========== PROSES BUKTI TRANSFER ==========
async def process_payment_proof(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Terima bukti transfer dari user"""
    if context.user_data.get('awaiting') != 'payment_proof':
        return
    
    user = update.effective_user
    payment_id = context.user_data.get('payment_id')
    
    if not payment_id or payment_id not in pending_payments:
        await update.message.reply_text("❌ Session expired. Mulai lagi /start")
        return
    
    payment = pending_payments[payment_id]
    
    # Cek apakah yang dikirim adalah foto
    if not update.message.photo:
        await update.message.reply_text("❌ Kirim dalam bentuk FOTO (screenshot bukti transfer)!")
        return
    
    # Ambil foto dengan kualitas terbaik
    photo = update.message.photo[-1]
    
    # Dapatkan estimasi verifikasi
    estimasi = get_verif_estimate()
    
    # Format waktu
    now = datetime.now()
    waktu_detail = format_datetime_detail(now)
    
    # Kirim bukti ke OWNER (DM)
    try:
        # Buat caption detail
        caption = (
            f"✅ *TRX DONE!*\n\n"
            f"👤 *User:* @{user.username or 'no username'} (ID: {user.id})\n"
            f"📧 Email: `{payment['email']}`\n"
            f"Username: `{payment['user_input_username']}`\n\n"
            f"💰 *Telah melakukan Transaksi membeli akun LEOXRAT*\n"
            f"Role: {ROLE_NAMES[payment['role']]}\n"
            f"Durasi: {DURATION_NAMES[payment['duration']]}\n"
            f"Harga: Rp {payment['price']:,}\n"
            f"Metode: {payment['payment_method'].upper()}\n\n"
            f"📅 *Tanggal:* {waktu_detail['tanggal']}\n"
            f"📆 *Hari:* {waktu_detail['hari']}\n"
            f"⏰ *Jam:* {waktu_detail['jam']}\n"
            f"⏱️ *Menit:* {waktu_detail['menit']}\n"
            f"⏲️ *Detik:* {waktu_detail['detik']}\n\n"
            f"🆔 *ID PEMBAYARAN:* `{payment_id}`\n\n"
            f"📊 *STATUS:* ⏳ PENDING\n\n"
            f"📸 *PROOF:*\n"
        )
        
        # Buat tombol untuk owner
        keyboard = [
            [
                InlineKeyboardButton("✅ /Approve", callback_data=f"approve_{payment_id}"),
                InlineKeyboardButton("❌ /Decline", callback_data=f"decline_{payment_id}")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Kirim ke OWNER
        await context.bot.send_photo(
            chat_id=OWNER_ID,
            photo=photo.file_id,
            caption=caption,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        # Update status payment
        payment['status'] = 'waiting_verification'
        payment['proof_message_id'] = update.message.message_id
        
        # Konfirmasi ke user
        await update.message.reply_text(
            f"✅ *Bukti transfer diterima!*\n\n"
            f"ID Pembayaran: `{payment_id}`\n\n"
            f"Owner akan segera memverifikasi pembayaran kamu.\n"
            f"⏳ *Estimasi waktu: {estimasi}*\n\n"
            f"*Alasan:*\n"
            f"\"Maaf, owner sedang sibuk melayani banyak orderan. "
            f"Mohon tunggu {estimasi.lower()} untuk verifikasi. "
            f"Terima kasih atas kesabaran Anda.\"\n\n"
            f"Kamu akan mendapat notifikasi setelah akun diaktivasi.",
            parse_mode='Markdown'
        )
        
        logger.info(f"Payment proof sent to owner: {payment_id} from user {user.id}")
        
    except Exception as e:
        logger.error(f"Failed to send proof to owner: {e}")
        await update.message.reply_text(
            "❌ Gagal mengirim bukti. Silakan hubungi owner langsung.",
            parse_mode='Markdown'
        )
    
    # Reset state
    context.user_data.clear()

# ========== CANCEL ORDER ==========
async def cancel_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Batalkan order"""
    query = update.callback_query
    await query.answer()
    
    context.user_data.clear()
    
    keyboard = [
        [InlineKeyboardButton("🛒 BELI LAGI", callback_data='menu_buy')],
        [InlineKeyboardButton("📞 HUBUNGI OWNER", callback_data='contact_owner')],
        [InlineKeyboardButton("◀️ KEMBALI", callback_data='back_to_main')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "❌ *Order dibatalkan.*\n\n"
        "Silakan pilih menu:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ========== MENU BANTUAN ==========
async def help_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan cara order"""
    query = update.callback_query
    await query.answer()
    
    text = (
        "📋 *CARA ORDER LEOXRAT V1*\n\n"
        "1️⃣ Pilih menu BELI PAKET\n"
        "2️⃣ Pilih role (BUYER/RS/PT)\n"
        "3️⃣ Pilih durasi\n"
        "4️⃣ Masukkan email\n"
        "5️⃣ Pilih metode pembayaran:\n"
        "   • GOPAY - Transfer ke nomor\n"
        "   • DANA - Transfer ke nomor\n"
        "   • QRIS - Hubungi owner\n"
        "6️⃣ Transfer & kirim FOTO BUKTI\n"
        "7️⃣ Tunggu verifikasi owner\n"
        "8️⃣ Akun dikirim otomatis\n\n"
        "⏳ *Estimasi verifikasi:*\n"
        "• Fast response: 2 hari atau kurang\n"
        "• Normal: 5 hari\n\n"
        "❓ Ada kendala? Klik tombol di bawah!"
    )
    
    keyboard = [
        [InlineKeyboardButton("📞 HUBUNGI OWNER", url=OWNER_LINK)],
        [InlineKeyboardButton("◀️ KEMBALI", callback_data='back_to_main')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='Markdown')

# ========== HUBUNGI OWNER ==========
async def contact_owner_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menu hubungi owner"""
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("📞 CHAT OWNER", url=OWNER_LINK)],
        [InlineKeyboardButton("👥 JOIN GROUP", url=GROUP_LINK)],
        [InlineKeyboardButton("◀️ KEMBALI", callback_data='back_to_main')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "📞 *HUBUNGI OWNER*\n\n"
        "Klik tombol di bawah untuk chat owner atau join grup:\n\n"
        "🆘 *Untuk kendala:*\n"
        "• Pembayaran gagal\n"
        "• Aktivasi akun\n"
        "• Lupa password\n"
        "• Pertanyaan lain",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ========== BACK TO MAIN ==========
async def back_to_main(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kembali ke menu utama"""
    query = update.callback_query
    await query.answer()
    
    context.user_data.clear()
    
    keyboard = [
        [InlineKeyboardButton("🛒 BELI PAKET", callback_data='menu_buy')],
        [InlineKeyboardButton("📋 CEK HARGA", callback_data='menu_prices')],
        [InlineKeyboardButton("❓ CARA ORDER", callback_data='menu_help')],
        [InlineKeyboardButton("📞 HUBUNGI OWNER", callback_data='contact_owner')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "🤖 *LEOXRAT STORE*\n\n"
        "👇 Pilih menu di bawah:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ========== HANDLER UNTUK CALLBACK DARI TOMBOL APPROVE/DECLINE ==========
async def handle_approve_decline(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle tombol approve/decline dari pesan"""
    query = update.callback_query
    await query.answer()
    
    # Cek apakah yang klik adalah OWNER
    if query.from_user.id != OWNER_ID:
        await query.answer("❌ Hanya owner yang bisa verifikasi!", show_alert=True)
        return
    
    data = query.data
    if data.startswith('approve_'):
        payment_id = data.replace('approve_', '')
        await query.message.reply_text(
            f"Untuk approve, ketik:\n`/approve {payment_id}`",
            parse_mode='Markdown'
        )
    elif data.startswith('decline_'):
        payment_id = data.replace('decline_', '')
        await query.message.reply_text(
            f"Untuk decline, ketik:\n`/decline {payment_id}`",
            parse_mode='Markdown'
        )

# ========== MAIN ==========
def main():
    """Start the bot"""
    global start_time
    start_time = datetime.now()
    
    while True:
        try:
            # Create Application
            application = Application.builder().token(BOT_TOKEN).build()

            # Command handlers
            application.add_handler(CommandHandler("start", start))
            application.add_handler(CommandHandler("help", help_command))
            application.add_handler(CommandHandler("adduser", adduser_command))
            application.add_handler(CommandHandler("deleteuser", deleteuser_command))
            application.add_handler(CommandHandler("logs", logs_command))
            application.add_handler(CommandHandler("stats", stats_command))
            application.add_handler(CommandHandler("broadcast", broadcast_command))
            application.add_handler(CommandHandler("ceksisa", ceksisa_command))
            application.add_handler(CommandHandler("approve", approve_command))
            application.add_handler(CommandHandler("decline", decline_command))
            application.add_handler(CommandHandler("AddRS", addrs_command))
            application.add_handler(CommandHandler("AddPT", addpt_command))

            # Callback query handlers
            application.add_handler(CallbackQueryHandler(show_prices, pattern='^menu_prices$'))
            application.add_handler(CallbackQueryHandler(buy_menu, pattern='^menu_buy$'))
            application.add_handler(CallbackQueryHandler(help_menu, pattern='^menu_help$'))
            application.add_handler(CallbackQueryHandler(contact_owner_handler, pattern='^contact_owner$'))
            application.add_handler(CallbackQueryHandler(back_to_main, pattern='^back_to_main$'))
            application.add_handler(CallbackQueryHandler(select_role, pattern='^select_role_'))
            application.add_handler(CallbackQueryHandler(select_duration, pattern='^select_duration_'))
            application.add_handler(CallbackQueryHandler(select_payment, pattern='^payment_'))
            application.add_handler(CallbackQueryHandler(cancel_order, pattern='^cancel_order$'))
            application.add_handler(CallbackQueryHandler(check_daily_limit, pattern='^check_daily_limit$'))
            application.add_handler(CallbackQueryHandler(admin_panel, pattern='^admin_panel$'))
            application.add_handler(CallbackQueryHandler(handle_approve_decline, pattern='^approve_'))
            application.add_handler(CallbackQueryHandler(handle_approve_decline, pattern='^decline_'))
            application.add_handler(CallbackQueryHandler(addrs_duration_handler, pattern='^addrs_duration_'))
            application.add_handler(CallbackQueryHandler(addrs_duration_handler, pattern='^addrs_cancel$'))

            # Message handler untuk order
            application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, process_order_email))
            application.add_handler(MessageHandler(filters.PHOTO, process_payment_proof))

            logger.info("🤖 Bot started!")
            logger.info(f"👑 Owner ID: {OWNER_ID}")
            logger.info(f"💚 GOPAY: {GOPAY_NUMBER}")
            logger.info(f"💙 DANA: {DANA_NUMBER}")
            logger.info(f"🔳 QRIS: Hubungi Owner")
            print("🤖 Bot started! Press Ctrl+C to stop.")
            
            # Start polling
            application.run_polling(allowed_updates=Update.ALL_TYPES)
            
        except Exception as e:
            logger.error(f"❌ Bot crashed: {e}")
            logger.info("🔄 Restarting in 10 seconds...")
            time.sleep(10)

if __name__ == '__main__':
    main()