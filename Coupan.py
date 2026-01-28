import requests
import json

def check_shein_coupon(coupon_code, cookies_dict=None):
    """
    Shein India coupon checker function
    
    Parameters:
    coupon_code (str): Coupon code to check (e.g., "SVC1MRLQV0MLGCV")
    cookies_dict (dict): Optional - Custom cookies dictionary
    """
    
    # URL for coupon validation
    url = "https://www.sheinindia.in/api/cart/apply-voucher"
    
    # Headers from the request
    headers = {
        "Host": "www.sheinindia.in",
        "Sec-Ch-Ua-Platform": '"Android"',
        "User-Agent": "Mozilla/5.0 (Linux; Android 14; 22041216I Build/UP1A.231005.007) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.7499.192 Mobile Safari/537.36",
        "Accept": "application/json",
        "Sec-Ch-Ua": '"Android WebView";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
        "Content-Type": "application/json",
        "X-Tenant-Id": "SHEIN",
        "Sec-Ch-Ua-Mobile": "?1",
        "Origin": "https://www.sheinindia.in",
        "X-Requested-With": "mark.via.gp",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
        "Referer": "https://www.sheinindia.in/cart?user=old",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "en-IN,en-US;q=0.9,en;q=0.8",
        "Priority": "u=1, i"
    }
    
    # Request payload
    payload = {
        "voucherId": coupon_code,
        "device": {
            "client_type": "MSITE"
        }
    }
    
    # Default cookies (from your request)
    default_cookies = {
        "V": "1",
        "_ga": "GA1.2.1012079674.1769551672",
        "_gid": "GA1.2.985137349.1769551672",
        "_gac_G-D6SVDYBNVW": "1.1769551672.EAIaIQobChMIu5yv1N2skgMVKi2DAx2AChfGEAAYASAAEgLmvPD_BwE",
        "WZRK_G": "1a2bcde676ea46bc9703e9f2006d5fe1",
        "perf": "true",
        "_fpuuid": "navkMAmLE8kUhm7f_UTCx",
        "deviceId": "navkMAmLE8kUhm7f_UTCx",
        "navigation_cookie": "false",
        "os": "3",
        "vr": "WEB-2.0.11",
        "ifa": "c6612257-d10a-4734-b488-583f91b7ebf2",
        "jioAdsFeatureVariant": "true",
        "EI": "1kW518tikH5RwNu7w%2FJPmvWVuRh2%2FQpS4qHPJ87U639TRegXA1OxUU3bt2K59uR%2B",
        "mE": "she******************%40gmail.com",
        "mN": "87XXXXX980",
        "un": "aadarsh%20",
        "MN": "8789968980",
        "CI": "d3f707b5-2480-4bc8-b261-8a7c34ccffe8",
        "PK": "HhTjnWUiM4ct8e3v0NDBY1asbdzz%2BODPh4BJ8lNBmitsaMdflOxHO%2BDTzt%2BwOwax",
        "SN": "aadarsh",
        "G": "M",
        "A": "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJzaGVpbl9tb3VyeWFhYWRhcnNoNDRAZ21haWwuY29tIiwicGtJZCI6ImQzZjcwN2I1LTI0ODAtNGJjOC1iMjYxLThhN2MzNGNjZmZlOCIsImNsaWVudE5hbWUiOiJ3ZWJfY2xpZW50Iiwicm9sZXMiOlt7Im5hbWUiOiJST0xFX0NVU1RPTUVSR1JPVVAifV0sIm1vYmlsZSI6Ijg3ODk5Njg5ODAiLCJ0ZW5hbnRJZCI6IlNIRUlOIiwiZXhwIjoxNzcxOTY4NzU5LCJ1dWlkIjoiZDNmNzA3YjUtMjQ4MC00YmM4LWIyNjEtOGE3YzM0Y2NmZmU4IiwiaWF0IjoxNzY5Mzc2NzU5LCJlbWFpbCI6Im1vdXJ5YWFhZGFyc2g0NEBnbWFpbC5NpA==",
        "U": "mouryaaadarsh44%40gmail.com",
        "LS": "LOGGED_IN",
        "R": "eyJhbGciOiJSUzI1NiJ9.eyJzZXNzaW9uIjp7InNlc3Npb25JZCI6IjE2YTgxN2M3LWNlMTQtNDE5NS1iZmRkLTk0Mzk4OGYyNDQxMSIsImNsaWVudE5hbWUiOiJ3ZWJfY2xpZW50Iiwicm9sZXMiOlt7Im5hbWUiOiJST0xFX0NVU1RPTUVSR1JPVVAifV19LCJ0eXBlIjoicmVmcmVzaCIsInRlbmFudElkIjoiU0hFSU4iLCJzdWIiOiJzaGVpbl9tb3VyeWFhYWRhcnNoNDRAZ21haWwuY29tIiwiZXhwIjoxNzg0OTI4NzU5LCJpYXQiOjE3NjkzNzY3NTl9.iCO7OaM4nnfUUM6XYlHFiL-Egugs8xHeJMQv3b6nHWGpvalOkMeIJo4zuV4jmt6SjZpau4FhhfkM8Qf-dNSOtlOIm5_Ye3vupsqs6IYRKppBwu2cXT9id-ubiKHbtb07SLvyRp1JQdS_hESvkELSegSJoymcJtWs6ifpl0t-DcDumgylkMrZSS8j7u3eNywPxKcxKdlKc3yvm-hDCHvf5JeFQ6pkIujp1Q8dKDbhqDFOCzzld1MHO5Nlug_d9QY6iWHSl81rlH3tT1AYFzviZ8wQcHJuNq1APSV5I0J0HXyqb6Bq-zLDXfeLP9_wzgt8jp503Z_DsHGrJ5PwSAmt7w",
        "customerType": "Existing",
        "cohortSegment": "15,7,18,20",
        "userCohortValues": '[{"key":"shein_v1","value":"value|men,TEMP_M3_RS_FG_NOV,TEMP_M3_LS_FG_NOV"}]',
        "uI": "mouryaaadarsh44%40gmail.com",
        "g5_t": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxa1c1MTh0aWtINVJ3TnU3dy9KUG12V1Z1UmgyL1FwUzRxSFBKODdVNjM5VFJlZ1hBMU94VVUzYnQySzU5dVIrIiwidHlwZSI6ImFjY2VzcyIsImV4cCI6MTc2OTU1NTM0Mn0.oJ6gfBx9Wm398PMM1loIFYFJGFxxVfYnIttEyyXgVxM",
        "CT": "FARIDABAD",
        "ST": "HARYANA",
        "ZN": "undefined",
        "PG": "",
        "bm_ss": "ab8e18ef4e",
        "bm_mi": "1A383A0FD965DC9D801F566ACE49F9C2~YAAQBW8/F457LPybAQAA32d+Bh5bc0101R4F6uiR7tm5U2A8XeuD/SwIUlQclcCzNzNgwUkJKyWcERilsJWWv8r1axP40lKPzsIVNrFj3bE0h39pH0VMYkEummA64ZntujzegioJqLEdwHtNjW+/KiZgmi7O4y0+ez0gRk+TrVGP5U8jwfu0XoI+8IRLyOPVSyHzzrJa/r3UaEAEWyL4PtrtgaNqyr4I4WesN+rj3aTr0rSL9nxjvo+UwSzKfoIDYt632fkT6Vdr9ifqZbiWayn4i77GL1JPQ8TNSCZiA+pl+vMGfg/Z6BBwryJehmMjVQ==~1",
        "ak_bmsc": "EA1F9CBF8E95E9379DFB06E196E8D3A3YAAQBW8/F7p7LPybAQAAVXF+Bh7UZKHYwbbn5HXod2ORqzQH3tEDUOOnxoI8AoZI5JJdQAnTo92v3F8EpDM9uwTpl0FdSCxX+/3xLd9s+eKNbvx9rbOQNkhxjZs2EUb+maN9k8UjC4EdWIrpVJtwm1C6HxJKHXa0MFAO+1QtEqzMBrBr5pOVTQymuOgkVB2YwvOvfIuPaiyWj/U7dOaTktIC6kmYjNYAMfl7zDAoPEo/K5LlgUHWxZziMRpyGf/erhgJn3+RJNZ44y242d9/xH/9z5Mzve7WXsKPCceunAiuAtFccJGsgfudCP7kfNof2gY1/Jp+3XjELlF3GZ6BD0NaPYnk0qT4CuxHkE53OIVZRgpC6mNqx0Gadm3ldv86HNcuvHr6N8SVXe3MaCHeIu2aGOA3Z7THdIcRl9a4vRcyhUecvGy5Q2ec3BUP5H/+nO9FZl5R2jbPzM7tkm7FvU9sKaV1HkLxc+YhcbnECdSjQzg+5IF1vHM8Z3M1lloTf3DQ",
        "mobilePLPScrollPosition": "1072.451171875",
        "sessionId": "sess_1769635537150_rb19y98qq",
        "recentlyViewed": '[{"id":"443384936_pistagreen","store":0}]',
        "_gat": "1",
        "storeTypes": "shein",
        "GUID": "78a537eb-9c0e-41a8-a783-378708705215",
        "C": "SH4345708665",
        "M": "SH4345708665",
        "_abck": "49206EC7BC51E54F3AD25EB9C5A21CD8YAAQBW8/F7p9LPybAQAAJad/Bg9RpROdMj2RHxzEZ870OFIPHmDxeG4O/BFRIliY8zLymtodUmMl2wOcRHOk8gEM4ZrSN0s3iUWqea/5pRicUMpjBN1eFrqKxCmPrxkowrQa43tUGo+09UEz1c0GP4cbwF/VWTD+35EUVDYkPYssVJT9D2KKtkakGYUUMfjwq5KbJTux23kVgLewnA5cmuRCsa2NjtDV+chLsnxIZWezUgU99RTakN52xU7i9by8smK2EB1EvJmRIGedFUMp5IBsfvWN/FCIcGz2Q8t6nWqU9Tpmn8YeRwEIedRcd8HSVEaZuIsPe+3Vfd1aDVKjD8AHPFDf0K2yjpsJR+i9pSJjXkQmYp3lzksINgNd34TyEW5LAUeCcnXcVh2q1kMwqT36/3ti6gs+58mr+0h7EPM0/sEVKlXvHI7y+WPSJz4pkYUHypK0QHO1CL5Zil19EvHjavCLKSnVJreRDyaO3bn+yMsJW3U1jvue27DQqgxov27uZah7UkgErPwRhepeN1VjIlCpQHVhO4WZrY3DOaTwuVR6I/j2m+IxXMVIpTL1MZd5p0PBm2vcdTNBvjETC01UJQTLnXTLnG7QUAPIhkqvV6QDJejwZyihcllYFoHEbADvpxbu8H18nfm14mHtH3LP4bLG7TV6wOE3+T564a6lKBuqA8HWPHgM3a1vmct4fsIoTi0etHSaUoRA5bi3flbkSejkgZmgB1Hx6xNp7ERQSaTj9KGj4hgXx6RPSDci8+CSa3PHWtmFKo8iPIc/h7019gaAMIS3SIgcZ2odY28jsGF8InPYzxD39NsEXw==-1AAQAAAAF%2f%2f%2f%2f%2f+0+uRdrW7MD5i+vZwUt1a9rXWqRRikdxQZlz4WpdBp5FJvkJ4k7T2WZTXu8HGCWsbwU8XH+EYc6jTZKMw3gNvnkIKdtZfiFXwJM~-1",
        "bookingType": "SHEIN",
        "bm_s": "YAAQBW8/F+V9LPybAQAA1L9/BgTsCJqhSoOWlCmXrhAQm00g9v3bJussjjtRNnyNNCxUlkQf8EcaSIgtYxwbWbVbVm4xgGfmoJoQEN6q81r/opfJ4Wx2eZy3lDjSjQtk9nhSzaaV09jgdsp6yY+bFmRQPsqWbd0OgzzDqIfVLRc9LNOGc4sq/LygoI7XLjfhDRkIDVP3Z4onr8wUFiMAr6guFLNSEDQYw4UV2NhOLGLqh0Y+176zJL8rz+J2fMkc6wkxvt+7i8eEPMVdhvFBBuPvarRLYinPN2xtF52F9DmpUAQriPtE7sNzjbLDm7y4fFVN+UKQJS61FGur8fs/gMQieHQCntQT3SCXodRMcnJ2J+y85EyUhW7nb08GT+ix7wLRvlVISl7Tu9d1dvWkZiggJVFH0G1wdbenuWFTkT3pltRp/5UIMyUZ/orsgOB0AzNYqa/T8x8kkBtcUiKk+N+meyvWfFWkjzPFyzDkT8gZc6481cvkRNpVBhMV5H9VQ7HZ9ZFFrlobEBrbnqU5dmFXtPCH2PNXbZHDQwXax90BxIsLtbbqdDhFt95fK+K+iCyY5CV2MjG+75AD8IDMfe9U/eLd",
        "bm_so": "728FF60AE1B970C282016FB3F2E006F9994E660630779D192E8BB9297A058964~YAAQBW8/F+Z9LPybAQAA1L9/BgbWn8cTLkyAtxwXWCLpVBntmuGPFxjodLCYr69qyqqyGPhAPjdzm7VeV4/WLISA9uoo13RLLmMs3eXU7DqYqtqljRARzGI5EKCO2J24RTqwxfrasPGDILNnum+cis83/kOrT0gHeCVofaoJgS94Am3NlWM+UVIpz8hTVGangHq01fkPNdespKE4gNsPm63ayk7VUJDM3e//56K3WMivwm8QPD5vRXgULZlbKUBK5q3FoK/ZW8538SgN+UUBnv7/sV+3DIcwjPO7oYl8gqJUjaRSLDCGB3sOwr0y4D2M1oY9BVxUGJAtL5xzITV05RORp5IByC0m5SydtBbHeghFCAdI5nPHA/8XrJXeb04jijzkZaMZaeUqnYgp8+LptcER3OpTcPKC+T+VcoOKa5+nOe3NvkV15IxgObfNoSku+blsvcRpW2jUHEqckkoSGOA=",
        "bm_sz": "9934BA8442B0B1B627C043D27BAFA05A4339250~4277817",
        "bm_lso": "728FF60AE1B970C282016FB3F2E006F9994E660630779D192E8BB9297A058964~YAAQBW8/F+Z9LPybAQAA1L9/BgbWn8cTLkyAtxwXWCLpVBntmuGPFxjodLCYr69qyqqyGPhAPjdzm7VeV4/WLISA9uoo13RLLmMs3eXU7DqYqtqljRARzGI5EKCO2J24RTqwxfrasPGDILNnum+cis83/kOrT0gHeCVofaoJgS94Am3NlWM+UVIpz8hTVGangHq01fkPNdespKE4gNsPm63ayk7VUJDM3e//56K3WMivwm8QPD5vRVgULZlbKUBK5q3FoK/ZW8538SgN+UUBnv7/sV+3DIcwjPO7oYl8gqJUjaRSLDCGB3sOwr0y4D2M1oY9BVxUGJAtL5xzITV05RORp5IByC0m5SydtBbHeghFCAdI5nPHA/8XrJXeb04jijzkZaMZaeUqnYgp8+LptcER3OpTcPKC+T+VcoOKa5+nOe3NvkV15IxgObfNoSku+blsvcRpW2jUHEqckkoSGOA=~1769635564040",
        "bm_sv": "BFADB27FB15F274E47CBD226122A3DAF~YAAQBW8/Fxd+LPybAQAAYuh/Bh47kpDGbRo6LYZl7GCPoaOLQ3ZSpLUwaroWxzny7dk1KA4FCnrhoNCfX5KB+UD+TNjugocJJcSFeCS9Uj85oJrUKJS41DlrHoEQ8hEynXo4ZPpwWtqrM73mobBtAAx/fliFD1z0Ci7Wwc3Vl0dm8JLLGtUfsq5O2ZFJIs8crf9iPbgxMXue3JcqBnDjxG5fqRqA7owCFzxKrylfSWntgBOhyVHQrVDkWCWhsm7dUX5qUw==~1"
    }
    
    # Use custom cookies if provided, otherwise use default
    cookies = cookies_dict if cookies_dict else default_cookies
    
    try:
        # Make the POST request
        response = requests.post(
            url,
            headers=headers,
            cookies=cookies,
            json=payload,
            timeout=10
        )
        
        # Return response details
        result = {
            "status_code": response.status_code,
            "success": response.status_code == 200,
            "coupon_code": coupon_code,
            "headers": dict(response.headers),
            "response": response.json() if response.content else {}
        }
        
        return result
        
    except requests.exceptions.RequestException as e:
        return {
            "error": str(e),
            "coupon_code": coupon_code,
            "success": False
        }
    except json.JSONDecodeError:
        return {
            "error": "Invalid JSON response",
            "coupon_code": coupon_code,
            "status_code": response.status_code if 'response' in locals() else None,
            "success": False
        }


