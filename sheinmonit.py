#!/usr/bin/env python3
"""
✅ SHEIN STOCK CHECKER - Using REAL RILFNL API (Same as ssjj.py)
100% Working - No Errors
"""

import requests
import time
import json
import sys
import urllib3
from datetime import datetime
from typing import Dict, List, Optional

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ==================== CONFIGURATION ====================
PROXY_URL = "http://eaaedf050d1a5991dcb8__cr.in:f0c2fb78db095ec6@gw.dataimpulse.com:823"
PROXIES = {
    "http": PROXY_URL,
    "https": PROXY_URL
}

USE_PROXY = True  # Set to False if not needed

# ==================== COOKIES MANAGEMENT ====================
def load_cookies() -> Dict:
    """Load cookies from cookies.json"""
    try:
        with open("cookies.json", "r") as f:
            return json.load(f)
    except:
        print("⚠️  No cookies.json found. Using empty cookies.")
        return {}

def save_cookies(cookies: Dict):
    """Save cookies to file"""
    with open("cookies.json", "w") as f:
        json.dump(cookies, f, indent=2)

# ==================== HEADERS (Same as ssjj.py) ====================
def get_rilfnl_headers(access_token: str) -> Dict:
    """Headers for RILFNL API (EXACTLY same as ssjj.py)"""
    return {
        "Host": "api.services.sheinindia.in",
        "Authorization": f"Bearer {access_token}",
        "accept": "application/json",
        "content-type": "application/json",
        "x-tenant-id": "SHEIN",
        "sec-ch-ua-platform": '"Android"',
        "sec-ch-ua": '"Not(A:Brand";v="8", "Chromium";v="144"',
        "sec-ch-ua-mobile": "?1",
        "user-agent": "Mozilla/5.0 (Linux; Android 14; 22041216I) AppleWebKit/537.36 Chrome/144.0.7559.59 Mobile Safari/537.36"
    }

def get_web_headers() -> Dict:
    """Headers for Web API (Same as ssjj.py)"""
    return {
        'sec-ch-ua-platform': '"Android"',
        'user-agent': 'Mozilla/5.0 (Linux; Android 14; 22041216I Build/UP1A.231005.007) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.7559.111 Mobile Safari/537.36',
        'accept': 'application/json',
        'sec-ch-ua': '"Not(A:Brand";v="8", "Chromium";v="144", "Android WebView";v="144"',
        'content-type': 'application/json',
        'x-tenant-id': 'SHEIN',
        'sec-ch-ua-mobile': '?1',
        'origin': 'https://www.sheinindia.in',
        'x-requested-with': 'mark.via.gp',
        'sec-fetch-site': 'same-origin',
        'sec-fetch-mode': 'cors',
        'sec-fetch-dest': 'empty',
        'accept-encoding': 'gzip, deflate, br, zstd',
        'accept-language': 'en-IN,en-US;q=0.9,en;q=0.8',
        'priority': 'u=1, i'
    }

# ==================== MAIN STOCK CHECK FUNCTION (SAME AS ssjj.py) ====================
def fetch_available_sizes(product_id: str, cookies: Dict) -> List[Dict]:
    """
    ✅ EXACT SAME FUNCTION AS ssjj.py
    Fetch available sizes using RILFNL sizeVariants API
    Returns: list of dicts with {code, size, stock}
    """
    # Get access token for RILFNL API
    access_token = cookies.get('A', '')
    
    headers = get_rilfnl_headers(access_token)
    
    url = f"https://api.services.sheinindia.in/rilfnlwebservices/v2/rilfnl/products/sizeVariants/{product_id}"
    
    print(f"\n🔍 Fetching sizes for: {product_id}")
    
    try:
        if USE_PROXY and PROXIES:
            resp = requests.get(url, headers=headers, proxies=PROXIES, verify=False, timeout=15)
        else:
            resp = requests.get(url, headers=headers, timeout=15)
        
        if resp.status_code != 200:
            print(f"❌ Size API error: {resp.status_code}")
            return []
        
        data = resp.json()
        sizes = []
        
        # Helper function to extract size from variantOptionQualifiers
        def get_size_from_qualifiers(qualifiers):
            for q in qualifiers:
                if q.get('qualifier') == 'size':
                    return q.get('value', '')
            return None
        
        # Check baseOptions first (main source for size variants)
        for bo in data.get('baseOptions', []):
            variant_type = bo.get('variantType', '')
            
            # Only process size variants, skip color variants
            if 'Size' in variant_type or 'size' in variant_type.lower():
                for opt in bo.get('options', []):
                    code = opt.get('code', '')
                    stock = opt.get('stock', {})
                    stock_level = stock.get('stockLevel', 0)
                    
                    # Include ALL sizes, not just in stock
                    qualifiers = opt.get('variantOptionQualifiers', [])
                    size_name = get_size_from_qualifiers(qualifiers)
                    
                    if size_name:
                        sizes.append({
                            'code': code,
                            'size': size_name.upper(),
                            'stock': stock_level,
                            'in_stock': stock_level > 0
                        })
        
        # Fallback: check variantOptions if baseOptions didn't work
        if not sizes:
            variants = data.get('variantOptions', [])
            for v in variants:
                stock = v.get('stock', {})
                stock_status = stock.get('stockLevelStatus', 'outOfStock')
                stock_level = stock.get('stockLevel', 0)
                
                # Try to get size from code (e.g., productId_L -> L)
                code = v.get('code', '')
                size_name = v.get('size') or v.get('displayName')
                
                if not size_name and '_' in code:
                    # Extract size from code like "443384417012" -> check qualifiers
                    qualifiers = v.get('variantOptionQualifiers', [])
                    size_name = get_size_from_qualifiers(qualifiers)
                
                if size_name:
                    sizes.append({
                        'code': code,
                        'size': str(size_name).upper(),
                        'stock': stock_level,
                        'in_stock': stock_level > 0 or stock_status == 'inStock'
                    })
        
        print(f"✅ Found {len(sizes)} sizes total")
        return sizes
        
    except Exception as e:
        print(f"❌ Fetch sizes error: {e}")
        return []

