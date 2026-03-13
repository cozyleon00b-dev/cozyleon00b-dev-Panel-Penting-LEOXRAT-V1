import requests
import json
import logging
import asyncio
import time
import os
import sys
import signal
from datetime import datetime, timedelta
import secrets
import re
import hashlib

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# ========== HANDLE SHUTDOWN ==========
def signal_handler(sig, frame):
    logger.info("🛑 Owner Bot shutting down...")
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# ========== KONFIGURASI OWNER BOT ==========
OWNER_BOT_TOKEN = "8734683933:AAHjcHfrR1BZuR2YdY7nQy7OjVdyruJEn_s"  # <-- GANTI INI!
API_BASE_URL = os.environ.get('API_BASE_URL', 'https://cozyleon00bxrat.pythonanywhere.com')
OWNER_API_KEY = "281235"  # API key untuk akses web
OWNER_PASSWORD = "281535"  # Password untuk login ke bot owner

# ========== DATA SESSION ==========
# Menyimpan user yang sudah login (berdasarkan chat_id)
authorized_chats = set()

# ========== LOGGING ==========
LOG_FILE = "owner_bot.log"
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ========== DATA SEMENTARA ==========
add_rs_data = {}
add_pt_data = {}

# ========== FUNGSI CEK AUTH ==========
def is_authorized(chat_id):
    """Cek apakah chat sudah login"""
    return chat_id in authorized_chats

# ========== FUNGSI PANGGIL API ==========
def api_get(endpoint, params=None):
    """GET request ke API"""
    try:
        if params is None:
            params = {}
        params['api_key'] = OWNER_API_KEY
        response = requests.get(f"{API_BASE_URL}{endpoint}", params=params, timeout=10)
        return response.json() if response.status_code == 200 else None
    except:
        return None

def api_post(endpoint, data):
    """POST request ke API"""
    try:
        data['api_key'] = OWNER_API_KEY
        response = requests.post(f"{API_BASE_URL}{endpoint}", json=data, timeout=10)
        return response.json() if response.status_code == 200 else None
    except:
        return None

# ========== FORMAT RUPIAH ==========
def format_rupiah(angka):
    return f"Rp {angka:,}"

# ========== COMMAND: /START ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menu utama owner bot - WAJIB LOGIN DULU"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        # Minta password
        await update.message.reply_text(
            "🔐 *LOGIN DIPERLUKAN*\n\n"
            "Bot ini hanya untuk owner. Silakan kirim password untuk mengakses.\n\n"
            "Password: 8 digit angka",
            parse_mode='Markdown'
        )
        context.user_data['awaiting_password'] = True
        return
    
    # Udah login, tampilkan menu
    await show_main_menu(update, context)

async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan menu utama"""
    text = (
        "👑 *OWNER CONTROL PANEL - LEOXRAT V1*\n\n"
        "🔹 *Command Tersedia:*\n\n"
        "📊 *STATUS & INFO*\n"
        "`/start` - Menu ini\n"
        "`/status` - Status sistem\n"
        "`/stats` - Statistik lengkap\n"
        "`/logs [n]` - Lihat log (default 20)\n\n"
        
        "💰 *MANAJEMEN PEMBAYARAN*\n"
        "`/pending` - Lihat pending payments\n"
        "`/approve <ID>` - Setujui pembayaran\n"
        "`/decline <ID>` - Tolak pembayaran\n\n"
        
        "👥 *MANAJEMEN USER*\n"
        "`/adduser <email> <username> B <duration>` - Tambah user biasa\n"
        "`/addrs <link>` - Tambah Reseller (pilih durasi via tombol)\n"
        "`/addpt <link>` - Tambah Partnership (permanent)\n"
        "`/deleteuser <email>` - Hapus user\n"
        "`/upgrade <email> <role>` - Upgrade role user (RS/PT)\n"
        "`/listusers` - Daftar semua user\n\n"
        
        "🔧 *LAINNYA*\n"
        "`/logout` - Keluar dari sesi\n"
        "`/help` - Bantuan lengkap"
    )
    
    keyboard = [
        [InlineKeyboardButton("📊 STATUS", callback_data='owner_status')],
        [InlineKeyboardButton("💰 PENDING", callback_data='owner_pending')],
        [InlineKeyboardButton("📋 LOGS", callback_data='owner_logs')],
        [InlineKeyboardButton("📈 STATISTIK", callback_data='owner_stats')],
        [InlineKeyboardButton("👥 LIST USER", callback_data='owner_listusers')],
        [InlineKeyboardButton("❌ LOGOUT", callback_data='owner_logout')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(text, reply_markup=reply_markup, parse_mode='Markdown')

# ========== HANDLE PASSWORD ==========
async def handle_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle input password dari user"""
    if not context.user_data.get('awaiting_password'):
        return
    
    chat_id = update.effective_chat.id
    password = update.message.text.strip()
    
    if password == OWNER_PASSWORD:
        authorized_chats.add(chat_id)
        context.user_data['awaiting_password'] = False
        await update.message.reply_text("✅ *Login berhasil!* Selamat datang Owner.", parse_mode='Markdown')
        await show_main_menu(update, context)
        logger.info(f"New login from chat {chat_id}")
    else:
        await update.message.reply_text("❌ *Password salah!* Coba lagi.", parse_mode='Markdown')