def parse_coupon_response(response_data):
    """
    Parse and display coupon response in a readable format
    """
    if "error" in response_data:
        print(f"❌ Error: {response_data['error']}")
        return
    
    print("=" * 50)
    print(f"Coupon Code: {response_data.get('coupon_code', 'N/A')}")
    print(f"Status Code: {response_data.get('status_code', 'N/A')}")
    print(f"Success: {response_data.get('success', False)}")
    print("-" * 30)
    
    if response_data.get('success'):
        response_body = response_data.get('response', {})
        
        # Check for applied vouchers
        if "appliedVouchers" in response_body and response_body["appliedVouchers"]:
            voucher = response_body["appliedVouchers"][0]
            print("✅ Coupon is VALID!")
            print(f"Coupon Name: {voucher.get('name', 'N/A')}")
            print(f"Description: {voucher.get('description', 'N/A')}")
            
            # Extract discount value
            applied_value = voucher.get('appliedValue', {})
            if applied_value:
                print(f"Discount Amount: {applied_value.get('formattedValue', 'N/A')}")
                print(f"Discount Value: {applied_value.get('value', 'N/A')}")
            
            print(f"Free Shipping: {voucher.get('freeShipping', False)}")
            print(f"Voucher Code: {voucher.get('voucherCode', 'N/A')}")
        else:
            print("❌ No vouchers applied - Coupon might be invalid or expired")
        
        # Cart information
        if "code" in response_body:
            print(f"Cart Code: {response_body['code']}")
        
        # Delivery address (if any)
        if "deliveryAddress" in response_body:
            address = response_body["deliveryAddress"]
            print(f"Delivery to: {address.get('formattedAddress', 'N/A')[:50]}...")
        
        # Cart items (if any)
        if "entries" in response_body and response_body["entries"]:
            total_items = len(response_body["entries"])
            print(f"Total items in cart: {total_items}")
            
            # Calculate total value
            total_value = 0
            for item in response_body["entries"]:
                base_price = item.get("basePrice", {})
                if base_price and "value" in base_price:
                    total_value += base_price["value"]
            
            print(f"Cart total: Rs.{total_value:.2f}")
    
    else:
        print("❌ Request failed or coupon is invalid")
    
    print("=" * 50)


def batch_check_coupons(coupon_list, cookies_dict=None):
    """
    Check multiple coupons at once
    """
    results = []
    
    for coupon in coupon_list:
        print(f"\nChecking coupon: {coupon}")
        result = check_shein_coupon(coupon, cookies_dict)
        parse_coupon_response(result)
        results.append(result)
    
    return results


if __name__ == "__main__":
    # Example usage
    print("SHEIN COUPON CHECKER SCRIPT")
    print("-" * 30)
    
    # Single coupon check
    coupon_code = "SVCAWNM7XR4ORUR"  # Replace with your coupon code
    
    # Uncomment to use your own cookies
    # custom_cookies = {
    #     "sessionId": "your_session_id",
    #     "A": "your_auth_token",
    #     # ... add other necessary cookies
    # }
    
    result = check_shein_coupon(coupon_code)
    parse_coupon_response(result)
    
    # Batch check example (uncomment to use)
    # coupons_to_check = ["CODE1", "CODE2", "CODE3"]
    # batch_results = batch_check_coupons(coupons_to_check)