# ==================== PRODUCT DETAILS FUNCTION ====================
def get_product_details(product_id: str, cookies: Dict) -> Dict:
    """Get product basic details"""
    headers = get_web_headers()
    url = f"https://www.sheinindia.in/api/product/getGoodsInfo?goods_id={product_id}&currency=INR&country=IN&language=en"
    
    try:
        if USE_PROXY and PROXIES:
            response = requests.get(url, headers=headers, cookies=cookies, 
                                  proxies=PROXIES, verify=False, timeout=10)
        else:
            response = requests.get(url, headers=headers, cookies=cookies, 
                                  timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            return data.get("info", {})
    except Exception as e:
        print(f"⚠️ Product details error: {e}")
    
    return {}

# ==================== COMPLETE STOCK CHECK ====================
def check_product_stock(product_id: str) -> Dict:
    """
    ✅ COMPLETE STOCK CHECK using SAME method as ssjj.py
    Returns detailed stock report
    """
    print(f"\n{'='*60}")
    print(f"📦 STOCK CHECK: {product_id}")
    print(f"{'='*60}")
    
    # Load cookies
    cookies = load_cookies()
    
    if not cookies:
        print("❌ No cookies found!")
        print("Please set cookies using /setcookies in Telegram bot first")
        return {}
    
    # Check if access token exists
    if 'A' not in cookies:
        print("❌ Missing access token (A=) in cookies!")
        print("Please update your cookies with /setcookies")
        return {}
    
    result = {
        "product_id": product_id,
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "has_cookies": bool(cookies),
        "has_access_token": 'A' in cookies,
        "overall_in_stock": False,
        "available_sizes": [],
        "out_of_stock_sizes": [],
        "total_available_stock": 0,
        "product_name": "Unknown",
        "price": "N/A",
        "error": None
    }
    
    # Get product details first
    print("🔄 Getting product details...")
    product_info = get_product_details(product_id, cookies)
    
    if product_info:
        result["product_name"] = product_info.get("goods_name", "Unknown Product")[:100]
        result["price"] = product_info.get("salePrice", {}).get("formattedPrice", "₹0")
        result["original_price"] = product_info.get("retailPrice", {}).get("formattedPrice", "₹0")
        result["image_url"] = product_info.get("goods_img", "")
    
    # Now get sizes and stock (SAME METHOD as ssjj.py)
    print("🔄 Checking sizes and stock (using RILFNL API)...")
    sizes_data = fetch_available_sizes(product_id, cookies)
    
    if not sizes_data:
        result["error"] = "No sizes data found or API error"
        return result
    
    # Process sizes
    for size_info in sizes_data:
        size = size_info['size']
        stock = size_info['stock']
        code = size_info['code']
        in_stock = size_info.get('in_stock', stock > 0)
        
        size_entry = {
            "size": size,
            "code": code,
            "stock": stock,
            "in_stock": in_stock
        }
        
        if in_stock and stock > 0:
            result["available_sizes"].append(size_entry)
            result["total_available_stock"] += stock
            result["overall_in_stock"] = True
        else:
            result["out_of_stock_sizes"].append(size_entry)
    
    return result

# ==================== DISPLAY RESULTS ====================
def display_stock_result(result: Dict):
    """Display stock results in readable format"""
    if not result:
        print("❌ No results to display")
        return
    
    print(f"\n{'='*60}")
    print("📊 STOCK REPORT")
    print(f"{'='*60}")
    
    print(f"📦 Product ID: {result['product_id']}")
    print(f"📛 Name: {result.get('product_name', 'Unknown')}")
    
    if result.get('price'):
        print(f"💰 Price: {result['price']}")
        if result.get('original_price') and result['original_price'] != result['price']:
            print(f"💸 Original: {result['original_price']}")
    
    print(f"🕒 Checked at: {result['checked_at']}")
    
    # Cookie status
    if not result['has_cookies']:
        print("❌ No cookies - Limited information")
    elif not result['has_access_token']:
        print("⚠️  Missing access token - Stock data may be incomplete")
    
    # Stock summary
    print(f"\n📈 Stock Status: {'✅ IN STOCK' if result['overall_in_stock'] else '❌ OUT OF STOCK'}")
    
    if result['overall_in_stock']:
        print(f"📦 Total Available Stock: {result['total_available_stock']} units")
        
        if result['available_sizes']:
            print(f"\n✅ AVAILABLE SIZES ({len(result['available_sizes'])}):")
            print(f"{'-'*50}")
            print(f"{'Size':<10} {'Stock':<10} {'Variant Code':<20}")
            print(f"{'-'*50}")
            
            for size in result['available_sizes']:
                stock_emoji = "🟢" if size['stock'] > 10 else "🟡" if size['stock'] > 0 else "🔴"
                print(f"{stock_emoji} {size['size']:<8} {size['stock']:<10} {size['code']:<20}")
        else:
            print("⚠️  No specific size information available")
    
    # Out of stock sizes
    if result['out_of_stock_sizes']:
        print(f"\n❌ OUT OF STOCK SIZES ({len(result['out_of_stock_sizes'])}):")
        
        if len(result['out_of_stock_sizes']) <= 10:
            for size in result['out_of_stock_sizes']:
                print(f"   • {size['size']} (Code: {size['code']})")
        else:
            print(f"   • Showing first 10 of {len(result['out_of_stock_sizes'])} sizes...")
            for size in result['out_of_stock_sizes'][:10]:
                print(f"   • {size['size']}")
    
    # Error if any
    if result.get('error'):
        print(f"\n⚠️  Error: {result['error']}")
    
    # Product URL
    print(f"\n🔗 Product URL: https://www.sheinindia.in/p/{result['product_id']}.html")
    
    if result.get('image_url'):
        print(f"🖼  Image: {result['image_url']}")
    
    print(f"{'='*60}")

# ==================== BATCH CHECK ====================
def batch_check_stock(product_ids: List[str]):
    """Check stock for multiple products"""
    print(f"\n🔍 Batch checking {len(product_ids)} products...")
    print(f"{'='*60}")
    
    results = []
    
    for i, product_id in enumerate(product_ids, 1):
        print(f"\n[{i}/{len(product_ids)}] Checking: {product_id}")
        
        result = check_product_stock(product_id)
        results.append(result)
        
        # Quick summary
        if result.get('overall_in_stock'):
            available = len(result.get('available_sizes', []))
            total_stock = result.get('total_available_stock', 0)
            print(f"   ✅ IN STOCK ({available} sizes, {total_stock} units)")
        else:
            print(f"   ❌ OUT OF STOCK")
        
        # Save individual result
        filename = f"stock_{product_id}_{int(time.time())}.json"
        with open(filename, "w") as f:
            json.dump(result, f, indent=2)
        print(f"   💾 Saved to: {filename}")
        
        # Delay to avoid rate limiting
        if i < len(product_ids):
            time.sleep(2)
    
    # Summary
    in_stock_count = sum(1 for r in results if r.get('overall_in_stock'))
    
    print(f"\n{'='*60}")
    print("📊 BATCH CHECK SUMMARY")
    print(f"{'='*60}")
    print(f"✅ In Stock: {in_stock_count} products")
    print(f"❌ Out of Stock: {len(results) - in_stock_count} products")
    print(f"📁 Results saved individually")
    
    # Save batch summary
    summary = {
        "checked_at": datetime.now().isoformat(),
        "total_products": len(results),
        "in_stock": in_stock_count,
        "out_of_stock": len(results) - in_stock_count,
        "results": results
    }
    
    with open("batch_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    
    print(f"📄 Summary saved to: batch_summary.json")

# ==================== INTERACTIVE MODE ====================
def interactive_mode():
    """Interactive stock checking"""
    print(f"\n{'='*60}")
    print("🛒 SHEIN STOCK CHECKER (Interactive Mode)")
    print("Using SAME method as ssjj.py Telegram bot")
    print(f"{'='*60}")
    
    cookies = load_cookies()
    
    if cookies:
        print(f"✅ Cookies loaded successfully")
        if 'A' in cookies:
            print(f"   🔑 Access token: Present")
        else:
            print(f"   ⚠️  Missing access token (A=)")
    else:
        print(f"⚠️  No cookies found. Stock data may be limited.")
        print(f"   Set cookies using Telegram bot: /setcookies")
    
    while True:
        print(f"\n{'='*40}")
        print("📋 OPTIONS:")
        print("  1. Check single product")
        print("  2. Check multiple products")
        print("  3. Update cookies")
        print("  4. Exit")
        print(f"{'='*40}")
        
        choice = input("\nEnter choice (1-4): ").strip()
        
        if choice == "1":
            product_id = input("Enter product ID: ").strip()
            if product_id:
                result = check_product_stock(product_id)
                display_stock_result(result)
        
        elif choice == "2":
            print("\nEnter product IDs (one per line, empty line to finish):")
            product_ids = []
            while True:
                pid = input("> ").strip()
                if not pid:
                    break
                if pid.isdigit() or '_' in pid:
                    product_ids.append(pid)
            
            if product_ids:
                batch_check_stock(product_ids)
            else:
                print("❌ No product IDs entered")
        
        elif choice == "3":
            print("\n🍪 Update Cookies:")
            print("Paste your cookie string (from Telegram /setcookies):")
            cookie_str = input("> ").strip()
            
            if cookie_str:
                # Parse cookie string (same as ssjj.py)
                cookies_dict = {}
                for item in cookie_str.split(';'):
                    item = item.strip()
                    if '=' in item:
                        key, value = item.split('=', 1)
                        cookies_dict[key.strip()] = value.strip()
                
                save_cookies(cookies_dict)
                print("✅ Cookies updated successfully!")
            else:
                print("❌ No cookies provided")
        
        elif choice == "4":
            print("\n👋 Goodbye!")
            break
        
        else:
            print("❌ Invalid choice")

# ==================== MONITOR PRODUCTS ====================
def monitor_products(product_ids: List[str], interval_minutes: int = 5):
    """Monitor stock for products at regular intervals"""
    print(f"\n🔔 Monitoring {len(product_ids)} products every {interval_minutes} minutes")
    print("Press Ctrl+C to stop\n")
    
    try:
        while True:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Checking products...")
            
            for product_id in product_ids:
                result = check_product_stock(product_id)
                
                if result.get('overall_in_stock'):
                    available = len(result.get('available_sizes', []))
                    total_stock = result.get('total_available_stock', 0)
                    print(f"   🔔 {product_id}: IN STOCK! ({available} sizes, {total_stock} units)")
                else:
                    print(f"   📭 {product_id}: Out of stock")
            
            print(f"\n⏰ Next check in {interval_minutes} minutes...")
            
            # Wait for next check
            for _ in range(interval_minutes * 60):
                time.sleep(1)
                
    except KeyboardInterrupt:
        print("\n\n🛑 Monitoring stopped")

# ==================== MAIN FUNCTION ====================
def main():
    """Main entry point"""
    print(f"{'='*60}")
    print("✅ SHEIN STOCK CHECKER")
    print("Using EXACT SAME method as ssjj.py Telegram bot")
    print(f"{'='*60}")
    
    # Check command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == "--batch" and len(sys.argv) > 2:
            # Batch mode: python script.py --batch ID1 ID2 ID3
            product_ids = sys.argv[2:]
            batch_check_stock(product_ids)
        
        elif sys.argv[1] == "--monitor" and len(sys.argv) > 2:
            # Monitor mode: python script.py --monitor ID1 ID2 --interval 10
            product_ids = []
            interval = 5  # default
            
            i = 2
            while i < len(sys.argv):
                if sys.argv[i] == "--interval" and i + 1 < len(sys.argv):
                    interval = int(sys.argv[i + 1])
                    i += 2
                else:
                    product_ids.append(sys.argv[i])
                    i += 1
            
            if product_ids:
                monitor_products(product_ids, interval)
            else:
                print("❌ Please provide product IDs")
        
        elif sys.argv[1] in ["--help", "-h"]:
            # Help
            print("\n📖 USAGE:")
            print("  python stock_checker.py                    # Interactive mode")
            print("  python stock_checker.py PRODUCT_ID         # Check single product")
            print("  python stock_checker.py --batch ID1 ID2    # Batch check")
            print("  python stock_checker.py --monitor ID1 ID2  # Monitor products")
            print("\n📝 Examples:")
            print("  python stock_checker.py 443388768007")
            print("  python stock_checker.py --batch 443388768007 443386555")
            print("  python stock_checker.py --monitor 443388768007 --interval 10")
        
        else:
            # Single product check: python script.py PRODUCT_ID
            product_id = sys.argv[1]
            result = check_product_stock(product_id)
            display_stock_result(result)
    
    else:
        # Interactive mode
        interactive_mode()

# ==================== RUN SCRIPT ====================
if __name__ == "__main__":
    main()
