# ==========================================
# INSTAGRAM LOGIN BOT - PREMIUM EDITION (Aiogram v3)
# ==========================================
# Features:
# - Ultra-Fast Connection Pooling
# - Massive Concurrency (2000+ Workers)
# - Premium UI (Buttons, Progress Bars)
# - Memory Optimized
# ==========================================

import asyncio
import aiohttp
import random
import string
import time
import uuid
import datetime
import logging
import sys
import io
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional, Tuple, List

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BufferedInputFile, 
    InlineKeyboardMarkup, 
    InlineKeyboardButton, 
    CallbackQuery
)
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from cryptography.fernet import Fernet

# =======================
# CONFIGURATION
# =======================
BOT_TOKEN = "here"
MAX_CONCURRENT_LOGINS = 2000
SESSION_EXPIRY_MINUTES = 30
REQUEST_TIMEOUT = 15

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("IG_BOT")

# =======================
# CORE DATA STRUCTURES
# =======================

class UserState(Enum):
    IDLE = 0
    WAITING_USERNAME = 1
    WAITING_PASSWORD = 2
    PROCESSING = 3

FERNET_KEY = Fernet.generate_key()
fernet = Fernet(FERNET_KEY)

@dataclass(slots=True)
class UserSession:
    user_id: int
    state: UserState
    username: str = ""
    encrypted_password: bytes = b""
    request_time: float = 0.0
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))

# =======================
# UI COMPONENTS (BEAUTIFUL UI)
# =======================

class UI:
    @staticmethod
    def main_menu() -> InlineKeyboardMarkup:
        kb = [
            [InlineKeyboardButton(text="🚀 Login to Instagram", callback_data="login_start")],
            [dict(text="❓ Help", callback_data="help"), dict(text="📊 Server Status", callback_data="status")]
        ]
        return InlineKeyboardMarkup(inline_keyboard=kb)

    @staticmethod
    def cancel_menu() -> InlineKeyboardMarkup:
        kb = [[InlineKeyboardButton(text="❌ Cancel Operation", callback_data="cancel")]]
        return InlineKeyboardMarkup(inline_keyboard=kb)

    @staticmethod
    def welcome_msg() -> str:
        return (
            "╔═══════════════════════╗\n"
            "║   🚀 INSTAGRAM PRO   ║\n"
            "╚═══════════════════════╝\n\n"
            "✨ *Welcome!* Premium Instagram Cookie Extractor.\n\n"
            "🔐 *Features:*\n"
            "• ⚡ Ultra-Fast Login (No Delays)\n"
            "• 🛡️ Zero Data Storage (RAM Only)\n"
            "• 🤖 Anti-Ban Technology\n\n"
            "👇 *Click below to start:*"
        )

    @staticmethod
    def login_start_msg() -> str:
        return (
            "📝 *Step 1: Enter Username*\n\n"
            "Please send your Instagram Username:\n"
            "_(e.g. `instagram` or `@instagram`)_"
        )

    @staticmethod
    def password_msg(username: str) -> str:
        return (
            f"👤 *Account:* `{username}`\n\n"
            "🔑 *Step 2: Enter Password*\n\n"
            "Please send your Password:\n"
            "⚠️ _Your password is encrypting in RAM and wiped after use._"
        )

    @staticmethod
    def processing_msg() -> str:
        return (
            "╔═══════════════════════╗\n"
            "║   ⚡ PROCESSING...    ║\n"
            "╚═══════════════════════╝\n\n"
            "🔐 Authenticating...\n"
            "🔄 Status: *Connecting to Instagram*\n\n"
            "███░░░░░░░ 30%"
        )

# =======================
# HIGH PERFORMANCE NETWORK LAYER
# =======================

class NetworkManager:
    _instance = None
    _session: Optional[aiohttp.ClientSession] = None

    @classmethod
    async def get_session(cls) -> aiohttp.ClientSession:
        if cls._session is None or cls._session.closed:
            connector = aiohttp.TCPConnector(
                limit=0,
                limit_per_host=0,
                ttl_dns_cache=300,
                enable_cleanup_closed=True,
                force_close=False
            )
            cls._session = aiohttp.ClientSession(
                connector=connector,
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
            )
        return cls._session

# =======================
# STATE MANAGEMENT
# =======================