# ========== COMMAND: /LOGOUT ==========
async def logout_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Logout dari bot"""
    chat_id = update.effective_chat.id
    
    if chat_id in authorized_chats:
        authorized_chats.remove(chat_id)
        await update.message.reply_text("✅ *Logout berhasil!*", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ Kamu belum login.", parse_mode='Markdown')

# ========== COMMAND: /STATUS ==========
async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cek status sistem"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    try:
        # Cek web API
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        web_status = "✅ ONLINE" if response.status_code == 200 else "❌ ERROR"
        
        # Cek bot utama via API
        resp = api_get("/api/telegram/bot_status")
        bot_status = f"✅ ONLINE (uptime: {resp.get('uptime', 'N/A')})" if resp else "❌ OFFLINE"
        
        # Cek database
        resp = api_get("/api/telegram/db_status")
        db_status = "✅ ONLINE" if resp and resp.get('status') == 'ok' else "❌ ERROR"
        
    except Exception as e:
        web_status = "❌ ERROR"
        bot_status = "❌ ERROR"
        db_status = "❌ ERROR"
    
    text = (
        f"📊 *STATUS SISTEM*\n\n"
        f"🌐 *Web API:* {web_status}\n"
        f"🤖 *Bot Utama:* {bot_status}\n"
        f"💾 *Database:* {db_status}\n"
        f"👑 *Owner Bot:* ✅ ONLINE\n\n"
        f"🕒 *Waktu:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    await update.message.reply_text(text, parse_mode='Markdown')

# ========== COMMAND: /STATS ==========
async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lihat statistik lengkap"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    data = api_get("/api/telegram/stats")
    
    if data:
        text = (
            f"📊 *STATISTIK LENGKAP*\n\n"
            f"👥 *Total Users:* {data.get('total_users', '?')}\n"
            f"📱 *Total Devices:* {data.get('total_devices', '?')}\n\n"
            f"💰 *Transaksi:*\n"
            f"• Pending: {data.get('pending_count', 0)}\n"
            f"• Completed: {data.get('completed_count', 0)}\n\n"
            f"👑 *Owner:* @{data.get('owner_username', 'Unknown')}\n"
            f"⏱️ *Uptime:* {data.get('uptime', 'N/A')}"
        )
    else:
        text = "❌ Gagal mengambil statistik"
    
    await update.message.reply_text(text, parse_mode='Markdown')

# ========== COMMAND: /LOGS ==========
async def logs_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lihat log"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    # Ambil jumlah baris
    args = context.args
    lines = 20
    if args and args[0].isdigit():
        lines = min(int(args[0]), 100)
    
    data = api_get("/api/telegram/logs", {'lines': lines})
    
    if data and data.get('logs'):
        logs = data['logs']
        text = f"📋 *{len(logs)} Log Terakhir*\n\n"
        for log in logs:
            log = log.strip()
            if len(log) > 100:
                log = log[:100] + "..."
            text += f"`{log}`\n"
        
        if len(text) > 4000:
            text = text[:4000] + "...\n*(dipotong)*"
        
        await update.message.reply_text(text, parse_mode='Markdown')
    else:
        await update.message.reply_text("📝 *Log kosong*", parse_mode='Markdown')

# ========== COMMAND: /PENDING ==========
async def pending_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lihat pending payments"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    data = api_get("/api/telegram/pending_payments")
    
    if data and data.get('payments'):
        payments = data['payments']
        text = f"💰 *PENDING PAYMENTS ({len(payments)})*\n\n"
        
        for p in payments[:10]:
            waktu = datetime.fromisoformat(p['created_at']).strftime('%d/%m %H:%M')
            text += (
                f"🆔 `{p['id'][:16]}...`\n"
                f"👤 User: @{p['username'] or 'no username'}\n"
                f"📧 {p['email']}\n"
                f"💰 {format_rupiah(p['price'])}\n"
                f"⏰ {waktu}\n"
                f"━━━━━━━━━━\n\n"
            )
        
        if len(payments) > 10:
            text += f"... dan {len(payments)-10} lainnya\n"
        
        text += "\nGunakan:\n`/approve <ID>`\n`/decline <ID>`"
        
        await update.message.reply_text(text, parse_mode='Markdown')
    else:
        await update.message.reply_text("✅ *Tidak ada pending payment*", parse_mode='Markdown')

# ========== COMMAND: /APPROVE ==========
async def approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Setujui pembayaran"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format:* `/approve <ID_PEMBAYARAN>`",
            parse_mode='Markdown'
        )
        return
    
    payment_id = args[0]
    
    # Panggil API approve
    result = api_post("/api/telegram/approve_payment", {'payment_id': payment_id})
    
    if result and result.get('status') == 'success':
        await update.message.reply_text(
            f"✅ *Pembayaran disetujui!*\n\n"
            f"ID: `{payment_id}`\n"
            f"Email: {result.get('email')}\n"
            f"Password: `{result.get('password')}`",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            f"❌ *Gagal:* {result.get('message', 'Unknown error')}",
            parse_mode='Markdown'
        )

# ========== COMMAND: /DECLINE ==========
async def decline_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tolak pembayaran"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format:* `/decline <ID_PEMBAYARAN>`",
            parse_mode='Markdown'
        )
        return
    
    payment_id = args[0]
    
    result = api_post("/api/telegram/decline_payment", {'payment_id': payment_id})
    
    if result and result.get('status') == 'success':
        await update.message.reply_text(
            f"✅ *Pembayaran ditolak!*\n\nID: `{payment_id}`",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            f"❌ *Gagal:* {result.get('message', 'Unknown error')}",
            parse_mode='Markdown'
        )

# ========== COMMAND: /ADDUSER ==========
async def adduser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tambah user biasa (BUYER)"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    args = context.args
    if len(args) < 4:
        await update.message.reply_text(
            "❌ *Format:* `/adduser <email> <username> B <duration>`\n\n"
            "*Duration:* month1, month2, year, permanent",
            parse_mode='Markdown'
        )
        return
    
    email = args[0]
    username = args[1]
    role = args[2].upper()
    duration = args[3]
    
    if role != 'B':
        await update.message.reply_text("❌ Role harus B (BUYER)")
        return
    
    # Validasi email
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        await update.message.reply_text("❌ Email tidak valid!")
        return
    
    # Panggil API add user
    result = api_post("/api/telegram/add_user", {
        'email': email,
        'username': username,
        'role': role,
        'duration': duration
    })
    
    if result and result.get('status') == 'success':
        await update.message.reply_text(
            f"✅ *BUYER BERHASIL DITAMBAH!*\n\n"
            f"📧 Email: `{email}`\n"
            f"👤 Username: `{username}`\n"
            f"🔑 Password: `{result.get('password')}`",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            f"❌ *Gagal:* {result.get('message', 'Unknown error')}",
            parse_mode='Markdown'
        )

# ========== COMMAND: /ADDRS ==========
async def addrs_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tambah Reseller (pilih durasi via tombol)"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format:* `/addrs <link_telegram>`\n\n"
            "*Contoh:*\n"
            "`/addrs @username`\n"
            "`/addrs https://t.me/username`",
            parse_mode='Markdown'
        )
        return
    
    telegram_link = args[0]
    
    # Extract username
    username = telegram_link.strip()
    if 't.me/' in username:
        username = username.split('t.me/')[-1].split('/')[0]
    elif username.startswith('@'):
        username = username[1:]
    
    # Simpan data sementara
    add_rs_data[chat_id] = {
        'telegram_username': username,
        'telegram_link': telegram_link
    }
    
    # Tombol pilihan durasi
    keyboard = [
        [InlineKeyboardButton("1 Bulan - Rp 40.000", callback_data='addrs_month1')],
        [InlineKeyboardButton("2 Bulan - Rp 45.000", callback_data='addrs_month2')],
        [InlineKeyboardButton("1 Tahun - Rp 50.000", callback_data='addrs_year')],
        [InlineKeyboardButton("Permanent - Rp 55.000", callback_data='addrs_permanent')],
        [InlineKeyboardButton("❌ BATAL", callback_data='addrs_cancel')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"🔄 *TAMBAH RESELLER*\n\n"
        f"Username: @{username}\n"
        f"Link: {telegram_link}\n\n"
        f"Pilih durasi:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

# ========== HANDLE ADDRS DURATION ==========
async def addrs_duration_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle pilihan durasi untuk AddRS"""
    query = update.callback_query
    await query.answer()
    
    chat_id = query.from_user.id
    
    if not is_authorized(chat_id):
        await query.edit_message_text("❌ Session expired. Login ulang.")
        return
    
    if chat_id not in add_rs_data:
        await query.edit_message_text("❌ Session expired. Mulai lagi /addrs")
        return
    
    data = add_rs_data[chat_id]
    
    if query.data == 'addrs_cancel':
        del add_rs_data[chat_id]
        await query.edit_message_text("❌ *Dibatalkan.*", parse_mode='Markdown')
        return
    
    # Map durasi
    duration_map = {
        'addrs_month1': 'month1',
        'addrs_month2': 'month2',
        'addrs_year': 'year',
        'addrs_permanent': 'permanent'
    }
    duration = duration_map.get(query.data, 'month1')
    
    # Buat akun
    email = f"{data['telegram_username']}@telegram.user"
    clean_username = data['telegram_username'][:20]
    clean_username = re.sub(r'[^a-zA-Z0-9_]', '', clean_username)
    if len(clean_username) < 3:
        clean_username = f"user{secrets.token_hex(2)}"
    
    result = api_post("/api/telegram/add_user", {
        'email': email,
        'username': clean_username,
        'role': 'RS',
        'duration': duration
    })
    
    if result and result.get('status') == 'success':
        await query.edit_message_text(
            f"✅ *RESELLER BERHASIL DITAMBAH!*\n\n"
            f"📧 Email: `{email}`\n"
            f"👤 Username: `{clean_username}`\n"
            f"🔑 Password: `{result.get('password')}`\n"
            f"🎭 Role: RESELLER\n"
            f"⏰ Durasi: {duration}",
            parse_mode='Markdown'
        )
    else:
        await query.edit_message_text(
            f"❌ *Gagal:* {result.get('message', 'Unknown error')}",
            parse_mode='Markdown'
        )
    
    del add_rs_data[chat_id]

