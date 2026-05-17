import requests
import datetime
import concurrent.futures
import re
from queue import Queue
from lxml import html
import os
import logging
import argparse
from dotenv import load_dotenv
import sys

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Qeelin.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Qeelin')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()

def parse_material_data(html_content, description, data, materials_data, region):
    """
    Parses the material-related information from HTML content and updates the provided data dictionary.

    This function is designed to extract materials, gemstones, and diamond-related attributes,
    accurately deciphering data present in script tags or the description text. The resultant
    parsed information adds supplementary metadata to the supplied data dictionary.

    Args:
        html_content: lxml.etree._Element
            Parsed HTML content to extract material and diamond details.
        description: str
            String description possibly containing material and gemstone information.
        data: dict
            Data dictionary that will be updated with parsed material details.
        materials_data: dict
            Metadata containing materials, stones, colors for reference lookup.
        region: str
            Region indicator used for parsing regional-specific content.

    Raises:
        Exception: Logs and handles general errors when parsing material data.
    """



    result = {
        "material": [],
        "diamonds": "",
        "diamond_carats": [],
        "gemstones": [],
        "color":[]

    }
    try:
        for metal in materials_data["metals"]:
            # Allow an optional space before ANY non‑ASCII block (Japanese Kanji/Kana or Korean Hangul)
            metal_pattern = re.compile(
                rf'('
                rf'\d+K\s*{re.escape(metal)}'    # e.g. “18K Rose Gold” or “18K 로즈골드”
                rf'|'                             
                rf'\d+K\s*[ァ-ンー一-龥\uac00-\ud7a3]+'  # e.g. “18Kローズゴールド”, “18K 로즈골드”, or “18K로즈골드”
                rf')',
                re.IGNORECASE
            )


            match = metal_pattern.search(description)
            if match:
                result["material"] = [match.group(0)]  # Use the full matched string (e.g., "18K Rose Gold")
                break
            elif metal.lower() in description.lower():
                result["material"] = [metal]  # Fallback to just the metal name if no prefix is found
                break

        color_list = []
        for color in materials_data["color"][f"{region}"]:
            if color.lower() in description.lower():
                color_list.append(color)
        result['color'] = color_list

        # Extract gemstones from the description
        gemstones_found = []

        if region == 'cn':
            # Simplified Chinese branch

            # Match only simplified stone names
            for stone in materials_data["stones"][f"{region}"]:
                if stone.lower() in description.lower():
                    gemstones_found.append(stone)

            # Extract “约X克拉” using simplified characters
            for gem in gemstones_found:
                pat = (
                    rf"{re.escape(gem)}.*?[（(]\s*约\s*([\d\.]+)\s*克拉\s*[）)]"
                )
                carat_matches = re.findall(pat, description)
                if carat_matches:
                    unique = sorted(set(carat_matches), key=float)
                    result["gemstones"].append({gem: " | ".join(unique)})
                else:
                    result["gemstones"].append({gem: None})

        else:
            desc_lower = description.lower()
            # 1) Find which stones appear
            for stone in materials_data["stones"][region]:
                if stone.lower() in desc_lower:
                    gemstones_found.append(stone)

            # 2) Extract carats per stone
            for gem in gemstones_found:
                pat = re.compile(
                    rf"{re.escape(gem)}.*?"
                    r"(?:of\s*)?"
                    r"(?:approx(?:\.|imately)?\s*)?"
                    r"(\d+(?:\.\d+)?)"
                    r"(?:\s*-\s*(\d+(?:\.\d+)?))?"
                    r"\s*(?:ct|carat)s?",
                    re.IGNORECASE
                )

                raw_matches = pat.findall(description or "")
                carats = []
                for first, second in raw_matches:
                    carats.append(first)
                    if second:
                        carats.append(second)

                if carats:
                    # unique and sorted numerically
                    unique = sorted(set(carats), key=lambda x: float(x))
                    result["gemstones"].append({gem: " | ".join(unique)})
                else:
                    result["gemstones"].append({gem: None})

            # Extract diamonds
        diamond_list = ['diamond','diamonds', 'ダイヤモンド', '다이아몬드', '美鑽', 'diamin_ist', '美钻', '钻石','鑽石']
        if any(word in (description or "").lower() for word in diamond_list):
            result["diamonds"] = True
        else:
            result["diamonds"] = False

        if region == 'cn':
            diamond_pattern = (
                r'(?:明亮(?:式)?切割圆形美钻|圆形美钻|美钻|钻石)'
                r'\d*颗?'
                r'[（(]?'
                r'(?:约重|约)?\s*'
                r'([\d\.]+)\s*克拉'
                r'[）)]?'
            )

        else:
            diamond_pattern = re.compile(
                r'(?:diamond|diamonds).*?'           # “diamond(s)” then anything…
                r'(?:of\s*)?'                        # optional “of ”
                r'(?:approx(?:\.|imately)?\s*)?'     # optional “approx.” or “approximately”
                r'(\d+(?:\.\d+)?)\s*(?:ct|carat)s?'  # Group 1 + its “ct”
                r'(?:\s*-\s*'                        # then a hyphen…
                r'(\d+(?:\.\d+)?)(?:\s*(?:ct|carat)s?)'  # Group 2 + its “ct”
                r')?',                               # Group 2 is optional
                re.IGNORECASE
            )
        # Extract diamond carats

        carats_match = re.findall(diamond_pattern, description)
        flat_carats = []
        for first, second in carats_match:
            flat_carats.append(first)
            if second:
                flat_carats.append(second)

        # If you want unique & sorted:
        flat_carats = sorted(set(flat_carats), key=lambda x: float(x))

        result["diamond_carats"] = flat_carats

        # Update the data dictionary
        data.update(result)

    except Exception as e:
        logging.error(f"Error parsing material data: {e}")



