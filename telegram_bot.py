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
BOT_TOKEN = "8507698352:AAFjmgU-adIqpZGKdppqOoJ-rqc1Cbbo4H0"
API_BASE_URL = os.environ.get('API_BASE_URL', 'http://localhost:5000')
OWNER_API_KEY = "281235"
OWNER_USERNAME = "@Cozy_Store_official"
OWNER_LINK = "https://t.me/Cozy_Store_official"
GROUP_LINK = "https://t.me/CozystoreID"

# ========== NOMOR PEMBAYARAN ==========
GOPAY_NUMBER = "082132405651"
DANA_NUMBER = "082132405651"

# ========== OWNER ID (DM) ==========
OWNER_ID = 8507698352  # ID TELEGRAM LU (dari @userinfobot)

# ========== KONFIGURASI JADWAL VERIFIKASI ==========
VERIF_TIME_NORMAL = "5 HARI"
VERIF_TIME_FAST = "2 HARI ATAU KURANG"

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

# ========== FUNGSI GET ESTIMASI VERIFIKASI ==========
def get_verif_estimate():
    """Random pilih estimasi waktu (kadang fast, kadang normal)"""
    # 30% fast response, 70% normal
    if random.random() < 0.3:
        return VERIF_TIME_FAST
    else:
        return VERIF_TIME_NORMAL

# ========== FUNGSI DATABASE KE LEOXRAT ==========
def add_user_to_leoxrat(email, username, role, duration, password=None):
    """Tambah user ke database LEOXRAT via API"""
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

def check_user_exists(email):
    """Cek apakah user sudah ada di database"""
    try:
        response = requests.get(f"{API_BASE_URL}/api/telegram/check_user", 
                               params={'email': email, 'api_key': OWNER_API_KEY},
                               timeout=5)
        return response.json()
    except:
        return {'exists': False}

def generate_username_from_email(email):
    """Generate username dari email (ambil sebelum @)"""
    username = email.split('@')[0]
    username = re.sub(r'[^a-zA-Z0-9_]', '', username)
    if len(username) > 20:
        username = username[:20]
    if len(username) < 3:
        username = f"user{secrets.token_hex(2)}"
    return username