# ========== COMMAND: /ADDPT ==========
async def addpt_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tambah Partnership (langsung permanent)"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format:* `/addpt <link_telegram>`",
            parse_mode='Markdown'
        )
        return
    
    telegram_link = args[0]
    
    # Extract username
    username = telegram_link.strip()
    if 't.me/' in username:
        username = username.split('t.me/')[-1].split('/')[0]
    elif username.startswith('@'):
        username = username[1:]
    
    # Buat akun
    email = f"{username}@telegram.user"
    clean_username = username[:20]
    clean_username = re.sub(r'[^a-zA-Z0-9_]', '', clean_username)
    if len(clean_username) < 3:
        clean_username = f"user{secrets.token_hex(2)}"
    
    result = api_post("/api/telegram/add_user", {
        'email': email,
        'username': clean_username,
        'role': 'PT',
        'duration': 'permanent'
    })
    
    if result and result.get('status') == 'success':
        await update.message.reply_text(
            f"✅ *PARTNERSHIP BERHASIL DITAMBAH!*\n\n"
            f"📧 Email: `{email}`\n"
            f"👤 Username: `{clean_username}`\n"
            f"🔑 Password: `{result.get('password')}`\n"
            f"🎭 Role: PARTNERSHIP\n"
            f"⏰ Durasi: Permanent",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            f"❌ *Gagal:* {result.get('message', 'Unknown error')}",
            parse_mode='Markdown'
        )