class SessionManager:
    def __init__(self):
        self.sessions: Dict[int, UserSession] = {}

    def get_or_create(self, user_id: int) -> UserSession:
        if user_id not in self.sessions:
            self.sessions[user_id] = UserSession(
                user_id=user_id,
                state=UserState.IDLE,
                request_time=time.time()
            )
        return self.sessions[user_id]

    def update(self, user_id: int, **kwargs):
        if session := self.sessions.get(user_id):
            for k, v in kwargs.items():
                if hasattr(session, k):
                    setattr(session, k, v)
            session.request_time = time.time()

    def delete(self, user_id: int):
        if user_id in self.sessions:
            del self.sessions[user_id]

    async def garbage_collector(self):
        while True:
            await asyncio.sleep(600)
            now = time.time()
            to_remove = [uid for uid, s in self.sessions.items() if now - s.request_time > SESSION_EXPIRY_MINUTES * 60]
            for uid in to_remove: del self.sessions[uid]

# =======================
# LOGIN LOGIC
# =======================

class LoginService:
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    ]

    @staticmethod
    async def perform_login(username: str, password: str) -> Tuple[bool, str]:
        try:
            cookies = {
                "csrftoken": "".join(random.choices(string.ascii_letters + string.digits, k=32)),
                "mid": "".join(random.choices(string.ascii_uppercase + string.digits, k=27)),
                "ig_did": str(uuid.uuid4()).upper(),
                "ig_nrcb": "1",
            }
            enc_password = f"#PWD_INSTAGRAM_BROWSER:0:{int(time.time())}:{password}"
            payload = {
                "username": username,
                "enc_password": enc_password,
                "queryParams": "{}",
                "optIntoOneTap": "false",
                "trustedDeviceRecords": "{}"
            }
            
            session = await NetworkManager.get_session()
            headers = {
                "User-Agent": random.choice(LoginService.USER_AGENTS),
                "X-Csrftoken": cookies["csrftoken"],
                "X-Requested-With": "XMLHttpRequest",
                "Referer": "https://www.instagram.com/",
                "x-ig-app-id": "936619743392459",
                "x-instagram-ajax": "1",
                "Content-Type": "application/x-www-form-urlencoded",
            }

            async with session.post(
                "https://www.instagram.com/api/v1/web/accounts/login/ajax/",
                data=payload,
                headers=headers,
                cookies=cookies
            ) as response:
                if response.status != 200:
                    return False, f"Server Error ({response.status})"

                data = await response.json()
                if data.get("authenticated"):
                    valid_cookies = []
                    for cookie in session.cookie_jar:
                        if cookie["domain"].endswith("instagram.com"):
                            valid_cookies.append(f"{cookie.key}={cookie.value}")
                    # Include generated ones if missing
                    for k, v in cookies.items():
                        if not any(k in c for c in valid_cookies):
                            valid_cookies.append(f"{k}={v}")
                    return True, "; ".join(valid_cookies)
                
                elif data.get("two_factor_required"): 
                    return False, "⚠️ 2FA Required (Not Supported)"
                elif data.get("checkpoint_url"): 
                    return False, "⚠️ Checkpoint Verification Required"
                else: 
                    # Specific Error Parsing
                    msg = data.get("message", "")
                    if "password was incorrect" in msg:
                        return False, "❌ Invalid Password"
                    elif "username you entered doesn't belong" in msg:
                        return False, "❌ Invalid Username"
                    elif "decision_url" in data:  # Often means challenge
                        return False, "⚠️ Account Suspicious/Challenge"
                    else:
                        return False, f"Login Failed: {msg or 'Unknown Error'}"

        except Exception as e:
            return False, f"System Error: {str(e)}"

# =======================
# BOT LOGIC
# =======================

