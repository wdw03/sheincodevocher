#!/usr/bin/env python3
"""
Ultra Fast Multi-User Shein Voucher Generator
- Supports multiple users simultaneously
- Redis caching for faster operations
- Connection pooling for Selenium
- Database for user management
"""

import os
import json
import time
import random
import string
import asyncio
import logging
import sqlite3
from datetime import datetime
from typing import Optional, Dict, Any, List
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs, urlencode
import sys
import aiohttp
from aiohttp import FormData, ClientTimeout
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# Try to import Redis, fallback to memory if not available
try:
    import redis.asyncio as aioredis
    from aiogram.fsm.storage.redis import RedisStorage
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

# ============== CONFIGURATION ==============
BOT_TOKEN = "8556693586:AAGtUEJyo1hmL9tPvpl2CyeZco7Sa5FADng"
ADMIN_IDS = [6009176071]

# Force Join Settings - Bot must be admin in these channels/groups
FORCE_JOIN_CHANNELS = [
    {"username": "@savanop121", "name": "Main Channel", "url": "https://t.me/savanop121"},
    {"username": "@savangroup1", "name": "Savan Group", "url": "https://t.me/savangroup1"},
    {"username": "@sheininfo1", "name": "Shein Info", "url": "https://t.me/sheininfo1"},
]

# Instagram settings
IMAGE_URL = "https://i.ibb.co/1JJftbJB/hellio.jpg"
DEFAULT_BIO = "F - 22, wish me on 22 november."
DEFAULT_CAPTION = "Another good day #shein #sheinverse #sheinforall #sheinyourday"

# Shein API settings  
SHEIN_SECRET_KEY = "3LFcKwBTXcsMzO5LaUbNYoyMSpt7M3RP5dW9ifWffzg"

# Admin Dashboard Settings
ADMIN_GROUP_ID = -1003508445292  # Private group for admin notifications

# Redis settings
REDIS_HOST = "localhost"
REDIS_PORT = 6379
REDIS_DB = 0

# Database settings
DB_PATH = "data/voucher_bot.db"

# Setup logging with UTF-8 encoding for Windows
def setup_logging():
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)
    
    # File handler with UTF-8 encoding
    file_handler = logging.FileHandler('bot.log', encoding='utf-8')
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    
    # Console handler with UTF-8 encoding for Windows
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
    
    # For Windows console, replace emojis in output
    if sys.platform == 'win32':
        class SafeFormatter(logging.Formatter):
            def format(self, record):
                result = super().format(record)
                # Replace emojis that Windows console can't display
                return result.encode('ascii', 'replace').decode('ascii')
        console_handler.setFormatter(SafeFormatter('%(asctime)s - %(levelname)s - %(message)s'))
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger

logger = setup_logging()

# Globals
GLOBAL_IMAGE_PATH = None
SELENIUM_POOL = ThreadPoolExecutor(max_workers=15)  # More workers for speed
REQUEST_SEMAPHORE = asyncio.Semaphore(50)  # Allow many more concurrent requests

# Pre-cached tokens for speed
CACHED_CLIENT_TOKEN = None
CACHED_TOKEN_TIME = 0
TOKEN_CACHE_DURATION = 300  # 5 minutes

# Global aiohttp connector for connection reuse
GLOBAL_CONNECTOR = None

# Initialize Redis
redis_client = None

# Pre-warmed drivers pool
PRE_WARMED_DRIVERS = []

# PRE-CREATED SHEIN ACCOUNTS STORAGE
# {user_id: {'account': shein_account_data, 'created_at': timestamp}}
PRE_CREATED_ACCOUNTS = {}
ACCOUNT_EXPIRY_TIME = 600  # 10 minutes - account valid for this long

# PENDING JOIN REQUESTS STORAGE
# {user_id: {channel_username: timestamp}}
# Track users who have sent join requests to channels/groups
PENDING_JOIN_REQUESTS = {}

# COUPON STATS TRACKING
# Track all coupon generations for admin dashboard
COUPON_STATS = {
    'total_success': 0,
    'total_failed': 0,
    'today_success': 0,
    'today_failed': 0,
    'last_reset_date': None
}

# ============== DATABASE SETUP ==============