def parse_data(response, materials_data, region, token, platform):
    
    try:
        html_content = html.fromstring(response.text)
        product_code_2 = html_content.xpath('//product-details/@product_code')
        product_code_1 = product_code_2[0]
        product_url = html_content.xpath('//meta[@property="og:url"]/@content')
        product_url=product_url[0]

        if region == 'fr':
            product_url = product_url.replace('/en/','/fr/')
        elif region in ['tw', 'hk']:
            product_url = product_url.replace('/en/','/tc/')
        elif region == 'jp':
            product_url = product_url.replace('/en/','/jp/')
        elif region == 'kr':
            product_url = product_url.replace('/en/','/kr/')
        else:
            product_url = product_url


        # 1) Define all your region‐specific translations in one place:
        TRANSLATIONS = {
            "accessories": {
                "jp": "アクセサリー",
                "kr": "악세서리",
                "cn": "配饰",
                "tw": "配件",
                "hk": "配件",
                "fr": "accessoires",
                "default": "accessories",
            },
            "bangles": {
                "jp": "バングル",
                "kr": "팔찌",
                "cn": "手镯",
                "tw": "手鐲",
                "hk": "手鐲",
                "fr": "bracelets",
                "default": "bangles",
            },
            "bracelets": {
                "jp": "ブレスレット",
                "kr": "팔찌",
                "cn": "手链",
                "tw": "手鏈",
                "hk": "手鏈",
                "fr": "bracelets",
                "default": "bracelets",
            },
            "earrings": {
                "jp": "イヤリング",
                "kr": "귀걸이",
                "cn": "耳环",
                "tw": "耳環",
                "hk": "耳環",
                "fr": "boucles d’oreilles",
                "default": "earrings",
            },
            "necklaces": {
                "jp": "ネックレス",
                "kr": "목걸이",
                "cn": "项链",
                "tw": "項鍊",
                "hk": "項鍊",
                "fr": "colliers",
                "default": "necklaces",
            },
            "pendants": {
                "jp": "ペンダント",
                "kr": "펜던트",
                "cn": "吊坠",
                "tw": "吊墜",
                "hk": "吊墜",
                "fr": "pendentifs",
                "default": "pendants",
            },
            "rings": {
                "jp": "リング",
                "kr": "반지",
                "cn": "戒指",
                "tw": "戒指",
                "hk": "戒指",
                "fr": "bagues",
                "default": "rings",
            },
        }

        def get_subcategory(platform: str, region: str) -> str:
            # 2) Extract the type suffix, e.g. 'bangles' from 'qeelin_bangles'
            try:
                _, item_type = platform.split("_", 1)
            except ValueError:
                # fallback if platform not in expected format
                item_type = platform

            # 3) Lookup the dict for that item_type (or fallback to 'accessories')
            region_map = TRANSLATIONS.get(item_type, TRANSLATIONS["accessories"])

            # 4) Return the region‐specific translation, or default
            return region_map.get(region, region_map["default"])

        subcategory = get_subcategory(platform, region)



        if region == 'cn':
            headers = {
                'accept': 'application/json, text/plain, */*',
                'accept-language': 'en-US,en;q=0.9',
                'cache-control': 'no-cache',
                'origin': 'https://www.qeelinchina.com',
                'pragma': 'no-cache',
                'priority': 'u=1, i',
                'referer': 'https://www.qeelinchina.com/',
                'sec-ch-ua': '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
                'sec-fetch-dest': 'empty',
                'sec-fetch-mode': 'cors',
                'sec-fetch-site': 'same-site',
                'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
                'x-requested-with': 'XMLHttpRequest',
            }
        else:
            headers = {
                'accept': 'application/json, text/plain, */*',
                'accept-language': 'en-US,en;q=0.9',
                'dnt': '1',
                'origin': 'https://www.qeelin.com',
                'priority': 'u=1, i',
                'referer': 'https://www.qeelin.com/',
                'sec-ch-ua': '"Not?A_Brand";v="99", "Chromium";v="130"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
                'sec-fetch-dest': 'empty',
                'sec-fetch-mode': 'cors',
                'sec-fetch-site': 'same-site',
                'sec-gpc': '1',
                'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
                'x-requested-with': 'XMLHttpRequest',
            }

        if region == 'us' or region == 'sg' or region == 'au':
            link2 = f'https://cms.qeelin.com/api/en/product/{product_code_1}'
            api_url2=f"https://api.scrape.do/?token={token}&url={link2}"
            response2 = crawl_obj.fetch_page(
                url=api_url2,
                headers=headers
            )

        elif region == 'tw' or region == 'hk':
            link2 = f'https://cms.qeelin.com/api/tc/product/{product_code_1}'
            api_url2=f"https://api.scrape.do/?token={token}&url={link2}"
            response2 = crawl_obj.fetch_page(
                url=api_url2,
                headers=headers
            )

        elif region == 'cn':
            link2 = f'https://cms.qeelinchina.com/api/sc/product/{product_code_1}'
            api_url2=f"https://api.scrape.do/?token={token}&url={link2}"
            response2 = crawl_obj.fetch_page(
                url=api_url2,
                headers=headers
            )

        elif region == 'jp':
            link2 = f'https://cms.qeelin.com/api/jp/product/{product_code_1}'
            api_url2=f"https://api.scrape.do/?token={token}&url={link2}"
            response2 = crawl_obj.fetch_page(
                url=api_url2,
                headers=headers
            )

        elif region == 'kr':
            link2 = f'https://cms.qeelin.com/api/kr/product/{product_code_1}'
            api_url2=f"https://api.scrape.do/?token={token}&url={link2}"
            response2 = crawl_obj.fetch_page(
                url=api_url2,
                headers=headers
            )

        else:
            link2 = f'https://cms.qeelin.com/api/en/product/{product_code_1}'
            api_url2=f"https://api.scrape.do/?token={token}&url={link2}"
            response2 = crawl_obj.fetch_page(
                url=api_url2,
                headers=headers
            )

        json_data = response2.json()

        product_name = json_data["data"]["meta"]["title"]
        if product_name.strip() == 'Others' or product_name.strip() == 'Other':
            product_name = html_content.xpath('//meta[@property="og:title"]/@content')
            product_name = product_name[0]
            product_name = product_name.replace('Qeelin | ','')


        description = json_data["data"]["meta"]["description"]
        description2 = json_data["data"]["product_data"]["remarks"]
        image_url = json_data["data"]["meta"]["image"]

        price_map = {
            "us": "usd", "uk": "eur", "au": "aud", "sg": "sgd",
            "hk": "hkd", "ae": "aed", "fr": "eur", "ch": "eur",
            "cn": "rmb", "tw": "twd", "jp": "jpy", "kr": "krw"
        }

        # grab the price dict from the JSON
        price_dict = json_data["data"]["product_data"]["price"]

        # pick the right key, defaulting to USD
        price_key = price_map.get(region.lower(), "usd")

        # look up the numeric price (or 0 if missing)
        raw_price = price_dict.get(price_key, 0)


        if raw_price == 0:
            price = "N/A"
            currency = "N/A"
        else:
            price = int(raw_price)
            currency = price_key.upper()

        brand = 'QEELIN'

        if region == 'au':
            language = 'en'
        elif region == 'cn':
            language = 'zh'
        elif region == 'fr':
            language = 'fr'
        elif region == 'hk':
            language = 'zh'
        elif region == 'jp':
            language = 'ja'
        elif region == 'kr':
            language = 'ko'
        elif region == 'sg':
            language = 'en'
        elif region == 'tw':
            language = 'zh'
        elif region == 'us':
            language = 'en'



        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': str(brand).upper(),
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': language,
            'product_url': product_url,
            'product_name': product_name,
            'product_code': product_code_1,
            'price': price,
            'currency': currency,
            'subcategory': subcategory,
            'product_image_url': image_url,
            'product_description_1': crawl_obj.clean_text(description),
            'product_description_2': crawl_obj.clean_text(description2),
            'product_description_3': '',
            'size': [],
        }

        parse_material_data(html_content, data['product_description_1'], data, materials_data, region)
        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return product_code_1
    except Exception as e:
        logging.error(f"Error parsing data: {e}")