# ========== COMMAND: /START ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Welcome message + menu utama"""
    user = update.effective_user
    logger.info(f"User @{user.username or user.id} started bot")
    
    welcome_text = (
        f"🌟 *SELAMAT DATANG DI LEOXRAT STORE* 🌟\n\n"
        f"Halo {user.first_name}! 👋\n\n"
        f"🔥 *LEOXRAT V1* adalah panel kontrol real attack dengan fitur lengkap:\n"
        f"✅ Unlimited Devices\n"
        f"✅ 20+ Real Attack Methods\n"
        f"✅ Anti DDoS Protection\n"
        f"✅ Free Update Selamanya\n\n"
        f"👇 *Klik tombol di bawah untuk memulai!*"
    )
    
    keyboard = [
        [InlineKeyboardButton("🛒 BELI PAKET", callback_data='menu_buy')],
        [InlineKeyboardButton("📋 CEK HARGA", callback_data='menu_prices')],
        [InlineKeyboardButton("❓ CARA ORDER", callback_data='menu_help')],
        [InlineKeyboardButton("📞 HUBUNGI OWNER", callback_data='contact_owner')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')

# ========== COMMAND: /HELP ==========
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan bantuan"""
    help_text = (
        "📋 *DAFTAR COMMAND*\n\n"
        "`/start` - Mulai bot\n"
        "`/help` - Tampilkan bantuan ini\n\n"
        "❓ Ada kendala? Hubungi owner."
    )
    
    keyboard = [[InlineKeyboardButton("📞 HUBUNGI OWNER", url=OWNER_LINK)]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(help_text, reply_markup=reply_markup, parse_mode='Markdown')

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
        payment_id = f"{user.id}_{datetime.utcnow().timestamp()}"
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
    payment_id = f"{user.id}_{datetime.utcnow().timestamp()}"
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
    
    # Konfirmasi ke user
    await update.message.reply_text(
        f"⏳ *Bukti sedang dikirim ke owner...*",
        parse_mode='Markdown'
    )
    
    # Kirim bukti ke OWNER (DM)
    try:
        # Buat tombol untuk owner
        keyboard = [
            [
                InlineKeyboardButton("✅ VERIFIKASI", callback_data=f"verify_{payment_id}"),
                InlineKeyboardButton("❌ TOLAK", callback_data=f"reject_{payment_id}")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Caption untuk owner
        caption = (
            f"💰 *VERIFIKASI PEMBAYARAN*\n\n"
            f"User: @{user.username or 'no username'} (ID: {user.id})\n"
            f"Email: `{payment['email']}`\n"
            f"Username: `{payment['user_input_username']}`\n"
            f"Role: {ROLE_NAMES[payment['role']]}\n"
            f"Durasi: {DURATION_NAMES[payment['duration']]}\n"
            f"Harga: Rp {payment['price']:,}\n"
            f"Metode: {payment['payment_method'].upper()}\n\n"
            f"⬇️ *Bukti Transfer ada di bawah* ⬇️"
        )
        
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
        
        # Konfirmasi ke user DENGAN ESTIMASI WAKTU
        await update.message.reply_text(
            f"✅ *Bukti transfer diterima!*\n\n"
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

# ========== OWNER VERIFIKASI ==========
async def owner_verify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner memverifikasi pembayaran"""
    query = update.callback_query
    await query.answer()
    
    # Cek apakah yang klik adalah OWNER
    if query.from_user.id != OWNER_ID:
        await query.answer("❌ Hanya owner yang bisa verifikasi!", show_alert=True)
        return
    
    payment_id = query.data.replace('verify_', '')
    
    if payment_id not in pending_payments:
        await query.edit_message_caption(
            caption="❌ Data pembayaran tidak ditemukan!",
            parse_mode='Markdown'
        )
        return
    
    payment = pending_payments[payment_id]
    
    # Generate password random
    password = secrets.token_hex(6)
    
    # Add user ke LEOXRAT
    result = add_user_to_leoxrat(
        payment['email'], 
        payment['user_input_username'], 
        payment['role'], 
        payment['duration'], 
        password
    )
    
    if result.get('status') == 'success':
        # Update caption di pesan owner
        await query.edit_message_caption(
            caption=query.message.caption + "\n\n✅ *SUDAH DIVERIFIKASI OLEH OWNER*",
            parse_mode='Markdown'
        )
        
        # Kirim detail login ke user
        try:
            user_message = (
                f"✅ *PEMBAYARAN DIVERIFIKASI!*\n\n"
                f"*Akun LEOXRAT V1 telah diaktivasi!*\n\n"
                f"📧 Email: `{payment['email']}`\n"
                f"👤 Username: `{payment['user_input_username']}`\n"
                f"🔑 Password: `{password}`\n"
                f"🎭 Role: {ROLE_NAMES[payment['role']]}\n"
                f"⏰ Durasi: {DURATION_NAMES[payment['duration']]}\n\n"
                f"🌐 *Login di:* {API_BASE_URL}\n\n"
                f"⚠️ *Simpan data ini baik-baik!*\n\n"
                f"Terima kasih telah membeli LEOXRAT V1! 🚀"
            )
            
            await context.bot.send_message(
                payment['user_id'],
                user_message,
                parse_mode='Markdown'
            )
            logger.info(f"Account activated for {payment['email']} by owner")
            
            # Update status payment
            payment['status'] = 'completed'
            payment['activated_by'] = query.from_user.id
            payment['activated_at'] = datetime.utcnow().isoformat()
            
        except Exception as e:
            logger.error(f"Failed to notify user: {e}")
        
    else:
        await query.edit_message_caption(
            caption=query.message.caption + f"\n\n❌ *GAGAL: {result.get('message', 'Unknown error')}*",
            parse_mode='Markdown'
        )

# ========== OWNER TOLAK ==========
async def owner_reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner menolak pembayaran"""
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != OWNER_ID:
        await query.answer("❌ Hanya owner yang bisa menolak!", show_alert=True)
        return
    
    payment_id = query.data.replace('reject_', '')
    
    if payment_id not in pending_payments:
        await query.edit_message_caption(
            caption="❌ Data pembayaran tidak ditemukan!",
            parse_mode='Markdown'
        )
        return
    
    payment = pending_payments[payment_id]
    
    # Update caption di pesan owner
    await query.edit_message_caption(
        caption=query.message.caption + "\n\n❌ *DITOLAK OLEH OWNER*",
        parse_mode='Markdown'
    )
    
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
    logger.info(f"Payment rejected: {payment_id} by owner")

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
            application.add_handler(CallbackQueryHandler(owner_verify, pattern='^verify_'))
            application.add_handler(CallbackQueryHandler(owner_reject, pattern='^reject_'))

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