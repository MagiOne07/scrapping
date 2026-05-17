import asyncio
import os
import sys
from pathlib import Path
from platform import platform
from urllib.parse import urlparse
import datetime
import json
import re
import time
import pandas as pd
import requests
from playwright.async_api import async_playwright
from requests.exceptions import Timeout, RequestException

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger


try:
    from curl_cffi.requests import get as curl_get, post as curl_post
except ImportError:
    curl_get = None
    curl_post = None  # Ensure fallback if curl_cffi is unavailable

browser_versions = [
    "chrome99", "chrome100", "chrome101", "chrome104", "chrome107", "chrome110",
    "chrome116", "chrome119", "chrome120", "chrome123",
    "chrome99_android", "edge99", "edge101", "safari15_3", "safari15_5",
    "safari17_0", "safari17_2_ios"
]
# Define the base directory of the project or a specific known folder
cwd = Path(__file__).resolve().parents[1]
class Crawler():

    def __init__(self, platform: str, region: str,crawler_path:str=None):
        self.platform = platform
        self.region = region
        self.logger = ScrapperLogger(script_name=self.platform, region=self.region)

    def normalize_text(self,text):
        text = text.lower()
        text = re.sub(r"[-_]", " ", text)
        # text = re.sub(r"\b(\w+?)(es|s)\b", r"\1", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def get_language(self, region_code):
        region_language_map = {
            "US": "en",  # United States - English
            "UK": "en",  # United Kingdom - English
            "AU": "en",  # Australia - English
            "SG": "en",  # Singapore - English
            "HK": "en",  # Hong Kong - Chinese (Cantonese)
            "AE": "en",  # United Arab Emirates - Arabic
            "FR": "en",  # France - French
            "CH": "en",  # Switzerland - German (main), could also be fr, it, or rm
            "CN": "zh",  # China - Chinese (Mandarin)
            "TW": "en",  # Taiwan - Chinese (Traditional)
            "JP": "ja",  # Japan - Japanese
            "KR": "en",  # South Korea - Korean
        }

        return region_language_map.get(region_code.upper(), "unknown")

    def get_currency(self, region_code):
        region_currency_map = {
            "US": "USD",  # United States Dollar
            "UK": "GBP",  # British Pound
            "AU": "AUD",  # Australian Dollar
            "SG": "SGD",  # Singapore Dollar
            "HK": "HKD",  # Hong Kong Dollar
            "AE": "AED",  # UAE Dirham
            "FR": "EUR",  # France (Euro)
            "CH": "CHF",  # Swiss Franc
            "CN": "CNY",  # Chinese Yuan
            "TW": "TWD",  # Taiwan Dollar
            "JP": "JPY",  # Japanese Yen
            "KR": "KRW",  # South Korean Won
        }

        return region_currency_map.get(region_code.upper(), "Unknown")

    def load_cookies_headers(self, platform, region):
        # Static headers - can be class-level or cached if reused
        headers = {
            'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'accept-language': 'en-US,en;q=0.9,gu;q=0.8',
            'cache-control': 'no-cache',
            'pragma': 'no-cache',
            'priority': 'u=0, i',
            'sec-ch-ua': '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'sec-fetch-dest': 'document',
            'sec-fetch-mode': 'navigate',
            'sec-fetch-site': 'same-origin',
            'sec-fetch-user': '?1',
            'upgrade-insecure-requests': '1',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36',
        }
        if platform=='tiffany':
            headers["x-ibm-client-id"]="b9a8bfef128b495f8f17fb3cdeba5555"
            headers["x-ibm-client-secret"]="73805214423d4AaebC96aD5581dbcf0b"

        if "burberry" in platform:
            headers = {
                'accept': 'application/json, text/plain, */*',
                'accept-language': 'en-US,en;q=0.9',
                # 'cookie': 'segment=A; segment-cookie-name=segment; optDecision=44240e56-800f-4e17-b872-1488986d274c_9849826637332; PIM-SESSION-ID=U7qXL2PaIUprpQKv; optimizelyEndUserId=oeu1749469758126r0.7993368598767778; language=en; country=SG; userPrefLanguage=en_SG; sessionId=guest.aa99706616eee04f011ae78ad6f5e2ec2ea1cd0ddce68cdba200bc6e866173a7cd718b40abfbfe1d903ff9a4bb2d5eef3c5e8a394857453b1813a0071dd1775a1b38f8c3432a9970fdf51dda404c753a5e496e28bab61892b378115634420551deb3b073ae21b2420e4644d589e7b77da26f7b13564c19b0e66936f6ffbaa7b5; personalisationSessionId=5d6ebe67-cb18-4bdf-a77a-57c32215ab22; burberryId=2a5df481-4f8a-411c-bea5-8a796a6cb52f_NULL_NULL_NULL; OptanonConsent=isGpcEnabled=1&datestamp=Mon+Jun+09+2025+17%3A23%3A39+GMT%2B0530+(India+Standard+Time)&version=202403.2.0&browserGpcFlag=1&isIABGlobal=false&hosts=&landingPath=NotLandingPage&groups=C0001%3A1%2CC0002%3A1%2CC0003%3A1%2CC0004%3A0&AwaitingReconsent=false; optimizelySession=1749470021537; AWSALB=K1z1XQouFEDhFq3hav6D12+7RRrpVVGCf2e9rPO6+YO1rZ7xM5wcKTEKer3eC9EfWqgp1Mf3AkyjSaUVwPl7p82Qx+UCAqkxwccXbIuBH1A1XCnbHAKxISM6ObZ8; AWSALBCORS=K1z1XQouFEDhFq3hav6D12+7RRrpVVGCf2e9rPO6+YO1rZ7xM5wcKTEKer3eC9EfWqgp1Mf3AkyjSaUVwPl7p82Qx+UCAqkxwccXbIuBH1A1XCnbHAKxISM6ObZ8',
                'correlation-id': '50dd0a23-d35e-474a-a611-3c6a365f0b3d',
                'dnt': '1',
                'newrelic': 'eyJ2IjpbMCwxXSwiZCI6eyJ0eSI6IkJyb3dzZXIiLCJhYyI6IjIwOTYxMjAiLCJhcCI6IjI0NDE5MjcxOCIsImlkIjoiZTI2ZDZhOTJhYjQ2ODk5NCIsInRyIjoiZDVmM2E4MDQ0YzU3MDE2MjEyNmRiZTg5YjYzYjBlYzkiLCJ0aSI6MTc0OTQ3MDIyNjA5MSwidGsiOiIzNDk1NzcifX0=',
                'priority': 'u=1, i',
                'sec-ch-ua': '"Not?A_Brand";v="99", "Chromium";v="130"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
                'sec-fetch-dest': 'empty',
                'sec-fetch-mode': 'cors',
                'sec-fetch-site': 'same-origin',
                'sec-gpc': '1',
                'traceparent': '00-d5f3a8044c570162126dbe89b63b0ec9-e26d6a92ab468994-01',
                'tracestate': '349577@nr=0-1-2096120-244192718-e26d6a92ab468994----1749470226091',
                'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
                'x-atg-burberryid': '2a5df481-4f8a-411c-bea5-8a796a6cb52f_NULL_NULL_NULL',
                'x-geo-city': 'SINGAPORE',
                'x-geo-country-code': 'SG',
                'x-newrelic-id': 'VgYOV1dRCBACUFVTDgMHUlE=',
            }
        cookies_cn = {
            "sensorsdata2015jssdkcross": "%7B%22distinct_id%22%3A%22195ad34629b13b2-0c93e93e93e93e8-26011d51-1049088-195ad34629c139e%22%2C%22first_id%22%3A%22%22%2C%22props%22%3A%7B%22%24latest_traffic_source_type%22%3A%22%E7%9B%B4%E6%8E%A5%E6%B5%81%E9%87%8F%22%2C%22%24latest_search_keyword%22%3A%22%E6%9C%AA%E5%8F%96%E5%88%B0%E5%80%BC_%E7%9B%B4%E6%8E%A5%E6%89%93%E5%BC%80%22%2C%22%24latest_referrer%22%3A%22%22%7D%2C%22identities%22%3A%22eyIkaWRlbnRpdHlfY29va2llX2lkIjoiMTk1YWQzNDYyOWIxM2IyLTBjOTNlOTNlOTNlOTNlOC0yNjAxMWQ1MS0xMDQ5MDg4LTE5NWFkMzQ2MjljMTM5ZSJ9%22%2C%22history_login_id%22%3A%7B%22name%22%3A%22%22%2C%22value%22%3A%22%22%7D%2C%22%24device_id%22%3A%22195ad34629b13b2-0c93e93e93e93e8-26011d51-1049088-195ad34629c139e%22%7D",
            "acw_tc": "1a0c380c17429751502851961e00ab3fd447afd701216e11d6e2ceb47ac23a",
            "guest_token": "{%22value%22:%22yG6TjciXENooobtS4uhxSkI37d3XRNoo%22}",
            "PHPSESSID": "071113d9da8a8ec78804feaf78f22f55",
            "tfstk": "gKhIvrT6dMjQV5si-HLa5Rqu_QNW00O2waa-o4CFyWFd2g3YbXkE4vk5NliuUkKH-UOSfmwLLe0rfLiqovPr4e2JwlosL8PpE8FS2mNrLurE17isDJUrL47nImuATXJ3a_N3Z7K20IRV-2Vuwr7_VTEnWV4J7y3LDKxTZ7K2bIRq-2VomfS9OQg95zzzJ_n8yNFTjrq8wkeRXOUYXuF-27LsWl48wun8wjuG1Pfgb2TLFLy9-yrxJl1RNG4Qpod0f_C-1ys4D2pcw_h_RJGk4jormJk-o-cEPQ1gTqMT6zGkkTZ7hYhU6XK9MR2-6cUtYUWu5Yg-iW2hz_obO0wx9R_RGqFLb5atMUW0bfZE2Xw9uswz6jyY9AJMY8PQl0hnAa1-DVuqtRcWcGEoLrVTPbYAFuwR4gf4cJr5FNwcNPZ25F6lELXpc_TVXO5QpP4a0FT13ewLSPZ25F6lEJUgSZ865t8C.",
            "ssxmod_itna": "Yq0xgDuD0DnDcDU2xjxBPqeTPqOqqnemx2+bcmuKDs7fDpxBKidDaxQacQRbcGRD53YDOpiekiQORfie8EmEqqKFE0Sp3DU4i82iQA4h3D44GTDt4DTD34DYDixib2DiydDjxGPynXw5tDm4GWCLKDi4D+Cq=DmqG0DDtDiwdDKqGgCk+s+TxD0Txra73t3QrU8lPdLqhe2DqyD0tQxBd5faxy+nFCaGXe1P9xHx=Dzu7DtqXHSdKdx0pBldXxZhhaKGh3tEG3CD3QtGxPW8MxIGxYY4ePn7DeWsDQWGemnDsUxDfonBeKeD",
            "ssxmod_itna2": "Yq0xgDuD0DnDcDU2xjxBPqeTPqOqqnemx2+bcmqikfq7YODl2GBDj4+6dQFCtKKki+1qA6H2zhLBiYSWCCYhv5veqidxh4guDjqj6Zk7ke0IdL=LHOizBcom=s13nccP+PVMk+hsjQj8utj+dY/CT0eXfXl7qieNeL+Cj=oOWv3ul6sCjuyDuN048UGY1QACDd6f3KA4+xPb3TQW66Cj3tvmbAlI4q2QBACKfYo=WRGezAGUOYAY9c=pKjvxeqKm/bTqQ=4X4jf5TlLRhl9YNC=oVIA2m7aD7QOx7=DeTFP+7+zW7DZOi9DRDiGDD==="
        }

        headers_cn = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "accept-language": "en-US,en;q=0.9",
            "cache-control": "max-age=0",
            "if-none-match": "\"56d7e-shYwfdscrDlGxB1eAAGIMaZgUXk\"",
            "priority": "u=0, i",
            "sec-ch-ua": "\"Chromium\";v=\"134\", \"Not:A-Brand\";v=\"24\", \"Google Chrome\";v=\"134\"",
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": "\"Windows\"",
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "same-origin",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
            # "cookie": "sensorsdata2015jssdkcross=%7B%22distinct_id%22%3A%22195ad34629b13b2-0c93e93e93e93e8-26011d51-1049088-195ad34629c139e%22%2C%22first_id%22%3A%22%22%2C%22props%22%3A%7B%22%24latest_traffic_source_type%22%3A%22%E7%9B%B4%E6%8E%A5%E6%B5%81%E9%87%8F%22%2C%22%24latest_search_keyword%22%3A%22%E6%9C%AA%E5%8F%96%E5%88%B0%E5%80%BC_%E7%9B%B4%E6%8E%A5%E6%89%93%E5%BC%80%22%2C%22%24latest_referrer%22%3A%22%22%7D%2C%22identities%22%3A%22eyIkaWRlbnRpdHlfY29va2llX2lkIjoiMTk1YWQzNDYyOWIxM2IyLTBjOTNlOTNlOTNlOTNlOC0yNjAxMWQ1MS0xMDQ5MDg4LTE5NWFkMzQ2MjljMTM5ZSJ9%22%2C%22history_login_id%22%3A%7B%22name%22%3A%22%22%2C%22value%22%3A%22%22%7D%2C%22%24device_id%22%3A%22195ad34629b13b2-0c93e93e93e93e8-26011d51-1049088-195ad34629c139e%22%7D; acw_tc=1a0c380c17429751502851961e00ab3fd447afd701216e11d6e2ceb47ac23a; guest_token={%22value%22:%22yG6TjciXENooobtS4uhxSkI37d3XRNoo%22}; PHPSESSID=071113d9da8a8ec78804feaf78f22f55; tfstk=gKhIvrT6dMjQV5si-HLa5Rqu_QNW00O2waa-o4CFyWFd2g3YbXkE4vk5NliuUkKH-UOSfmwLLe0rfLiqovPr4e2JwlosL8PpE8FS2mNrLurE17isDJUrL47nImuATXJ3a_N3Z7K20IRV-2Vuwr7_VTEnWV4J7y3LDKxTZ7K2bIRq-2VomfS9OQg95zzzJ_n8yNFTjrq8wkeRXOUYXuF-27LsWl48wun8wjuG1Pfgb2TLFLy9-yrxJl1RNG4Qpod0f_C-1ys4D2pcw_h_RJGk4jormJk-o-cEPQ1gTqMT6zGkkTZ7hYhU6XK9MR2-6cUtYUWu5Yg-iW2hz_obO0wx9R_RGqFLb5atMUW0bfZE2Xw9uswz6jyY9AJMY8PQl0hnAa1-DVuqtRcWcGEoLrVTPbYAFuwR4gf4cJr5FNwcNPZ25F6lELXpc_TVXO5QpP4a0FT13ewLSPZ25F6lEJUgSZ865t8C.; ssxmod_itna=Yq0xgDuD0DnDcDU2xjxBPqeTPqOqqnemx2+bcmuKDs7fDpxBKidDaxQacQRbcGRD53YDOpiekiQORfie8EmEqqKFE0Sp3DU4i82iQA4h3D44GTDt4DTD34DYDixib2DiydDjxGPynXw5tDm4GWCLKDi4D+Cq=DmqG0DDtDiwdDKqGgCk+s+TxD0Txra73t3QrU8lPdLqhe2DqyD0tQxBd5faxy+nFCaGXe1P9xHx=Dzu7DtqXHSdKdx0pBldXxZhhaKGh3tEG3CD3QtGxPW8MxIGxYY4ePn7DeWsDQWGemnDsUxDfonBeKeD; ssxmod_itna2=Yq0xgDuD0DnDcDU2xjxBPqeTPqOqqnemx2+bcmqikfq7YODl2GBDj4+6dQFCtKKki+1qA6H2zhLBiYSWCCYhv5veqidxh4guDjqj6Zk7ke0IdL=LHOizBcom=s13nccP+PVMk+hsjQj8utj+dY/CT0eXfXl7qieNeL+Cj=oOWv3ul6sCjuyDuN048UGY1QACDd6f3KA4+xPb3TQW66Cj3tvmbAlI4q2QBACKfYo=WRGezAGUOYAY9c=pKjvxeqKm/bTqQ=4X4jf5TlLRhl9YNC=oVIA2m7aD7QOx7=DeTFP+7+zW7DZOi9DRDiGDD===",
        }

        headers_pdp = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "accept-language": "en-US,en;q=0.9",
            "cache-control": "max-age=0",
            "if-none-match": "\"46044-bMUM5rxlhTJwmMI8TzuaZSsKv/E\"",
            "priority": "u=0, i",
            "sec-ch-ua": "\"Chromium\";v=\"134\", \"Not:A-Brand\";v=\"24\", \"Google Chrome\";v=\"134\"",
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": "\"Windows\"",
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "same-origin",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
            "cookie": "sensorsdata2015jssdkcross=%7B%22distinct_id%22%3A%22195ad34629b13b2-0c93e93e93e93e8-26011d51-1049088-195ad34629c139e%22%2C%22first_id%22%3A%22%22%2C%22props%22%3A%7B%22%24latest_traffic_source_type%22%3A%22%E7%9B%B4%E6%8E%A5%E6%B5%81%E9%87%8F%22%2C%22%24latest_search_keyword%22%3A%22%E6%9C%AA%E5%8F%96%E5%88%B0%E5%80%BC_%E7%9B%B4%E6%8E%A5%E6%89%93%E5%BC%80%22%2C%22%24latest_referrer%22%3A%22%22%7D%2C%22identities%22%3A%22eyIkaWRlbnRpdHlfY29va2llX2lkIjoiMTk1YWQzNDYyOWIxM2IyLTBjOTNlOTNlOTNlOTNlOC0yNjAxMWQ1MS0xMDQ5MDg4LTE5NWFkMzQ2MjljMTM5ZSJ9%22%2C%22history_login_id%22%3A%7B%22name%22%3A%22%22%2C%22value%22%3A%22%22%7D%2C%22%24device_id%22%3A%22195ad34629b13b2-0c93e93e93e93e8-26011d51-1049088-195ad34629c139e%22%7D; staff_id={%22value%22:%22%22}; guest_token={%22value%22:%22BtRTSwoke7uuzMVHpjq8SulPjDBjJlFC%22}; PHPSESSID=89ea64ca38969a4ef8700ef4b3af061b; acw_tc=1a0c384d17431815999035639e012c7b5198ffb42d9c0c5b0a953e0246b1b0; ssxmod_itna=iq+xRDcDyD9DBAQ3GHpor=DuiC7qDQNYT8HDlri4WKGkD6DWP0WTX88GThoGivYDO+GKKQtc0rf+5rDY5vvDoZReDHxY6F8QQ22eDxx0oD5xGoDPxDeDADYEFDAkPD9D0+8BuEuKGWDbr67DDoDYb=RDitD4qDBDD=jD7QDIT=K4E=iDDNilemv0Y04232amQt=3mD4WqDMAeGXiYFiWLrOEPel3WaFVMeRDB=hxBQSFoXFmeDH8TXS/kvxt2GxIi5q/4hpS0Exe+hL=iCPG0oPDhG1n7GYYDevC7YjL4eDGb51niD==; ssxmod_itna2=iq+xRDcDyD9DBAQ3GHpor=DuiC7qDQNYT8D6O440vo07LDLxY93YxitCfe784D==; tfstk=gqmnLvqmv2zC03lA9frBkNX4Uy8TA9Z7tbI8wuFy75P196IKU7jo1X4-JYRIrfmrfzgSU77ZQDmfzLzW8VVan4MIZY9QU7lrZ73pWnHIduZyMbxvDva3zqmoxu5-QkwR8KEj0nHIdOSW6CuMD_fhueMUabzU7lyQ_gSUUbSa75w7U6yPYdDa15SFYwzPbRy03J5EauJiQ5wz47lSN9PQkPow_i8tvPy3Cc23-SkwfgjrjiU3gvPG4_mgKHNqL5jP4WCSenHipBjjBkimi-hpbMcmUxgzS0fwi7iiQDurC6vamA0tky0MTgVtv5axYoXyYAq3troguTjxgADrkPm93nZ3YWu8AYBD9Amn9viieT7axk3goDq2c6P-WxmuE0OWjjDrh4ziq6jPJN72CoS7QLnNPaaUCRVYHaDCYzGc4gJMIZ778RwEUdvGPaaUCRVvIdb0Nyy_LY5.."
        }

        cookie_path = Path(f'{cwd}/configs/cookies/{platform}.json')
        try:
            with cookie_path.open('r', encoding='utf-8') as f:
                cookies = json.load(f)
                if 'celine' in platform:
                    return cookies.get(region, {}), headers, cookies_cn, headers_cn, headers_pdp
                return cookies.get(region, {}), headers
        except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
            self.logger.error(f"[CookieLoader] Error loading cookies for platform='{platform}', region='{region}': {e}")
            raise

    def get_base_url(self, url: str) -> str:
        """
        Extracts and returns the base URL (scheme + netloc) from a given URL.

        Args:
            url (str): Full URL to parse.

        Returns:
            str: Base URL in the format 'scheme://netloc'.
        """
        if 'bulgari' in url:
            parsed_url = urlparse(url)
            return f"{parsed_url.scheme}://{parsed_url.netloc}{'/'.join(parsed_url.path.split('/')[:-1])}/"
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}"

    def extract_json_data(self,response, xpath_query):
        """
        Extracts JSON data from the response using an XPath query.

        Parameters:
            response (parsel.Selector): The response to extract data from.
            xpath_query (str): The XPath query to find the required JSON data.

        Returns:
            dict | None: Returns parsed JSON data or None if not found.
        """
        json_data = response.xpath(xpath_query).get()
        if json_data:
            try:
                return json.loads(json_data)
            except json.JSONDecodeError as e:
                self.logger.error(f"JSON decode error: {e}")
        return None

    def read_input_file(self, platform: str):
        """
        Reads input URLs from a JSON file specific to the given platform.

        Args:
            platform (str): Platform name used to locate the input file.

        Returns:
            dict or list: Parsed JSON content (depending on file structure), or None on failure.
        """
        file_path = Path(f'{cwd}/input_files/{platform}_categories.json')
        try:
            with file_path.open('r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
            self.logger.error(f"[InputReader] Failed to read {file_path}: {e}")
            return None

    def load_params(self,platform,region):
        try:
            file_path=Path(f'{cwd}/input_files/{platform}_params.json')
            with file_path.open( 'r',encoding='utf-8') as f:
                params = json.load(f)
                return params.get(region, {})
        except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
            self.logger.error(f"[InputReader] Failed to read {file_path}: {e}")
            return None

    async def capture_request_response(self,url: str):
        async with async_playwright() as p:
            browser = await p.webkit.launch(headless=True)
            context = await browser.new_context()
            page = await context.new_page()
            token = None

            async def intercept_response(response):
                nonlocal token  # Use the outer function's variable for token
                target_url = "https://www.bulgari.com/mobify/slas/private/shopper/auth/v1/organizations/f_ecom_bcsg_prd/oauth2/token"
                if response.url == target_url:
                    print("\n[+] Captured Request URL:", response.url)
                    try:
                        json_response = await response.json()
                        # Capture the access token from the response
                        token = json_response.get('access_token', None)
                        if token:
                            print("[+] Access Token:", token)
                    except Exception as e:
                        print("[-] Failed to parse response JSON:", e)

            page.on("response", intercept_response)
            await page.goto(url)
            await asyncio.sleep(5)
            await browser.close()
            return token

    def fetch_product_ids(self,page_number, headers, Params,region, max_retries=5, backoff_factor=2, timeout=50):
        # get_base_url
        print()
        if region=='cn' or Params[0]['locale'] == 'fr-ch' or Params[0]['locale'] == 'en-hk' or Params[0]['locale'] == 'zh-tw':
            if region=='cn':
                url = f'https://www.bulgari.cn/rest/zh_cn/V4/catalog/layer?identifier=jewelry%2Fby-category&page={page_number}&pageSize=24&sort&sortDir&platform=pc'
            else:
                url = f"https://www.bulgari.com/{Params[0]['locale'].lower()}/searchupdategrid?cgid=74336&start={page_number}&sz=100"
            headers = {
                'Upgrade-Insecure-Requests': '1',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
                'sec-ch-ua': '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
            }
            retry = 0
            while retry <= max_retries:
                try:
                    print(f"Fetching page {page_number}, attempt {retry + 1}/{max_retries + 1}")
                    response = requests.get(url, headers=headers, timeout=timeout)
                    response.raise_for_status()
                    if response.status_code == 200:
                        print(f"Page {page_number} fetched successfully.")
                        return response.text
                    else:
                        print(f"Unexpected status code {response.status_code} on attempt {retry + 1}: {response.text}")
                except Timeout:
                    print(f"Timeout occurred on attempt {retry + 1}. Retrying...")
                except RequestException as e:
                    print(f"Request failed on attempt {retry + 1}: {e}. Retrying...")
        else:
            url = f"https://www.bulgari.com/mobify/proxy/api/search/shopper-search/v1/organizations/f_ecom_bcsg_prd/product-search?siteId={Params[0]['siteId']}&refine={Params[0]['refine']}&sort={Params[0]['sort']}&locale={Params[0]['locale']}&offset={page_number}&limit=100"
            retry = 0
            while retry <= max_retries:
                try:
                    print(f"Fetching page {page_number}, attempt {retry + 1}/{max_retries + 1}")
                    response = requests.get(url, headers=headers, timeout=timeout)
                    response.raise_for_status()
                    if response.status_code == 200:
                        print(f"Page {page_number} fetched successfully.")
                        return json.loads(response.text)
                    else:
                        print(f"Unexpected status code {response.status_code} on attempt {retry + 1}: {response.text}")
                except Timeout:
                    print(f"Timeout occurred on attempt {retry + 1}. Retrying...")
                except RequestException as e:
                    print(f"Request failed on attempt {retry + 1}: {e}. Retrying...")

                # Exponential backoff between retries
                if retry < max_retries:
                    retry += 1
                    sleep_time = backoff_factor ** retry
                    print(f"Retrying in {sleep_time} seconds...")
                    time.sleep(sleep_time)
        print(f"Failed to fetch product IDs after {max_retries + 1} attempts.")
        return None

    def export_listing_file(self, platform: str, region: str, all_links: list):
        """
        Exports a list of links to a JSON file under the listing directory.

        Args:
            platform (str): Platform name (used in filename).
            region (str): Region name (used in filename).
            all_links (list): List of links to export.

        Returns:
            None
        """
        output_path = Path(f'{cwd}/input_files/listing/{platform}_links_{region}.json')
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)  # Ensure directory exists
            with output_path.open('w', encoding='utf-8') as f:
                json.dump(all_links, f, indent=4)
            self.logger.info(f"Saved {len(all_links)} links to {output_path}")
        except (OSError, TypeError) as e:
            self.logger.error(f"Error saving links to {output_path}: {e}")

    def pagesave_json(self, response, platform: str, region: str, page_hash: str, crawler_type: str):
        """
        Saves the HTML response to a structured file path based on date, platform, region, and crawler type.

        Args:
            response: The HTTP response object (should have .text).
            platform (str): Platform name (e.g., 'prada').
            region (str): Region name (e.g., 'us').
            page_hash (str): Unique hash to name the file.
            crawler_type (str): Crawler category (e.g., 'pl', 'pdp').

        Returns:
            None
        """
        date_str = datetime.datetime.today().strftime("%Y%m%d")
        base_dir = Path(f'{cwd}/pages/{date_str}/{platform}_{crawler_type}/{region}')
        base_dir.mkdir(parents=True, exist_ok=True)
        file_path = base_dir / f"{page_hash}.json"
        file_path.write_text(json.dumps(response, ensure_ascii=False, indent=2), encoding='utf-8')

    def fetch_page(self, **kwargs):
        """
        Fetches a web page using either requests or curl_cffi (with impersonation), supporting both GET and POST methods.

        Args:
            url (str): The URL to fetch.
            headers (dict): Headers to send with the request.
            method (str): The HTTP method to use ('GET' or 'POST').
            data (dict): The data to send with a POST request (optional).
            cookies (dict): Cookies to send with the request (optional).
            use_impersonate (bool): Whether to use browser impersonation (via curl_cffi).

        Returns:
            Response: The HTTP response object.
        """
        # Retrieve the arguments passed via kwargs
        url = kwargs.get("url")
        headers = kwargs.get("headers",None)
        method = kwargs.get("method", "GET")  # Default to GET
        data = kwargs.get("data", None)
        cookies = kwargs.get("cookies", None)
        use_impersonate = kwargs.get("use_impersonate", False)
        proxies = kwargs.get("proxies", None)
        max_retries = 10
        retry_delay = 1  # Initial backoff delay in seconds

        # Ensure impersonate logic only runs if curl_cffi is available
        if use_impersonate and not curl_get and not curl_post:
            self.logger.warning("curl_cffi is not available, falling back to requests module.")
            use_impersonate = False

        # Method selection for GET or POST
        method_func = None
        if method.upper() == "GET":
            method_func = curl_get if use_impersonate else requests.get
        elif method.upper() == "POST":
            method_func = curl_post if use_impersonate else requests.post
        else:
            self.logger.error(f"Unsupported HTTP method: {method}")
            raise ValueError(f"Unsupported HTTP method: {method}")

        for attempt in range(1, max_retries + 1):
            try:
                # Handle cookies and POST data for requests

                request_kwargs = {
                    "url": url,
                    "headers": headers,
                    "timeout": 90,
                }

                # Optional values only passed if defined
                if cookies:
                    request_kwargs["cookies"] = cookies
                if proxies:
                    request_kwargs["proxies"] = proxies
                    request_kwargs["verify"] = False
                else:
                    request_kwargs["verify"] = None

                # Method-specific logic
                if method.upper() == "POST":
                    if "cartier" in url:
                        request_kwargs["data"] = data
                    else:
                        request_kwargs["json"] = data
                else:
                    if data:
                        request_kwargs["params"] = data

                # Execute the request
                response = method_func(**request_kwargs)
                response.raise_for_status()
                return response
            except Timeout as e:
                self.logger.error(f"Attempt {attempt} failed for {url}: {e}")
                if attempt < max_retries:
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    self.logger.error(f"All {max_retries} attempts failed for {url}. Giving up.")
                    return
            except Exception as e:
                self.logger.error(f"Attempt {attempt} failed for {url}: {e}")
                if response.status_code==404:
                    self.logger.error(f"Status 404 for {url}.")
                    return response
                elif attempt < max_retries:
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    self.logger.error(f"All {max_retries} attempts failed for {url}. Giving up.")
                    return

    def fetch_page_loewe(self, **kwargs):
        """
        Fetches a web page using either requests or curl_cffi (with impersonation), supporting both GET and POST methods.

        Args:
            url (str): The URL to fetch.
            headers (dict): Headers to send with the request.
            method (str): The HTTP method to use ('GET' or 'POST').
            data (dict): The data to send with a POST request (optional).
            cookies (dict): Cookies to send with the request (optional).
            use_impersonate (bool): Whether to use browser impersonation (via curl_cffi).

        Returns:
            Response: The HTTP response object.
        """
        # Retrieve the arguments passed via kwargs

        url = kwargs.get("url")
        headers = kwargs.get("headers", None)
        method = kwargs.get("method", "GET")  # Default to GET
        data = kwargs.get("data", None)
        cookies = kwargs.get("cookies", None)
        use_impersonate = kwargs.get("use_impersonate", False)
        category = kwargs.get("category")
        region = kwargs.get("region")

        offset = 0
        limit = 200
        params = {}
        try:
            if region == 'jp':
                site_id = "JPA"
            else:
                site_id = url.split('com/')[1].split('/')[0].upper()
            params = {
                # 'siteId': 'LOE_USA',
                'siteId': f'LOE_{site_id}',
                'refine': [
                    'htype=set|variation_group',
                    'price=(0.01..1370000000)',
                    f'cgid={category}',
                    f'c_LW_custom_level={category}',
                ],
                'currency': self.get_currency(region),
                # 'locale': 'en-US',
                'offset': str(offset),
                'limit': str(limit),
                'c_expanded': 'true',
                # 'c_isRedesign': 'true',
                'c_isSaUserType': 'false',
                'c_countryCode': region.upper(),
            }
        except:
            if not ".cn" in url:
                print("SiteID not found..")
                return

        max_retries = 5
        retry_delay = 1  # Initial delay in seconds
        for attempt in range(max_retries):
            try:
                if 'cn' in region:
                    params = {
                        'limit': '3500',
                    }
                    response = requests.get(
                        'https://www.loewe.com.cn/rest/cn/V1/applet/boutiquerecommendation',
                        params=params,
                        cookies=cookies,
                        headers=headers,
                    )
                else:
                    params['offset'] = str(offset)
                    params['limit'] = str(limit)
                    params['refine'][2] = f'cgid={category}'
                    params['refine'][3] = f'c_LW_custom_level={category}'
                    response = requests.get(
                        'https://www.loewe.com/mobify/proxy/api/search/shopper-search/v1/organizations/f_ecom_bbpc_prd/product-search',
                        params=params,
                        headers=headers,
                    )

                response.raise_for_status()  # Raise HTTP errors
                return response

            except Exception as e:
                self.logger.error(f"Attempt {attempt + 1} failed for {url}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)  # Wait before retrying
                    retry_delay *= 2  # Exponential backoff
                else:
                    self.logger.error(f"All {max_retries} attempts failed for {url}. Giving up.")

    def pagesave(self, response, platform: str, region: str, page_hash: str, crawler_type: str):
        """
        Saves the HTML response to a structured file path based on date, platform, region, and crawler type.

        Args:
            response: The HTTP response object (should have .text).
            platform (str): Platform name (e.g., 'prada').
            region (str): Region name (e.g., 'us').
            page_hash (str): Unique hash to name the file.
            crawler_type (str): Crawler category (e.g., 'pl', 'pdp').

        Returns:
            None
        """
        date_str = datetime.datetime.today().strftime("%Y%m%d")
        base_dir = Path(f'{cwd}/pages/{date_str}/{platform}_{crawler_type}/{region}')
        base_dir.mkdir(parents=True, exist_ok=True)
        file_path = base_dir / f"{page_hash}.html"
        file_path.write_text(response.text, encoding='utf-8')

    def clean_text(self,text):
        """Remove HTML tags and extra spaces from text."""
        if isinstance(text, list):  # Check if input is a list
            return list(map(self.clean_text, text))  # Apply function recursively
        if not isinstance(text, str):
            self.logger.warning(f"Expected string in clean_text, got {type(text)}. Returning empty string.")
            return ""
        text = re.sub(r'<[^>]+>', '', text)  # Remove HTML tags
        text = text.replace('&amp', '&') \
            .replace(r'\n', ' ').replace(r'\u00e9', 'e').replace(r'\u2013', '-') \
            .replace(r'\u2019', "'").replace('&gt', '') \
            .replace('&nbsp', ' ').replace("\xa0", " ")
        text = text.replace('\\r', '')
        text = re.sub(r'\s+', ' ', text).strip()  # Normalize whitespace
        return text

    def validate_input_files(self, platform: str, region: str):
        """
        Validate the existence of required input files for a given platform and region.

        Args:
            platform (str): Platform name used in the links file path.
            region (str): Region name used in the links file path.

        Returns:
            tuple[Path | None, Path | None]: Tuple of (links_file_path, materials_file_path) or (None, None) if any file is missing.
        """
        links_file = Path(f'{cwd}/input_files/listing/{platform}_links_{region}.json')
        materials_file = Path(f'{cwd}/configs/materials/{platform}_materials.json')
        missing = []
        if not links_file.exists():
            self.logger.error(f"Links file not found: {links_file}")
            missing.append('links')

        if not materials_file.exists():
            materials_file = Path(f'{cwd}/configs/materials/materials.json')
            if not materials_file.exists():
                self.logger.error(f"Materials file not found: {materials_file}")
                missing.append('materials')

        if missing:
            return None, None

        return links_file, materials_file

    def read_material_links_file(self, materials_file: Path, links_file: Path):
        """
        Reads material and link data from the specified JSON files.

        Args:
            materials_file (Path): Path to the materials JSON file.
            links_file (Path): Path to the links JSON file.

        Returns:
            tuple[dict, dict]: A tuple containing the materials data and the links data.

        Raises:
            SystemExit: Exits the program if any file cannot be read.
        """

        def load_json(file_path: Path, label: str):
            try:
                with file_path.open('r', encoding='utf-8') as f:
                    return json.load(f)
            except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
                self.logger.error(f"Error loading {label} from {file_path}: {e}")
                exit(1)

        materials_data = load_json(materials_file, "materials data")
        links_data = load_json(links_file, "links")
        return materials_data, links_data

    def file_export(self, platform: str, region: str, data_list: list):
        """
        Exports product data to both Excel and JSON formats, organized by platform, region, and date.

        Args:
            platform (str): The platform name (e.g., "prada").
            region (str): The region name (e.g., "us").
            data_list (list): List of dictionaries containing product data.

        Returns:
            None
        """
        try:
            date_str = datetime.datetime.today().strftime("%Y%m%d")
            output_dir = Path(f'{cwd}/output_files/{platform}/{region}/{date_str}')
            output_dir.mkdir(parents=True, exist_ok=True)

            output_filename = output_dir / f"{platform}_product_{region}_{date_str}"

            df = pd.DataFrame(data_list)
            desired_columns = [
                "date", "brand", "category", "country", "language", "product_url",
                "product_name", "product_code", "price", "currency", "subcategory",
                "material", "color", "diamonds", "diamond_carats", "gemstone",
                "size", "product_image_url", "product_description_1",
                "product_description_2", "product_description_3"
            ]
            if platform.lower()=='bulgari':
                df_temp = df.drop('date', axis=1).applymap(lambda x: str(x))
                df = df[~df_temp.duplicated()]
            df.loc[df['price'] == '', 'price'] = 'N/A'
            df.loc[df['currency'] == '', 'currency'] = 'N/A'
            df = df.reindex(columns=desired_columns)
            # Automatically fills missing columns with NaN
            df.to_excel(f"{output_filename}.xlsx", index=False)
            # Clean up for JSON export
            df = df.replace({pd.NA: None, "": None})
            df=df.replace("NULL",None)
            df=df.replace("Null",None)
            df = df.replace({pd.NA: None, "": None})
            data = df.to_dict(orient='records')
            with output_filename.with_suffix('.json').open('w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Data saved to {output_filename}.xlsx and .json")
        except Exception as e:
            self.logger.error(f"Error saving data for {platform} - {region}: {e}")

    async def capture_request_with_auth(self,url: str):
        async with async_playwright() as p:
            browser = await p.webkit.launch(headless=True)
            context = await browser.new_context()
            page = await context.new_page()

            headers_with_auth = {}
            captured_auth = None
            found = False

            async def handle_request(request):
                nonlocal captured_auth, headers_with_auth, found
                if found:
                    return  # skip if already found

                req_headers = request.headers
                if 'authorization' in req_headers:
                    captured_auth = req_headers['authorization']
                    headers_with_auth = dict(req_headers)
                    found = True
                    print(f"[+] Found Authorization: {captured_auth}")

            page.on("request", handle_request)

            await page.goto(url)
            await asyncio.sleep(5)

            cookies = await context.cookies()
            cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}

            await browser.close()

            return cookies_dict, headers_with_auth, captured_auth

    async def capture_response_cookies_header(self,url: str):
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context()
            page = await context.new_page()

            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=180000)
                await asyncio.sleep(3)

                # Get CSRF token from meta tag
                element = page.locator('//meta[@name="csrf-token"]').first
                csrf_token = await element.get_attribute("content")

                cookies = await context.cookies()
                cookie_dict = {cookie['name']: cookie['value'] for cookie in cookies}

            except Exception as e:
                print(f"[!] Error occurred: {e}")
                cookie_dict, csrf_token = {}, None

            await browser.close()
            return cookie_dict, csrf_token

    async def main_fun(self):
        url = "https://www.cartier.cn/jewellery/collection/for-women"
        cookies, csrf_token = await self.capture_response_cookies_header(url)

        if cookies and "cartier_session" in cookies:
            return cookies["cartier_session"], csrf_token
        else:
            return None, csrf_token or None