def fetch_product_data(link, token, cookies, headers, materials_data, region, platform):
    """
    Fetches product data from the given URL using an external scraping API and processes
    the response data. Employs exponential backoff for retry attempts in case of request
    failures.

    Args:
        link (str): The URL of the webpage to retrieve product data from.
        token (str): The API token to authenticate with the scraping service.
        cookies (dict): HTTP cookies to include in the scraping request.
        materials_data (dict): A data structure to store parsed materials information.
        region (str): The region context for processing the fetched product data.

    Raises:
        Exception: If the received response has a status code other than 200 after
            exhausting all retry attempts.

    Behavior:
        - Sends an HTTP GET request to the scraping API to retrieve the webpage content.
        - Retries up to a predefined maximum number of attempts in case of failures,
          with an exponential backoff delay between attempts.
        - Saves the fetched HTML content to the appropriate file directory using a
          hashed filename based on the URL.
        - Calls the `parse_data` function to process the fetched response data.
    """
    api_url=f"https://api.scrape.do/?token={token}&url={link}"

    args = {
        "url": api_url,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies":cookies,
        "use_impersonate": True
    }
    response = crawl_obj.fetch_page(**args)
    if response:
        product_code = parse_data(response, materials_data, region, token, platform)
        page_hash = f"{product_code}_{region}"
        crawl_obj.pagesave(response, platform, region, page_hash, "pdp")

if __name__ == '__main__':

    links_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data and links
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    headers, cookies = crawl_obj.load_cookies_headers(args.platform, args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        executor.map(lambda link: fetch_product_data(link, token, cookies, headers, materials_data, args.region, args.platform), links)
    # Convert the queue to a list
    data_list = list(data_queue.queue)

    crawl_obj.file_export(args.platform, args.region, data_list)