# ========== COMMAND: /DELETEUSER ==========
async def deleteuser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Hapus user"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    args = context.args
    if len(args) < 1:
        await update.message.reply_text(
            "❌ *Format:* `/deleteuser <email>`",
            parse_mode='Markdown'
        )
        return
    
    email = args[0]
    
    result = api_post("/api/telegram/delete_user", {'email': email})
    
    if result and result.get('status') == 'success':
        await update.message.reply_text(f"✅ *User {email} berhasil dihapus*", parse_mode='Markdown')
    else:
        await update.message.reply_text(
            f"❌ *Gagal:* {result.get('message', 'Unknown error')}",
            parse_mode='Markdown'
        )

# ========== COMMAND: /UPGRADE ==========
async def upgrade_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Upgrade role user"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    args = context.args
    if len(args) < 2:
        await update.message.reply_text(
            "❌ *Format:* `/upgrade <email> <role>`\n\n"
            "Role: RS atau PT",
            parse_mode='Markdown'
        )
        return
    
    email = args[0]
    new_role = args[1].upper()
    
    if new_role not in ['RS', 'PT']:
        await update.message.reply_text("❌ Role harus RS atau PT")
        return
    
    result = api_post("/api/telegram/upgrade_user", {
        'email': email,
        'role': new_role
    })
    
    if result and result.get('status') == 'success':
        await update.message.reply_text(
            f"✅ *User {email} diupgrade ke {new_role}*",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            f"❌ *Gagal:* {result.get('message', 'Unknown error')}",
            parse_mode='Markdown'
        )