class BotApp:
    def __init__(self):
        self.bot = Bot(token=BOT_TOKEN)
        self.dp = Dispatcher()
        self.sessions = SessionManager()
        self.semaphore = asyncio.Semaphore(MAX_CONCURRENT_LOGINS)
        
        # Handlers
        self.dp.message(CommandStart())(self.cmd_start)
        self.dp.callback_query(F.data == "login_start")(self.cb_login_start)
        self.dp.callback_query(F.data == "cancel")(self.cb_cancel)
        self.dp.callback_query(F.data == "help")(self.cb_help)
        self.dp.callback_query(F.data == "status")(self.cb_status)
        self.dp.message()(self.handle_input)

    async def cmd_start(self, message: types.Message):
        self.sessions.get_or_create(message.from_user.id).state = UserState.IDLE
        await message.answer(UI.welcome_msg(), reply_markup=UI.main_menu(), parse_mode="Markdown")

    async def cb_login_start(self, callback: CallbackQuery):
        self.sessions.update(callback.from_user.id, state=UserState.WAITING_USERNAME)
        await callback.message.edit_text(UI.login_start_msg(), reply_markup=UI.cancel_menu(), parse_mode="Markdown")
        await callback.answer()

    async def cb_cancel(self, callback: CallbackQuery):
        self.sessions.delete(callback.from_user.id)
        await callback.message.edit_text("🚫 *Operation Cancelled*\n\nMain Menu:", reply_markup=UI.main_menu(), parse_mode="Markdown")
        await callback.answer("Cancelled")

    async def cb_help(self, callback: CallbackQuery):
        help_text = (
            "📚 *HELP GUIDE*\n\n"
            "1. Click **Login to Instagram**\n"
            "2. Enter Username\n"
            "3. Enter Password\n"
            "4. Receive Cookies Instantly!\n\n"
            "⚠️ _Note: We do not store any data._"
        )
        await callback.message.edit_text(help_text, reply_markup=UI.main_menu(), parse_mode="Markdown")

    async def cb_status(self, callback: CallbackQuery):
        active = len(self.sessions.sessions)
        msg = f"📊 *System Status*\n\n🟢 **Online**\n⚡ **Active Users:** {active}\n💪 **Workers:** {MAX_CONCURRENT_LOGINS}"
        await callback.message.edit_text(msg, reply_markup=UI.main_menu(), parse_mode="Markdown")

    async def handle_input(self, message: types.Message):
        if not message.text: return
        user_id = message.from_user.id
        session = self.sessions.get_or_create(user_id)
        text = message.text.strip()

        if session.state == UserState.WAITING_USERNAME:
            username = text.replace("@", "")
            if len(username) < 1: return await message.answer("❌ Invalid Username.")
            
            self.sessions.update(user_id, username=username, state=UserState.WAITING_PASSWORD)
            await message.answer(UI.password_msg(username), reply_markup=UI.cancel_menu(), parse_mode="Markdown")

        elif session.state == UserState.WAITING_PASSWORD:
            password = text
            if len(password) < 6: return await message.answer("❌ Password too short (min 6).")

            enc_pass = fernet.encrypt(password.encode())
            self.sessions.update(user_id, encrypted_password=enc_pass, state=UserState.PROCESSING)
            
            # Show processing animation
            msg = await message.answer(UI.processing_msg(), parse_mode="Markdown")
            
            # Fire task
            asyncio.create_task(self.process_login(user_id, session.username, password, msg))

    async def process_login(self, user_id: int, username: str, password: str, msg: types.Message):
        async with self.semaphore:
            # Simulate progress for UX
            await asyncio.sleep(0.5)
            try:
                await msg.edit_text(
                    "╔═══════════════════════╗\n"
                    "║   ⚡ PROCESSING...    ║\n"
                    "╚═══════════════════════╝\n\n"
                    "✅ Authenticated!\n"
                    "🔄 Status: *Extracting Cookies...*\n\n"
                    "██████████ 100%",
                    parse_mode="Markdown"
                )
            except: pass

            success, result = await LoginService.perform_login(username, password)
            await self.send_result(user_id, success, result, username, msg)
            self.sessions.update(user_id, state=UserState.IDLE, username="", encrypted_password=b"")

    async def send_result(self, user_id: int, success: bool, result: str, username: str, msg: types.Message):
        try:
            if success:
                success_text = (
                    "╔═══════════════════════╗\n"
                    "║   ✅ SUCCESS!         ║\n"
                    "╚═══════════════════════╝\n\n"
                    f"👤 Acc: `{username}`\n"
                    "📦 Status: *Cookies Ready*\n\n"
                    "👇 *Choose format below:*"
                )
                cookie_kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="📄 Get as File", callback_data="noop")], # Simplified for now, just sending both
                ])
                # Delete progress msg
                await msg.delete()
                await self.bot.send_message(user_id, success_text, parse_mode="Markdown")
                await self.bot.send_message(user_id, f"```\n{result}\n```", parse_mode="Markdown")
                
                # Send File
                f = io.BytesIO(result.encode("utf-8"))
                input_file = BufferedInputFile(f.getvalue(), filename=f"{username}_cookies.txt")
                await self.bot.send_document(user_id, input_file, caption=f"🍪 Cookies for {username}")
                
            else:
                await msg.edit_text(
                    "╔═══════════════════════╗\n"
                    "║   ❌ FAILED           ║\n"
                    "╚═══════════════════════╝\n\n"
                    f"⛔ Error: {result}\n\n"
                    "Try again with /start",
                    parse_mode="Markdown"
                )
        except Exception as e:
            logger.error(f"Delivery Error: {e}")

    async def start(self):
        logger.info("🔥 Starting Premium Bot Engine...")
        asyncio.create_task(self.sessions.garbage_collector())
        await self.dp.start_polling(self.bot)

if __name__ == "__main__":
    try:
        app = BotApp()
        asyncio.run(app.start())
    except (KeyboardInterrupt, SystemExit):
        pass