def init_database():
    """Initialize SQLite database for user management"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total_vouchers INTEGER DEFAULT 0,
            last_activity TIMESTAMP
        )
    ''')
    
    # Vouchers table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vouchers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            voucher_code TEXT,
            voucher_value TEXT,
            phone_number TEXT,
            instagram_username TEXT,
            generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'active'
        )
    ''')
    
    # Sessions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            user_id INTEGER,
            cookie_hash TEXT,
            last_used TIMESTAMP,
            success_count INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, cookie_hash)
        )
    ''')
    
    conn.commit()
    conn.close()

# ============== UTILITY FUNCTIONS ==============

class FastUtils:
    """Optimized utility functions"""
    
    @staticmethod
    def rand_ip() -> str:
        return f"{random.randint(100,200)}.{random.randint(10,250)}.{random.randint(10,250)}.{random.randint(1,250)}"
    
    @staticmethod
    def rand_name() -> str:
        names = ['Aarav','Vihaan','Reyansh','Ayaan','Arjun','Kabir','Advait','Vivaan',
                'Aadhya','Anaya','Diya','Myra','Kiara','Isha','Meera','Pari','Saanvi']
        return f"{random.choice(names)}{random.randint(100,999)}"
    
    @staticmethod
    def rand_phone() -> str:
        return f"9{random.randint(100000000, 999999999)}"
    
    @staticmethod
    def rand_gender() -> str:
        return random.choice(["MALE", "FEMALE"])
    
    @staticmethod
    def gen_device_id() -> str:
        return os.urandom(8).hex()
    
    @staticmethod
    async def random_delay(min_s=0.3, max_s=0.8):  # Ultra reduced delays
        await asyncio.sleep(random.uniform(min_s, max_s))
    
    @staticmethod
    def parse_cookies(cookie_string: str) -> Dict[str, str]:
        """Fast cookie parsing - filters out reserved cookie attributes"""
        # Reserved cookie attributes that aiohttp doesn't accept as cookie keys
        RESERVED_KEYS = {
            'domain', 'path', 'expires', 'max-age', 'secure', 
            'httponly', 'samesite', 'comment', 'version'
        }
        
        cookies = {}
        for item in cookie_string.split(';'):
            item = item.strip()
            if '=' in item:
                key, value = item.split('=', 1)
                key = key.strip()
                # Skip reserved cookie attributes (case-insensitive)
                if key.lower() not in RESERVED_KEYS:
                    cookies[key] = value.strip()
        return cookies

# ============== INSTAGRAM API (OPTIMIZED) ==============

class InstagramFastAPI:
    """Optimized Instagram API operations"""
    
    def __init__(self, cookie_string: str):
        self.cookies = FastUtils.parse_cookies(cookie_string)
        self.csrf_token = self.cookies.get('csrftoken', '')
        self.user_id = self.cookies.get('ds_user_id', '')
        self.session = None
        self.headers = {
            'accept': '*/*',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'x-csrftoken': self.csrf_token,
            'x-ig-app-id': '936619743392459',
            'referer': 'https://www.instagram.com/'
        }
    
    async def __aenter__(self):
        timeout = ClientTimeout(total=30)
        self.session = aiohttp.ClientSession(
            headers=self.headers,
            cookies=self.cookies,
            timeout=timeout
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def validate_cookie(self) -> Dict:
        """Fast cookie validation"""
        url = 'https://www.instagram.com/api/v1/accounts/edit/web_form_data/'
        try:
            async with self.session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get('form_data', {}).get('username'):
                        return {
                            'valid': True, 
                            'username': data['form_data']['username'],
                            'name': data['form_data'].get('first_name', '')
                        }
                return {'valid': False, 'error': f'Status {resp.status}'}
        except Exception as e:
            return {'valid': False, 'error': str(e)}
    
    async def batch_operations(self, image_path: str = None) -> Dict:
        """Perform all Instagram operations in optimized order"""
        results = {}
        
        # Run operations concurrently where possible
        tasks = [
            self._convert_to_professional(),
            self._update_bio()
        ]
        
        if image_path:
            tasks.append(self._change_profile_pic(image_path))
        
        # Execute all tasks
        completed = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Create post after profile updates
        if image_path:
            post_result = await self._create_post(image_path)
            results['post'] = post_result
        
        return results
    
    async def _convert_to_professional(self):
        try:
            url = 'https://www.instagram.com/api/v1/business/account/convert_account/'
            data = {
                'category_id': '2700',
                'create_business_id': 'true',
                'entry_point': 'ig_web_settings',
                'set_public': 'true',
                'should_bypass_contact_check': 'true',
                'should_show_category': '0',
                'to_account_type': '3'
            }
            async with self.session.post(url, data=data) as resp:
                try:
                    return await resp.json()
                except Exception:
                    return {'status': 'ok'}
        except Exception as e:
            logger.error(f"Error converting to professional: {e}")
            return {'status': 'fail'}
    
    async def _update_bio(self):
        try:
            # Get current info first
            info_url = 'https://www.instagram.com/api/v1/accounts/edit/web_form_data/'
            async with self.session.get(info_url) as resp:
                try:
                    account_info = await resp.json()
                except Exception:
                    account_info = {'form_data': {}}
            
            current_username = account_info.get('form_data', {}).get('username', '')
            current_first_name = account_info.get('form_data', {}).get('first_name', '')
            
            url = 'https://www.instagram.com/api/v1/web/accounts/edit/'
            data = {
                'biography': DEFAULT_BIO,
                'chaining_enabled': 'on',
                'external_url': '',
                'first_name': current_first_name,
                'username': current_username
            }
            async with self.session.post(url, data=data) as resp:
                try:
                    return await resp.json()
                except Exception:
                    return {'status': 'ok'}
        except Exception as e:
            logger.error(f"Error updating bio: {e}")
            return {'status': 'fail'}
    
    async def _change_profile_pic(self, image_path: str):
        try:
            url = 'https://www.instagram.com/api/v1/web/accounts/web_change_profile_picture/'
            form = FormData()
            # Use context manager to properly close file handle
            with open(image_path, 'rb') as f:
                form.add_field('profile_pic', f.read(), 
                              filename=os.path.basename(image_path), content_type='image/jpeg')
            async with self.session.post(url, data=form) as resp:
                try:
                    return await resp.json()
                except Exception:
                    return {'status': 'ok'}
        except Exception as e:
            logger.error(f"Error changing profile pic: {e}")
            return {'status': 'fail'}
    
    async def _create_post(self, image_path: str):
        """Create Instagram post with proper error handling"""
        try:
            upload_id = str(int(time.time() * 1000))
            
            # Upload photo
            upload_url = f'https://i.instagram.com/rupload_igphoto/fb_uploader_{upload_id}'
            upload_headers = {
                'content-type': 'image/jpeg',
                'x-entity-length': str(os.path.getsize(image_path)),
                'x-entity-name': f'fb_uploader_{upload_id}',
                'x-entity-type': 'image/jpeg',
                'x-instagram-rupload-params': json.dumps({
                    "media_type": 1,
                    "upload_id": str(upload_id),
                    "upload_media_height": 1080,
                    "upload_media_width": 1080
                }),
                'offset': '0'
            }
            
            with open(image_path, 'rb') as f:
                image_data = f.read()
            
            async with self.session.post(upload_url, headers=upload_headers, data=image_data) as resp:
                response_text = await resp.text()
                try:
                    upload_result = json.loads(response_text)
                except json.JSONDecodeError:
                    # If not JSON, check if upload was successful by status
                    if resp.status == 200:
                        upload_result = {'status': 'ok'}
                    else:
                        logger.warning(f"Upload response not JSON: {response_text[:100]}")
                        return {'status': 'fail', 'error': 'Upload failed'}
            
            # Configure post
            config_url = 'https://www.instagram.com/api/v1/media/configure/'
            data = {
                'caption': DEFAULT_CAPTION,
                'disable_comments': '0',
                'source_type': 'library',
                'upload_id': str(upload_id)
            }
            
            async with self.session.post(config_url, data=data) as resp:
                try:
                    return await resp.json()
                except Exception:
                    return {'status': 'ok'}
                    
        except Exception as e:
            logger.error(f"Error creating post: {e}")
            return {'status': 'fail', 'error': str(e)}

# ============== FAST SELENIUM MANAGER ==============

class SeleniumManager:
    """Fast Selenium manager with connection pooling"""
    
    _drivers_pool = []
    _max_pool_size = 5
    
    @staticmethod
    def get_driver():
        """Get driver from pool or create new"""
        if SeleniumManager._drivers_pool:
            return SeleniumManager._drivers_pool.pop()
        
        options = Options()
        # Optimized for speed
        options.add_argument("--headless=new")  # New headless mode
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-infobars")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--disable-logging")
        options.add_argument("--log-level=3")
        options.add_argument("--output=/dev/null")
        options.add_argument("--silent")
        options.add_argument("--disable-application-cache")
        options.add_argument("--disable-cache")
        options.add_argument("--disk-cache-size=0")
        options.add_argument("--media-cache-size=0")
        options.add_argument("--window-size=800,600")
        options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        
        # Disable images for faster loading
        options.add_experimental_option("prefs", {
            "profile.default_content_setting_values.images": 2,
            "profile.managed_default_content_settings.images": 2
        })
        
        # Disable automation flags
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        
        # Faster page loads - use options instead of deprecated DesiredCapabilities
        options.page_load_strategy = 'eager'  # Don't wait for full page load
        
        # Use webdriver-manager for automatic driver management
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        
        # Set timeout
        driver.set_page_load_timeout(30)
        driver.implicitly_wait(10)
        
        return driver
    
    @staticmethod
    def return_driver(driver):
        """Return driver to pool"""
        if len(SeleniumManager._drivers_pool) < SeleniumManager._max_pool_size:
            try:
                # Clear cookies and cache for reuse
                driver.delete_all_cookies()
                SeleniumManager._drivers_pool.append(driver)
            except:
                driver.quit()
        else:
            driver.quit()
    
    @staticmethod
    def cleanup():
        """Cleanup all drivers"""
        for driver in SeleniumManager._drivers_pool:
            try:
                driver.quit()
            except:
                pass
        SeleniumManager._drivers_pool.clear()

async def fast_generate_oauth_code(cookies: Dict) -> tuple:
    """Fast OAuth code generation"""
    loop = asyncio.get_event_loop()
    try:
        driver = SeleniumManager.get_driver()
        
        # Function to run in thread
        def selenium_task():
            try:
                # Go to Instagram
                driver.get("https://www.instagram.com")
                time.sleep(0.5)  # Ultra reduced wait
                
                # Add cookies
                for name, value in cookies.items():
                    if name in ['ig_did', 'rur']:
                        continue
                    try:
                        driver.add_cookie({
                            'name': name,
                            'value': value,
                            'domain': '.instagram.com',
                            'path': '/',
                            'secure': True
                        })
                    except:
                        pass
                
                driver.refresh()
                time.sleep(0.5)  # Ultra reduced
                
                # Go directly to consent with optimized URL
                CONSENT_URL = 'https://www.instagram.com/consent/?flow=ig_biz_login_oauth&params_json={"client_id":"713904474873404","redirect_uri":"https://sheinverse.galleri5.com/instagram","response_type":"code","state":null,"scope":"instagram_business_basic","logger_id":"84155d6f-26ca-484b-a2b2-cf3b579c1fc7","app_id":"713904474873404","platform_app_id":"713904474873404"}&source=oauth_permissions_page_www'
                driver.get(CONSENT_URL)
                time.sleep(1)  # Reduced wait
                
                # Find and click Allow button quickly
                allow_button = None
                selectors = [
                    "//button[contains(., 'Allow')]",
                    "//div[contains(., 'Allow') and @role='button']",
                    "//span[contains(., 'Allow')]"
                ]
                
                for selector in selectors:
                    try:
                        elements = driver.find_elements(By.XPATH, selector)
                        if elements:
                            allow_button = elements[0]
                            driver.execute_script("arguments[0].click();", allow_button)
                            break
                    except:
                        continue
                
                if not allow_button:
                    # Try JavaScript click
                    driver.execute_script("""
                        var buttons = document.querySelectorAll('button, div[role="button"]');
                        for(var btn of buttons) {
                            if(btn.textContent.includes('Allow')) {
                                btn.click();
                                break;
                            }
                        }
                    """)
                
                time.sleep(1)  # Ultra reduced
                
                # Wait for redirect - faster polling
                for _ in range(20):
                    if "sheinverse.galleri5.com" in driver.current_url and "code=" in driver.current_url:
                        code_params = parse_qs(urlparse(driver.current_url).query)
                        oauth_code = code_params.get('code', [None])[0]
                        if oauth_code:
                            return driver.current_url, oauth_code
                    time.sleep(0.3)  # Faster polling
                
                raise Exception("OAuth code not found")
                
            except Exception as e:
                raise e
        
        # Run in thread pool
        result = await loop.run_in_executor(SELENIUM_POOL, selenium_task)
        
        # Return driver to pool
        SeleniumManager.return_driver(driver)
        
        return result
        
    except Exception as e:
        logger.error(f"Selenium error: {e}")
        raise

# ============== FAST SHEIN API ==============

class SheinFastAPI:
    """Fast Shein API operations"""
    
    @staticmethod
    async def http_call(session: aiohttp.ClientSession, url: str, data: Any = None, 
                       headers: Dict = None, method: str = "GET") -> Optional[str]:
        """Fast async HTTP call"""
        async with REQUEST_SEMAPHORE:
            try:
                if method.upper() == "POST":
                    async with session.post(url, data=data, headers=headers, 
                                           timeout=30, ssl=False) as resp:
                        return await resp.text()
                else:
                    async with session.get(url, headers=headers, 
                                          timeout=30, ssl=False) as resp:
                        return await resp.text()
            except Exception as e:
                logger.error(f"HTTP Error: {e}")
                return None
    
    @staticmethod
    async def generate_account() -> Optional[Dict]:
        """Ultra fast Shein account generation with token caching"""
        global CACHED_CLIENT_TOKEN, CACHED_TOKEN_TIME
        
        logger.info("ULTRA FAST generating Shein account...")
        
        timeout = ClientTimeout(total=30)  # Reduced timeout
        connector = aiohttp.TCPConnector(limit=100, ttl_dns_cache=300)  # Connection pooling
        async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
            
            # Step 1: Get client token
            client_token = None
            for _ in range(3):  # Reduced retries
                ip = FastUtils.rand_ip()
                ad_id = FastUtils.gen_device_id()
                url = "https://api.sheinindia.in/uaas/jwt/token/client"
                headers = {
                    "Client_type": "Android/29",
                    "Accept": "application/json",
                    "Client_version": "1.0.8",
                    "User-Agent": "Android",
                    "X-Tenant-Id": "SHEIN",
                    "Ad_id": ad_id,
                    "X-Tenant": "B2C",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-Forwarded-For": ip
                }
                data = "grantType=client_credentials&clientName=trusted_client&clientSecret=secret"
                
                res = await SheinFastAPI.http_call(session, url, data, headers, "POST")
                if res:
                    try:
                        j = json.loads(res)
                        if j.get('access_token'):
                            client_token = j['access_token']
                            break
                    except:
                        pass
            
            if not client_token:
                return None
            
            # Step 2: Find unregistered phone
            mobile = None
            for _ in range(10):  # Reduced attempts
                candidate = FastUtils.rand_phone()
                ip = FastUtils.rand_ip()
                url = "https://api.sheinindia.in/uaas/accountCheck?client_type=Android%2F29&client_version=1.0.8"
                headers = {
                    "Authorization": f"Bearer {client_token}",
                    "X-Tenant": "B2C",
                    "Accept": "application/json",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-Forwarded-For": ip
                }
                data = f"mobileNumber={candidate}"
                
                res = await SheinFastAPI.http_call(session, url, data, headers, "POST")
                if res:
                    try:
                        j = json.loads(res)
                        if j.get('success') == False:
                            mobile = candidate
                            break
                    except:
                        pass
            
            if not mobile:
                return None
            
            # Step 3: Generate creator token
            name = FastUtils.rand_name()
            gender = FastUtils.rand_gender()
            user_id = os.urandom(8).hex()
            
            payload = json.dumps({
                "client_type": "Android/29",
                "client_version": "1.0.8",
                "gender": gender,
                "phone_number": mobile,
                "secret_key": SHEIN_SECRET_KEY,
                "user_id": user_id,
                "user_name": name
            })
            
            headers = {
                "Accept": "application/json",
                "User-Agent": "Android",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Forwarded-For": FastUtils.rand_ip()
            }
            
            res = await SheinFastAPI.http_call(
                session,
                "https://shein-creator-backend-151437891745.asia-south1.run.app/api/v1/auth/generate-token",
                payload, headers, "POST"
            )
            
            if not res:
                return None
            
            try:
                j = json.loads(res)
                if j.get('access_token'):
                    return {
                        'mobile': mobile,
                        'name': name,
                        'creator_token': j['access_token']
                    }
            except:
                pass
        
        return None
    
    @staticmethod
    async def connect_instagram(session: aiohttp.ClientSession, creator_token: str, 
                               oauth_code: str) -> Dict:
        """Fast Instagram connection"""
        url = "https://shein-creator-backend-151437891745.asia-south1.run.app/api/v4/instagram"
        
        ip = FastUtils.rand_ip()
        headers = {
            "Authorization": f"Bearer {creator_token}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-S908B) AppleWebKit/537.36",
            "Accept": "*/*",
            "Origin": "https://sheinverse.galleri5.com",
            "Referer": "https://sheinverse.galleri5.com/",
            "X-Forwarded-For": ip
        }
        
        data = json.dumps({
            "code": oauth_code,
            "redirectUri": "https://sheinverse.galleri5.com/instagram"
        })
        
        res = await SheinFastAPI.http_call(session, url, data, headers, "POST")
        
        if not res:
            return {'success': False, 'error': 'No response'}
        
        try:
            result = json.loads(res)
            if result.get('message') == 'Instagram connection successful':
                ig_data = result.get('user_data', {})
                return {
                    'success': True,
                    'instagram': {
                        'username': ig_data.get('username', 'N/A'),
                        'followers': ig_data.get('followers_count', 'N/A')
                    },
                    'voucher': result.get('voucher')
                }
            else:
                error_msg = result.get('message', str(result))
                return {'success': False, 'error': error_msg, 'response': result}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    @staticmethod
    async def fetch_voucher(session: aiohttp.ClientSession, creator_token: str, 
                           max_retries: int = 15) -> Optional[Dict]:
        """Fast voucher fetching with reduced polling"""
        url = "https://shein-creator-backend-151437891745.asia-south1.run.app/api/v1/user"
        headers = {
            "Authorization": f"Bearer {creator_token}",
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-S908B) AppleWebKit/537.36",
            "Accept": "*/*"
        }
        
        for attempt in range(max_retries):
            res = await SheinFastAPI.http_call(session, url, headers=headers, method="GET")
            
            if res:
                try:
                    result = json.loads(res)
                    
                    # Check for voucher in different locations
                    voucher_locations = [
                        result.get('user_data', {}).get('voucher_data'),
                        result.get('user_data', {}).get('vouchers', [{}])[0],
                        result.get('voucher'),
                        {'voucher_code': result.get('user_data', {}).get('voucher_code'),
                         'value': result.get('user_data', {}).get('voucher_value', 'N/A')},
                        {'voucher_code': result.get('user_data', {}).get('code'),
                         'value': result.get('user_data', {}).get('value', 'N/A')}
                    ]
                    
                    for voucher in voucher_locations:
                        if voucher and voucher.get('voucher_code'):
                            return voucher
                    
                except Exception as e:
                    logger.error(f"Parse error: {e}")
            
            # Exponential backoff
            await asyncio.sleep(min(2 * (attempt + 1), 6))
        
        return None

# ============== PRE-CREATE SHEIN ACCOUNT ==============

async def pre_create_shein_account_for_user(user_id: int):
    """Pre-create Shein account when user starts bot - saves 5-10 seconds later!"""
    global PRE_CREATED_ACCOUNTS
    
    try:
        # Check if account already exists and not expired
        if user_id in PRE_CREATED_ACCOUNTS:
            existing = PRE_CREATED_ACCOUNTS[user_id]
            if time.time() - existing['created_at'] < ACCOUNT_EXPIRY_TIME:
                logger.info(f"User {user_id} already has pre-created account")
                return
        
        logger.info(f"PRE-CREATING Shein account for user {user_id}...")
        shein_account = await SheinFastAPI.generate_account()
        
        if shein_account:
            PRE_CREATED_ACCOUNTS[user_id] = {
                'account': shein_account,
                'created_at': time.time()
            }
            logger.info(f"PRE-CREATED Shein account for user {user_id}: +91-{shein_account['mobile']}")
        else:
            logger.warning(f"Failed to pre-create Shein account for user {user_id}")
            
    except Exception as e:
        logger.error(f"Error pre-creating account for user {user_id}: {e}")

def get_pre_created_account(user_id: int):
    """Get pre-created account if available and not expired"""
    global PRE_CREATED_ACCOUNTS
    
    if user_id in PRE_CREATED_ACCOUNTS:
        data = PRE_CREATED_ACCOUNTS[user_id]
        # Check if not expired
        if time.time() - data['created_at'] < ACCOUNT_EXPIRY_TIME:
            # Remove from storage after getting
            del PRE_CREATED_ACCOUNTS[user_id]
            logger.info(f"Using PRE-CREATED account for user {user_id} (saved ~5-10 seconds!)")
            return data['account']
        else:
            # Expired, remove it
            del PRE_CREATED_ACCOUNTS[user_id]
            logger.info(f"Pre-created account expired for user {user_id}")
    
    return None

# ============== ADMIN DASHBOARD NOTIFICATION ==============

# Global bot reference for notifications (set in main())
GLOBAL_BOT = None

async def send_admin_notification(success: bool, user_data: dict, coupon_data: dict = None):
    """Send notification to admin group about coupon generation"""
    global COUPON_STATS, GLOBAL_BOT
    
    if not GLOBAL_BOT:
        return
    
    # Reset daily stats if new day
    from datetime import date
    today = date.today().isoformat()
    if COUPON_STATS['last_reset_date'] != today:
        COUPON_STATS['today_success'] = 0
        COUPON_STATS['today_failed'] = 0
        COUPON_STATS['last_reset_date'] = today
    
    # Update stats
    if success:
        COUPON_STATS['total_success'] += 1
        COUPON_STATS['today_success'] += 1
    else:
        COUPON_STATS['total_failed'] += 1
        COUPON_STATS['today_failed'] += 1
    
    # Prepare JSON stats
    stats_json = json.dumps({
        "total_success": COUPON_STATS['total_success'],
        "total_failed": COUPON_STATS['total_failed'],
        "today_success": COUPON_STATS['today_success'],
        "today_failed": COUPON_STATS['today_failed'],
        "success_rate": f"{(COUPON_STATS['total_success'] / max(1, COUPON_STATS['total_success'] + COUPON_STATS['total_failed'])) * 100:.1f}%"
    }, indent=2)
    
    if success and coupon_data:
        # Success notification
        notification = (
            f"✅ <b>COUPON GENERATED</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 <b>User:</b> {user_data.get('name', 'Unknown')}\n"
            f"🆔 <b>User ID:</b> <code>{user_data.get('user_id', 'N/A')}</code>\n"
            f"📱 <b>Username:</b> @{user_data.get('username', 'N/A')}\n\n"
            f"🏷 <b>Coupon:</b> <code>{coupon_data.get('code', 'N/A')}</code>\n"
            f"💰 <b>Amount:</b> ₹{coupon_data.get('amount', 'N/A')}\n"
            f"📱 <b>Shein Phone:</b> +91-{coupon_data.get('phone', 'N/A')}\n"
            f"📷 <b>Instagram:</b> @{coupon_data.get('instagram', 'N/A')}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"📊 <b>STATS:</b>\n"
            f"<pre>{stats_json}</pre>"
        )
    else:
        # Failed notification
        notification = (
            f"❌ <b>COUPON FAILED</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 <b>User:</b> {user_data.get('name', 'Unknown')}\n"
            f"🆔 <b>User ID:</b> <code>{user_data.get('user_id', 'N/A')}</code>\n"
            f"📱 <b>Username:</b> @{user_data.get('username', 'N/A')}\n\n"
            f"⚠️ <b>Reason:</b> {user_data.get('error', 'Unknown error')}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"📊 <b>STATS:</b>\n"
            f"<pre>{stats_json}</pre>"
        )
    
    try:
        await GLOBAL_BOT.send_message(
            chat_id=ADMIN_GROUP_ID,
            text=notification,
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        logger.error(f"Failed to send admin notification: {e}")

# ============== FAST VOUCHER FLOW ==============


async def ultra_fast_voucher_flow(message: Message, cookie_string: str):
    """Ultra fast voucher generation flow"""
    chat_id = message.chat.id
    start_time = time.time()
    
    try:
        # Step 1: Validate cookie (fast)
        progress = await message.answer(
            f"╔══════════════════════════════╗\n"
            f"   ⚡ <b>PROCESSING</b> ⚡\n"
            f"╚══════════════════════════════╝\n\n"
            f"▓░░░░░░░░░ <b>Validating...</b>\n"
            f"Checking your cookies..."
        )
        
        async with InstagramFastAPI(cookie_string) as ig:
            validation = await ig.validate_cookie()
            
            if not validation.get('valid'):
                error = validation.get('error', 'Unknown error')
                await progress.edit_text(
                    f"╔══════════════════════════════╗\n"
                    f"   ❌ <b>INVALID COOKIE</b> ❌\n"
                    f"╚══════════════════════════════╝\n\n"
                    f"<code>{error}</code>\n\n"
                    f"👉 Please try with fresh cookies"
                )
                return
            
            ig_username = validation.get('username', 'Unknown')
            await progress.edit_text(
                f"╔══════════════════════════════╗\n"
                f"   ⚡ <b>PROCESSING</b> ⚡\n"
                f"╚══════════════════════════════╝\n\n"
                f"✅ Cookie Valid: @{ig_username}\n\n"
                f"▓▓░░░░░░░░ <b>Step 1/3</b>\n"
                f"Setting up Instagram..."
            )
            
            # Step 2: Check for PRE-CREATED Shein account first!
            user_id = message.from_user.id
            shein_account = get_pre_created_account(user_id)
            
            if shein_account:
                # PRE-CREATED account found! Much faster!
                await progress.edit_text(
                    f"╔══════════════════════════════╗\n"
                    f"   ⚡ <b>PROCESSING</b> ⚡\n"
                    f"╚══════════════════════════════╝\n\n"
                    f"✅ Using pre-created account!\n\n"
                    f"▓▓▓▓░░░░░░ <b>Step 1/3</b>\n"
                    f"Instagram setup..."
                )
                # Only do Instagram operations (Shein already done)
                instagram_result = await ig.batch_operations(GLOBAL_IMAGE_PATH)
            else:
                # No pre-created account, do both in parallel (fallback)
                await progress.edit_text(
                    f"╔══════════════════════════════╗\n"
                    f"   ⚡ <b>PROCESSING</b> ⚡\n"
                    f"╚══════════════════════════════╝\n\n"
                    f"▓▓▓▓░░░░░░ <b>Step 1/3</b>\n"
                    f"Creating accounts..."
                )
                
                # Create tasks for parallel execution
                instagram_task = ig.batch_operations(GLOBAL_IMAGE_PATH)
                shein_task = SheinFastAPI.generate_account()
                
                # Run both in parallel
                results = await asyncio.gather(
                    instagram_task,
                    shein_task,
                    return_exceptions=True
                )
                
                instagram_result, shein_account = results
            
            if not shein_account or isinstance(shein_account, Exception):
                await progress.edit_text(
                    f"╔══════════════════════════════╗\n"
                    f"   ❌ <b>ERROR</b> ❌\n"
                    f"╚══════════════════════════════╝\n\n"
                    f"Failed to create Shein account.\n\n"
                    f"👉 Try /start again"
                )
                return
            
            # Step 3: Get OAuth code (fast)
            await progress.edit_text(
                f"╔══════════════════════════════╗\n"
                f"   ⚡ <b>PROCESSING</b> ⚡\n"
                f"╚══════════════════════════════╝\n\n"
                f"▓▓▓▓▓▓░░░░ <b>Step 2/3</b>\n"
                f"Getting OAuth code..."
            )
            
            oauth_result = await fast_generate_oauth_code(ig.cookies)
            if not oauth_result:
                await progress.edit_text(
                    f"╔══════════════════════════════╗\n"
                    f"   ❌ <b>ERROR</b> ❌\n"
                    f"╚══════════════════════════════╝\n\n"
                    f"Failed to get OAuth code.\n\n"
                    f"👉 Try with fresh cookies"
                )
                return
            
            redirect_url, oauth_code = oauth_result
            
            # Step 4: Connect Instagram to Shein (fast)
            await progress.edit_text(
                f"╔══════════════════════════════╗\n"
                f"   ⚡ <b>PROCESSING</b> ⚡\n"
                f"╚══════════════════════════════╝\n\n"
                f"▓▓▓▓▓▓▓▓░░ <b>Step 3/3</b>\n"
                f"Connecting accounts..."
            )
            
            timeout = ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                connect_result = await SheinFastAPI.connect_instagram(
                    session, shein_account['creator_token'], oauth_code
                )
                
                if not connect_result.get('success'):
                    error_msg = connect_result.get('error', 'Unknown error')
                    await progress.edit_text(f"❌ Connection failed: {error_msg}")
                    return
                
                # Step 5: Fetch voucher (fast)
                voucher = connect_result.get('voucher')
                if not voucher:
                    voucher = await SheinFastAPI.fetch_voucher(
                        session, shein_account['creator_token'], max_retries=10
                    )
                
                ig_info = connect_result.get('instagram', {})
                total_time = time.time() - start_time
                
                if voucher:
                    voucher_code = voucher.get('voucher_code', voucher.get('code', 'N/A'))
                    voucher_value = voucher.get('voucher_amount', voucher.get('value', 'N/A'))
                    expiry = voucher.get('expiry_date', 'N/A')
                    
                    success_text = (
                        f"╔══════════════════════════════╗\n"
                        f"   🎉 <b>SUCCESS!</b> 🎉\n"
                        f"╚══════════════════════════════╝\n\n"
                        f"<b>Your Voucher is Ready!</b>\n\n"
                        f"─────────────────────\n"
                        f"🏷 <b>Code:</b>\n"
                        f"     <code>{voucher_code}</code>\n\n"
                        f"💰 <b>Value:</b> ₹{voucher_value}\n"
                        f"📅 <b>Expires:</b> {expiry}\n"
                        f"─────────────────────\n\n"
                        f"<b>Account Details:</b>\n"
                        f"📱 Shein: +91-{shein_account['mobile']}\n"
                        f"📷 Instagram: @{ig_info.get('username', 'N/A')}\n"
                        f"⏱ Time: {total_time:.1f}s\n\n"
                        f"<i>📋 Tap on code to copy!</i>"
                    )
                    await progress.edit_text(success_text, parse_mode=ParseMode.HTML)
                    
                    # Send admin notification for success
                    await send_admin_notification(
                        success=True,
                        user_data={
                            'name': message.from_user.first_name,
                            'user_id': message.from_user.id,
                            'username': message.from_user.username or 'N/A'
                        },
                        coupon_data={
                            'code': voucher_code,
                            'amount': voucher_value,
                            'phone': shein_account['mobile'],
                            'instagram': ig_info.get('username', 'N/A')
                        }
                    )
                else:
                    partial_text = (
                        f"╔══════════════════════════════╗\n"
                        f"   ⚠️ <b>PARTIAL SUCCESS</b> ⚠️\n"
                        f"╚══════════════════════════════╝\n\n"
                        f"Account linked but no voucher yet.\n\n"
                        f"─────────────────────\n"
                        f"📷 Instagram: @{ig_info.get('username', 'N/A')}\n"
                        f"📱 Shein: +91-{shein_account['mobile']}\n"
                        f"⏱ Time: {total_time:.1f}s\n"
                        f"─────────────────────\n\n"
                        f"<i>Check Shein app for voucher</i>"
                    )
                    await progress.edit_text(partial_text, parse_mode=ParseMode.HTML)
                    
    except Exception as e:
        logger.error(f"Error in fast flow: {e}")
        error_text = (
            f"╔══════════════════════════════╗\n"
            f"   ❌ <b>ERROR</b> ❌\n"
            f"╚══════════════════════════════╝\n\n"
            f"Something went wrong.\n\n"
            f"<code>{str(e)[:100]}</code>\n\n"
            f"👉 Try /start again"
        )
        await message.answer(error_text)
        
        # Send admin notification for failure
        await send_admin_notification(
            success=False,
            user_data={
                'name': message.from_user.first_name,
                'user_id': message.from_user.id,
                'username': message.from_user.username or 'N/A',
                'error': str(e)[:100]
            }
        )

# ============== BOT HANDLERS ==============

async def main():
    global GLOBAL_IMAGE_PATH, redis_client, GLOBAL_BOT
    
    # Initialize
    init_database()
    
    # Download image
    logger.info("Downloading image...")
    GLOBAL_IMAGE_PATH = await download_image(IMAGE_URL)
    
    # Initialize storage - try Redis, fallback to Memory
    storage = None
    redis_client = None
    
    if REDIS_AVAILABLE:
        try:
            redis_client = aioredis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB)
            # Actually test the connection before using
            await redis_client.ping()
            storage = RedisStorage(redis=redis_client)
            logger.info("Using Redis storage (connected successfully)")
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}. Using MemoryStorage instead")
            if redis_client:
                try:
                    await redis_client.close()
                except:
                    pass
            redis_client = None
            storage = MemoryStorage()
    
    if storage is None:
        logger.info("Redis not installed. Using MemoryStorage")
        storage = MemoryStorage()
    
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=storage)
    
    # Set global bot reference for admin notifications
    GLOBAL_BOT = bot
    
    # ═══════════════════════════════════════════════════════════
    # 🎨 BEAUTIFUL UI COMPONENTS
    # ═══════════════════════════════════════════════════════════
    
    # UI Text Constants
    DIVIDER = "━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    MINI_DIVIDER = "─────────────────────"
    
    def create_main_keyboard():
        """Beautiful reply keyboard"""
        keyboard = ReplyKeyboardBuilder()
        keyboard.button(text="📊 Statistics")
        keyboard.button(text="❓ Help")
        keyboard.adjust(2)
        return keyboard.as_markup(resize_keyboard=True, one_time_keyboard=False)
    
    def create_account_keyboard():
        """Inline keyboard for account actions"""
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Generate New Account", callback_data="create_new_shein")],
            [InlineKeyboardButton(text="📋 How to Get Cookies", callback_data="how_to_cookies")]
        ])
    
    def create_voucher_actions_keyboard():
        """Inline keyboard after voucher generation"""
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎁 Generate Another", callback_data="generate_another")],
            [InlineKeyboardButton(text="📊 View Stats", callback_data="view_stats")]
        ])
    
    def create_force_join_keyboard(channels_list=None):
        """Inline keyboard for force join channels - shows only unjoined channels"""
        buttons = []
        target_channels = channels_list if channels_list else FORCE_JOIN_CHANNELS
        
        for channel in target_channels:
            buttons.append([InlineKeyboardButton(
                text=f"📢 Join {channel['name']}", 
                url=channel['url']
            )])
        buttons.append([InlineKeyboardButton(text="✅ Verify", callback_data="verify_join")])
        return InlineKeyboardMarkup(inline_keyboard=buttons)
    
    async def check_user_joined(user_id: int) -> tuple:
        """Check if user has joined all required channels OR has pending join request"""
        not_joined = []
        for channel in FORCE_JOIN_CHANNELS:
            try:
                member = await bot.get_chat_member(chat_id=channel['username'], user_id=user_id)
                if member.status in ["left", "kicked"]:
                    # User not member - check if they have pending join request
                    channel_key = channel['username'].lower()
                    if user_id in PENDING_JOIN_REQUESTS and channel_key in PENDING_JOIN_REQUESTS[user_id]:
                        # User has pending join request - allow them
                        logger.info(f"User {user_id} has pending join request for {channel['username']}")
                        continue
                    not_joined.append(channel)
            except Exception as e:
                # If bot cannot check (not admin, kicked, etc), assume user is joined
                # This prevents blocking users if bot configuration is wrong
                logger.warning(f"Could not check membership for {channel['username']}, skipping check: {e}")
                pass
        return len(not_joined) == 0, not_joined
    
    # ═══════════════════════════════════════════════════════════
    # 📨 HANDLE JOIN REQUESTS - Track pending requests
    # ═══════════════════════════════════════════════════════════
    
    @dp.chat_join_request()
    async def handle_join_request(join_request):
        """Track when users send join requests to our channels/groups"""
        user_id = join_request.from_user.id
        chat_username = f"@{join_request.chat.username}" if join_request.chat.username else str(join_request.chat.id)
        
        # Store the pending request
        if user_id not in PENDING_JOIN_REQUESTS:
            PENDING_JOIN_REQUESTS[user_id] = {}
        
        PENDING_JOIN_REQUESTS[user_id][chat_username.lower()] = time.time()
        
        logger.info(f"User {user_id} sent join request to {chat_username}")
    


    # ═══════════════════════════════════════════════════════════
    # 📱 START COMMAND - Welcome Screen
    # ═══════════════════════════════════════════════════════════
    
    @dp.message(CommandStart())
    async def start_command(message: Message):
        # Only work in private chats
        if message.chat.type != 'private':
            return

        user_id = message.from_user.id
        user_name = message.from_user.first_name or "User"
        
        # Step 1: Check if user joined required channels
        is_joined, not_joined = await check_user_joined(user_id)
        
        if not is_joined:
            # Show force join message
            channels_list = "\n".join([f"     • {ch['name']}" for ch in not_joined])
            
            join_text = (
                f"╔══════════════════════════════╗\n"
                f"   🔐 <b>JOIN REQUIRED</b> 🔐\n"
                f"╚══════════════════════════════╝\n\n"
                f"👋 Welcome, <b>{user_name}</b>!\n\n"
                f"To use this bot, please join:\n"
                f"{channels_list}\n\n"
                f"{MINI_DIVIDER}\n"
                f"👇 Click button below to join\n"
                f"Then click <b>Verify</b> to continue"
            )
            
            await message.answer(join_text, reply_markup=create_force_join_keyboard(not_joined))
            return
        
        # User is joined - continue with normal flow
        welcome_text = (
            f"╔══════════════════════════════╗\n"
            f"   🎁 <b>SHEIN VOUCHER BOT</b> 🎁\n"
            f"╚══════════════════════════════╝\n\n"
            f"👋 Welcome, <b>{user_name}</b>!\n\n"
            f"⏳ <i>Creating your Shein account...</i>"
        )
        
        progress = await message.answer(welcome_text, reply_markup=create_main_keyboard())
        
        # Create Shein account
        shein_account = await SheinFastAPI.generate_account()
        
        if shein_account:
            # Store account for user
            PRE_CREATED_ACCOUNTS[user_id] = {
                'account': shein_account,
                'created_at': time.time()
            }
            
            # Beautiful account ready message
            account_text = (
                f"╔══════════════════════════════╗\n"
                f"   🎁 <b>SHEIN VOUCHER BOT</b> 🎁\n"
                f"╚══════════════════════════════╝\n\n"
                f"✅ <b>Account Created Successfully!</b>\n\n"
                f"{MINI_DIVIDER}\n"
                f"📱 <b>Phone:</b>\n"
                f"     <code>+91-{shein_account['mobile']}</code>\n\n"
                f"👤 <b>Name:</b>\n"
                f"     {shein_account['name']}\n"
                f"{MINI_DIVIDER}\n\n"
                f"📋 <b>NEXT STEP:</b>\n"
                f"     Paste your Instagram cookies below\n\n"
                f"💡 <i>Click 'How to Get Cookies' if you need help</i>"
            )
            
            try:
                await progress.edit_text(account_text, reply_markup=create_account_keyboard())
            except Exception:
                try:
                    await message.answer(account_text, reply_markup=create_account_keyboard())
                except Exception as e:
                    logger.error(f"Failed to send account message: {e}")
            
            logger.info(f"Created Shein account for user {user_id}: +91-{shein_account['mobile']}")
        else:
            error_text = (
                f"╔══════════════════════════════╗\n"
                f"   ❌ <b>ERROR</b> ❌\n"
                f"╚══════════════════════════════╝\n\n"
                f"Failed to create Shein account.\n\n"
                f"👉 Please try /start again"
            )
            try:
                await progress.edit_text(error_text, reply_markup=create_main_keyboard())
            except Exception:
                try:
                    await message.answer(error_text, reply_markup=create_main_keyboard())
                except Exception:
                    pass
    
    # ═══════════════════════════════════════════════════════════
    # ✅ VERIFY JOIN CALLBACK
    # ═══════════════════════════════════════════════════════════
    
    @dp.callback_query(F.data == "verify_join")
    async def verify_join_callback(callback: CallbackQuery):
        # Only work in private chats
        if callback.message.chat.type != 'private':
            return

        user_id = callback.from_user.id
        user_name = callback.from_user.first_name or "User"
        
        # Check if user joined
        is_joined, not_joined = await check_user_joined(user_id)
        
        if not is_joined:
            # Not joined yet - show updated keyboard with only remaining channels
            channels_list = "\n".join([f"     • {ch['name']}" for ch in not_joined])
            
            join_text = (
                f"╔══════════════════════════════╗\n"
                f"   ❌ <b>NOT JOINED YET</b> ❌\n"
                f"╚══════════════════════════════╝\n\n"
                f"Please join remaining channels:\n"
                f"{channels_list}\n\n"
                f"👇 Click buttons below to join"
            )
            
            # Use create_force_join_keyboard with remaining channels
            try:
                await callback.message.edit_text(join_text, reply_markup=create_force_join_keyboard(not_joined))
            except Exception:
                pass  # Ignore edit errors (message might be same)
            
            # Answer callback separately to avoid cascading errors
            try:
                await callback.answer("Please join all channels first!", show_alert=True)
            except Exception:
                pass  # Ignore if callback is too old
            return
        
        # User is joined! Show success and create account
        await callback.answer("✅ Verified! Creating your account...")
        
        # Show creating message
        creating_text = (
            f"╔══════════════════════════════╗\n"
            f"   ✅ <b>VERIFIED!</b> ✅\n"
            f"╚══════════════════════════════╝\n\n"
            f"👋 Welcome, <b>{user_name}</b>!\n\n"
            f"⏳ <i>Creating your Shein account...</i>"
        )
        
        try:
            await callback.message.edit_text(creating_text, reply_markup=None)
        except Exception:
            pass
        
        # Create Shein account
        shein_account = await SheinFastAPI.generate_account()
        
        if shein_account:
            PRE_CREATED_ACCOUNTS[user_id] = {
                'account': shein_account,
                'created_at': time.time()
            }
            
            account_text = (
                f"╔══════════════════════════════╗\n"
                f"   🎁 <b>SHEIN VOUCHER BOT</b> 🎁\n"
                f"╚══════════════════════════════╝\n\n"
                f"✅ <b>Account Created Successfully!</b>\n\n"
                f"{MINI_DIVIDER}\n"
                f"📱 <b>Phone:</b>\n"
                f"     <code>+91-{shein_account['mobile']}</code>\n\n"
                f"👤 <b>Name:</b>\n"
                f"     {shein_account['name']}\n"
                f"{MINI_DIVIDER}\n\n"
                f"📋 <b>NEXT STEP:</b>\n"
                f"     Paste your Instagram cookies below\n\n"
                f"💡 <i>Click 'How to Get Cookies' if you need help</i>"
            )
            
            try:
                await callback.message.edit_text(account_text, reply_markup=create_account_keyboard())
            except Exception:
                try:
                    await callback.message.answer(account_text, reply_markup=create_account_keyboard())
                except Exception:
                    pass
            
            logger.info(f"Created Shein account for user {user_id} after verify: +91-{shein_account['mobile']}")
        else:
            error_text = (
                f"╔══════════════════════════════╗\n"
                f"   ❌ <b>ERROR</b> ❌\n"
                f"╚══════════════════════════════╝\n\n"
                f"Failed to create Shein account.\n\n"
                f"👉 Please try /start again"
            )
            try:
                await callback.message.edit_text(error_text)
            except Exception:
                pass
    
    # ═══════════════════════════════════════════════════════════
    # 🔄 CREATE NEW ACCOUNT CALLBACK
    # ═══════════════════════════════════════════════════════════
    
    @dp.callback_query(F.data == "create_new_shein")
    async def create_new_shein_callback(callback: CallbackQuery):
        # Only work in private chats
        if callback.message.chat.type != 'private':
            return
            
        user_id = callback.from_user.id
        
        # Remove old account if exists
        if user_id in PRE_CREATED_ACCOUNTS:
            del PRE_CREATED_ACCOUNTS[user_id]
        
        # Show creating message
        creating_text = (
            f"╔══════════════════════════════╗\n"
            f"   🔄 <b>GENERATING...</b> 🔄\n"
            f"╚══════════════════════════════╝\n\n"
            f"⏳ <i>Creating new Shein account...</i>"
        )
        
        try:
            await callback.message.edit_text(creating_text)
        except Exception:
            pass
        
        # Create new account
        shein_account = await SheinFastAPI.generate_account()
        
        if shein_account:
            PRE_CREATED_ACCOUNTS[user_id] = {
                'account': shein_account,
                'created_at': time.time()
            }
            
            new_account_text = (
                f"╔══════════════════════════════╗\n"
                f"   ✅ <b>NEW ACCOUNT READY</b> ✅\n"
                f"╚══════════════════════════════╝\n\n"
                f"{MINI_DIVIDER}\n"
                f"📱 <b>Phone:</b>\n"
                f"     <code>+91-{shein_account['mobile']}</code>\n\n"
                f"👤 <b>Name:</b>\n"
                f"     {shein_account['name']}\n"
                f"{MINI_DIVIDER}\n\n"
                f"📋 <b>NEXT STEP:</b>\n"
                f"     Paste your Instagram cookies below\n\n"
                f"💡 <i>Click 'How to Get Cookies' if you need help</i>"
            )
            
            try:
                await callback.message.edit_text(new_account_text, reply_markup=create_account_keyboard())
            except Exception:
                try:
                    await callback.message.answer(new_account_text, reply_markup=create_account_keyboard())
                except Exception:
                    pass
            
            logger.info(f"Created NEW Shein account for user {user_id}: +91-{shein_account['mobile']}")
        else:
            try:
                await callback.message.edit_text(
                    "❌ Failed to create new account.\n\n👉 Please try /start again",
                    reply_markup=create_account_keyboard()
                )
            except Exception:
                pass
        
        await callback.answer()
    
    # ═══════════════════════════════════════════════════════════
    # 📋 HOW TO GET COOKIES CALLBACK
    # ═══════════════════════════════════════════════════════════
    
    @dp.callback_query(F.data == "how_to_cookies")
    async def how_to_cookies_callback(callback: CallbackQuery):
        # Only work in private chats
        if callback.message.chat.type != 'private':
            return
            
        cookies_help = (
            f"╔══════════════════════════════╗\n"
            f"   📋 <b>HOW TO GET COOKIES</b> 📋\n"
            f"╚══════════════════════════════╝\n\n"
            f"<b>Step 1:</b> Open Instagram.com in Chrome\n\n"
            f"<b>Step 2:</b> Press <code>F12</code> to open DevTools\n\n"
            f"<b>Step 3:</b> Click <b>Application</b> tab\n\n"
            f"<b>Step 4:</b> Find <b>Cookies</b> → instagram.com\n\n"
            f"<b>Step 5:</b> Copy these values:\n"
            f"     • <code>sessionid</code>\n"
            f"     • <code>csrftoken</code>\n"
            f"     • <code>ds_user_id</code>\n\n"
            f"{MINI_DIVIDER}\n"
            f"<b>Format to send:</b>\n"
            f"<code>sessionid=xxx; csrftoken=xxx; ds_user_id=xxx</code>"
        )
        
        back_keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Back", callback_data="back_to_main")]
        ])
        
        try:
            await callback.message.edit_text(cookies_help, reply_markup=back_keyboard)
        except Exception:
            pass
        
        await callback.answer()
    
    # ═══════════════════════════════════════════════════════════
    # ◀️ BACK TO MAIN CALLBACK
    # ═══════════════════════════════════════════════════════════
    
    @dp.callback_query(F.data == "back_to_main")
    async def back_to_main_callback(callback: CallbackQuery):
        # Only work in private chats
        if callback.message.chat.type != 'private':
            return
            
        user_id = callback.from_user.id
        
        if user_id in PRE_CREATED_ACCOUNTS:
            acc = PRE_CREATED_ACCOUNTS[user_id]['account']
            main_text = (
                f"╔══════════════════════════════╗\n"
                f"   🎁 <b>SHEIN VOUCHER BOT</b> 🎁\n"
                f"╚══════════════════════════════╝\n\n"
                f"✅ <b>Your Account is Ready!</b>\n\n"
                f"{MINI_DIVIDER}\n"
                f"📱 <b>Phone:</b> <code>+91-{acc['mobile']}</code>\n"
                f"👤 <b>Name:</b> {acc['name']}\n"
                f"{MINI_DIVIDER}\n\n"
                f"📋 <b>Paste your Instagram cookies below</b>"
            )
        else:
            main_text = (
                f"╔══════════════════════════════╗\n"
                f"   🎁 <b>SHEIN VOUCHER BOT</b> 🎁\n"
                f"╚══════════════════════════════╝\n\n"
                f"❌ No account found.\n\n"
                f"� Press /start to create one"
            )
        
        try:
            await callback.message.edit_text(main_text, reply_markup=create_account_keyboard())
        except Exception:
            pass
        
        await callback.answer()
    
    # ═══════════════════════════════════════════════════════════
    # 🎁 GENERATE ANOTHER CALLBACK
    # ═══════════════════════════════════════════════════════════
    
    @dp.callback_query(F.data == "generate_another")
    async def generate_another_callback(callback: CallbackQuery):
        # Only work in private chats
        if callback.message.chat.type != 'private':
            return
            
        await callback.message.answer("👉 Send /start to generate another voucher")
        await callback.answer()
    
    # ═══════════════════════════════════════════════════════════
    # �📊 STATISTICS
    # ═══════════════════════════════════════════════════════════
    
    @dp.message(F.text == "📊 Statistics")
    async def show_stats(message: Message):
        # Only work in private chats
        if message.chat.type != 'private':
            return
            
        user_id = message.from_user.id
        has_account = user_id in PRE_CREATED_ACCOUNTS
        
        stats_text = (
            f"╔══════════════════════════════╗\n"
            f"   📊 <b>STATISTICS</b> 📊\n"
            f"╚══════════════════════════════╝\n\n"
            f"<b>Your Status:</b>\n"
            f"{MINI_DIVIDER}\n"
            f"🔑 Account Ready: {'✅ Yes' if has_account else '❌ No'}\n"
            f"⚡ Processing Speed: Ultra Fast\n"
            f"🚀 Average Time: 15-30 seconds\n"
            f"{MINI_DIVIDER}\n\n"
            f"<b>Bot Status:</b>\n"
            f"{MINI_DIVIDER}\n"
            f"🟢 Status: Online\n"
            f"👥 Multi-user: Supported\n"
            f"⚙️ Engine: Parallel Processing"
        )
        
        await message.answer(stats_text)
    
    @dp.callback_query(F.data == "view_stats")
    async def view_stats_callback(callback: CallbackQuery):
        # Only work in private chats
        if callback.message.chat.type != 'private':
            return
            
        user_id = callback.from_user.id
        has_account = user_id in PRE_CREATED_ACCOUNTS
        
        stats_text = (
            f"╔══════════════════════════════╗\n"
            f"   📊 <b>STATISTICS</b> 📊\n"
            f"╚══════════════════════════════╝\n\n"
            f"🔑 Account Ready: {'✅ Yes' if has_account else '❌ No'}\n"
            f"⚡ Speed: Ultra Fast\n"
            f"🟢 Status: Online"
        )
        
        await callback.message.answer(stats_text)
        await callback.answer()
    
    # ═══════════════════════════════════════════════════════════
    # ❓ HELP
    # ═══════════════════════════════════════════════════════════
    
    @dp.message(F.text == "❓ Help")
    async def help_command(message: Message):
        # Only work in private chats
        if message.chat.type != 'private':
            return
            
        help_text = (
            f"╔══════════════════════════════╗\n"
            f"   ❓ <b>HELP CENTER</b> ❓\n"
            f"╚══════════════════════════════╝\n\n"
            f"<b>How to use this bot:</b>\n\n"
            f"1️⃣ Send /start\n"
            f"     → Creates your Shein account\n\n"
            f"2️⃣ Get Instagram Cookies\n"
            f"     → Open instagram.com\n"
            f"     → Press F12 → Application → Cookies\n\n"
            f"3️⃣ Copy & Paste Cookies\n"
            f"     → sessionid, csrftoken, ds_user_id\n\n"
            f"4️⃣ Get Your Voucher! 🎁\n\n"
            f"{MINI_DIVIDER}\n"
            f"⚠️ <b>Tips:</b>\n"
            f"• Use fresh Instagram cookies\n"
            f"• Don't logout from Instagram\n"
            f"• Wait for process to complete"
        )
        
        await message.answer(help_text)
    
    # ═══════════════════════════════════════════════════════════
    # 📝 PROCESS COOKIES MESSAGE
    # ═══════════════════════════════════════════════════════════
    
    @dp.message()
    async def process_message(message: Message):
        # Only work in private chats
        if message.chat.type != 'private':
            return
            
        text = message.text.strip() if message.text else ""
        user_id = message.from_user.id
        
        # Always check channel join status first
        is_joined, not_joined = await check_user_joined(user_id)
        
        if not is_joined:
            # Show force join message with unjoined channels
            channels_list = "\n".join([f"     • {ch['name']}" for ch in not_joined])
            
            join_text = (
                f"╔══════════════════════════════╗\n"
                f"   🔐 <b>JOIN REQUIRED</b> 🔐\n"
                f"╚══════════════════════════════╝\n\n"
                f"You must be a member of our channels to use this bot.\n\n"
                f"Please join remaining:\n"
                f"{channels_list}\n\n"
                f"👇 Join then click Verify"
            )
            
            await message.answer(join_text, reply_markup=create_force_join_keyboard(not_joined))
            return
        
        # Check if it looks like cookies
        if 'sessionid' in text.lower() and 'csrftoken' in text.lower():
            
            # Check if user has pre-created account
            if user_id not in PRE_CREATED_ACCOUNTS:
                no_account_text = (
                    f"╔══════════════════════════════╗\n"
                    f"   ⚠️ <b>NO ACCOUNT FOUND</b> ⚠️\n"
                    f"╚══════════════════════════════╝\n\n"
                    f"You need to create a Shein account first.\n\n"
                    f"👉 Send /start to begin"
                )
                await message.answer(no_account_text)
                return
            
            processing_text = (
                f"╔══════════════════════════════╗\n"
                f"   ⚡ <b>PROCESSING</b> ⚡\n"
                f"╚══════════════════════════════╝\n\n"
                f"⏳ Using pre-created account...\n"
                f"🚀 This will be fast!\n\n"
                f"<i>Please wait...</i>"
            )
            await message.answer(processing_text)
            await ultra_fast_voucher_flow(message, text)
        else:
            hint_text = (
                f"💡 <b>Hint:</b>\n\n"
                f"Send your Instagram cookies in this format:\n"
                f"<code>sessionid=xxx; csrftoken=xxx; ds_user_id=xxx</code>\n\n"
                f"Or send /start to begin"
            )
            await message.answer(hint_text)
    
    logger.info("ULTRA FAST Bot started!")
    
    try:
        await dp.start_polling(bot)
    finally:
        # Cleanup
        SeleniumManager.cleanup()
        if redis_client:
            await redis_client.close()

async def download_image(url: str, filename: str = "temp_image.jpg") -> Optional[str]:
    """Fast image download"""
    try:
        filepath = os.path.join("data", filename)
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        
        timeout = ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as response:
                if response.status == 200:
                    with open(filepath, 'wb') as f:
                        f.write(await response.read())
                    return filepath
    except Exception as e:
        logger.error(f"Error downloading image: {e}")
    return None

if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⚡ Bot stopped")
        SeleniumManager.cleanup()
    except Exception as e:
        print(f"Fatal error: {e}")