# ========== COMMAND: /LISTUSERS ==========
async def listusers_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Daftar semua user"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    data = api_get("/api/telegram/list_users")
    
    if data and data.get('users'):
        users = data['users']
        text = f"👥 *DAFTAR USER ({len(users)})*\n\n"
        
        for u in users[:20]:
            text += (
                f"• {u['email']}\n"
                f"  Role: {u['role']} | Devices: {u['devices']}\n"
                f"  Exp: {u['expired']}\n\n"
            )
        
        if len(users) > 20:
            text += f"... dan {len(users)-20} lainnya\n"
        
        if len(text) > 4000:
            text = text[:4000] + "...\n*(dipotong)*"
        
        await update.message.reply_text(text, parse_mode='Markdown')
    else:
        await update.message.reply_text("📝 *Tidak ada user*", parse_mode='Markdown')

# ========== CALLBACK HANDLER ==========
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle semua tombol"""
    query = update.callback_query
    await query.answer()
    
    chat_id = query.from_user.id
    
    if not is_authorized(chat_id):
        await query.edit_message_text("❌ Session expired. Login ulang.")
        return
    
    if query.data == 'owner_status':
        # Simulasi status (ambil dari API)
        await query.edit_message_text("📊 *Status:* Sistem berjalan normal", parse_mode='Markdown')
    
    elif query.data == 'owner_pending':
        data = api_get("/api/telegram/pending_payments")
        if data and data.get('payments'):
            text = f"💰 *Pending: {len(data['payments'])}*"
        else:
            text = "💰 *Tidak ada pending*"
        await query.edit_message_text(text, parse_mode='Markdown')
    
    elif query.data == 'owner_logs':
        await query.edit_message_text("📋 Gunakan `/logs 20` untuk melihat log", parse_mode='Markdown')
    
    elif query.data == 'owner_stats':
        data = api_get("/api/telegram/stats")
        if data:
            text = (
                f"📈 *Statistik*\n\n"
                f"Users: {data.get('total_users', '?')}\n"
                f"Devices: {data.get('total_devices', '?')}"
            )
        else:
            text = "❌ Gagal mengambil statistik"
        await query.edit_message_text(text, parse_mode='Markdown')
    
    elif query.data == 'owner_listusers':
        data = api_get("/api/telegram/list_users")
        count = len(data.get('users', [])) if data else 0
        await query.edit_message_text(f"👥 *Total User: {count}*", parse_mode='Markdown')
    
    elif query.data == 'owner_logout':
        authorized_chats.discard(chat_id)
        await query.edit_message_text("✅ *Logout berhasil!*", parse_mode='Markdown')

# ========== COMMAND: /HELP ==========
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Bantuan lengkap"""
    chat_id = update.effective_chat.id
    
    if not is_authorized(chat_id):
        await update.message.reply_text("❌ Kamu belum login! Ketik /start")
        return
    
    text = (
        "📚 *BANTUAN LENGKAP - OWNER BOT*\n\n"
        "*🔐 LOGIN*\n"
        "Ketik `/start` lalu masukkan password: `281535`\n\n"
        
        "*📊 STATUS & INFO*\n"
        "`/status` - Status sistem\n"
        "`/stats` - Statistik lengkap\n"
        "`/logs 50` - Lihat 50 log terakhir\n\n"
        
        "*💰 MANAJEMEN PEMBAYARAN*\n"
        "`/pending` - Lihat pending payments\n"
        "`/approve TRX-xxx` - Setujui payment\n"
        "`/decline TRX-xxx` - Tolak payment\n\n"
        
        "*👥 MANAJEMEN USER*\n"
        "`/adduser email username B month1` - Tambah buyer\n"
        "`/addrs @username` - Tambah reseller (pilih durasi via tombol)\n"
        "`/addpt @username` - Tambah partnership (permanent)\n"
        "`/deleteuser email` - Hapus user\n"
        "`/upgrade email RS` - Upgrade ke reseller\n"
        "`/listusers` - Daftar semua user\n\n"
        
        "*🔧 LAINNYA*\n"
        "`/logout` - Keluar dari sesi\n"
        "`/help` - Bantuan ini"
    )
    
    await update.message.reply_text(text, parse_mode='Markdown')

# ========== MAIN ==========
def main():
    """Start the owner bot"""
    while True:
        try:
            application = Application.builder().token(OWNER_BOT_TOKEN).build()

            # Command handlers
            application.add_handler(CommandHandler("start", start))
            application.add_handler(CommandHandler("help", help_command))
            application.add_handler(CommandHandler("status", status_command))
            application.add_handler(CommandHandler("stats", stats_command))
            application.add_handler(CommandHandler("logs", logs_command))
            application.add_handler(CommandHandler("pending", pending_command))
            application.add_handler(CommandHandler("approve", approve_command))
            application.add_handler(CommandHandler("decline", decline_command))
            application.add_handler(CommandHandler("adduser", adduser_command))
            application.add_handler(CommandHandler("addrs", addrs_command))
            application.add_handler(CommandHandler("addpt", addpt_command))
            application.add_handler(CommandHandler("deleteuser", deleteuser_command))
            application.add_handler(CommandHandler("upgrade", upgrade_command))
            application.add_handler(CommandHandler("listusers", listusers_command))
            application.add_handler(CommandHandler("logout", logout_command))

            # Callback handlers
            application.add_handler(CallbackQueryHandler(addrs_duration_handler, pattern='^addrs_'))
            application.add_handler(CallbackQueryHandler(button_callback, pattern='^owner_'))

            # Message handler untuk password
            application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_password))

            logger.info("🤖 Owner Bot started! Password: 281535")
            print("🤖 Owner Bot started! Press Ctrl+C to stop.")
            
            application.run_polling(allowed_updates=Update.ALL_TYPES)
            
        except Exception as e:
            logger.error(f"❌ Bot crashed: {e}")
            time.sleep(10)

if __name__ == '__main__':
    main()