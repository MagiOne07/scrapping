import argparse
import concurrent.futures
import datetime
import hashlib
import json
import logging
import os
import re
import sys
from queue import Queue
import requests
from dotenv import load_dotenv
from lxml import html

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product data from FRED-Rings.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'FRED-Rings')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()


# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()

def replace_empty_with_null(obj):
    if isinstance(obj, dict):
        return {k: replace_empty_with_null(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [replace_empty_with_null(v) for v in obj]
    elif obj == "":
        return None
    return obj

def parse_material_data(html_content, Descriptions, json_data2, desc_raw_text, data, materials_data, region):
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
        :param region:
        :param materials_data:
        :param data:
        :param html_content:
        :param Descriptions:
        :param json_data2:
        :param desc_raw_text:
    """

    result = {
        "material": [],
        "diamonds": "",
        "diamond_carats": [],
        "gemstones": [],
        "size": [],
        "color": []
    }
    try:
        # Extract material data
        descriptions_data = html_content.xpath("//div[@class='value content']/ul/li//text()")
        diamond_data = html_content.xpath("//div[@class='value content']/text()|//div[@class='value content']/p/text()")

        Descriptions = Descriptions

        product_name = re.sub(r'\s+', ' ', data.get('product_name')).strip().lower()

        size_list = html_content.xpath("//select[contains(@class,'size')]/option/@data-attr-value")

        # Parse material data
        try:
            found_materials = set()
            found = False
            if json_data2:
                material = json_data2.get('productMaterial', '').strip()
                if material:
                    found_materials.add(material.lower())
            if not found_materials and descriptions_data:
                for material in descriptions_data:
                    material = re.sub(r'\s+', ' ', material).strip()
                    for metal in materials_data["metals"][f"{region}"]:
                        if metal.lower() in material.lower():
                            found_materials.add(material.lower())
                            found = True
                            break
                    if found:
                        break
            if not found_materials and Descriptions:
                for metal in materials_data["metals"][f"{region}"]:
                    if metal.lower() in Descriptions.lower():
                        found_materials.add(metal.lower())
                        break
            result["material"] = list(found_materials)
        except Exception as e:
            logger.error(f"Material parsing error: {e}", exc_info=True)

        # Parse diamond data
        try:
            diamond_list = ['diamond', 'diamonds', 'diamant', 'diamants', '钻', 'ダイヤモンド', '다이아몬드']
            patterns = [r"(\d*\.\d+)\s*carats", r"(\d*\,\d+)\s*carats", r"(\d*.\d+)\s*carat", r"(\d*,\d+)\s*carat", r"(\d*.\d+)\s*ct", r"(\d*.\d+)\s*cts", r"(\d*.\d+)\s*ct carat",
                        r"(\d*,\d+)\s*克拉", r"(\d*.\d+)\s*克拉",
                        r"(\d*.\d+)\s*カラット", r"(\d*,\d+)\s*カラット", r"(\d*,\d+)\s*カラ",
                        r"(\d*.\d+)\s*캐럿", r"(\d*,\d+)\s*캐럿"]

            found = False
            diamond_carats = []
            for description in descriptions_data:
                description = re.sub(r'\s+', ' ', description).strip().lower()
                if any(word in description for word in diamond_list):
                    found = True
                    for pattern in patterns:
                        matches = re.findall(pattern, description)
                        for match in matches:
                            carat_value = match.replace(',', '.').replace('：', '')
                            carat_value = re.sub(r'[^\d.]', '', carat_value).replace(' ', '')
                            if carat_value not in diamond_carats:
                                diamond_carats.append(carat_value)
            if region in ['au', 'ae', 'fr']:
                if not result["diamonds"]:
                    diamond_data = "".join(diamond_data)
                    if isinstance(diamond_data, str):
                        diamond_data = re.sub(r'\s+', ' ', diamond_data).strip().lower()
                        if any(word in diamond_data for word in diamond_list):
                            found = True
                            result["diamonds"] = True
                            matches = re.findall(r'(\d+(?:[.,]\d+)?)\s*carat\*', diamond_data)
                            for match in matches:
                                carat_value = match.replace(',', '.').replace('：', '').strip()
                                carat_value = re.sub(r'[^\d.]', '', carat_value).replace(' ', '')
                                if carat_value not in diamond_carats:
                                    diamond_carats.append(carat_value)
            if region == 'kr':
                for txt in desc_raw_text:
                    description = re.sub(r'\s+', ' ', txt).replace(',', '.').strip().lower()
                    if any(word in description for word in diamond_list):
                        found = True
                        result["diamonds"] = True
                        matches = re.findall(
                            r'(?:([\d\.]+)\s*캐럿[^.\n]*다이아몬드|다이아몬드[^0-9\n]*(?:\d+\s*개)?[^0-9\n]*(?:\([^)]+)?[:\s]*([\d\.]+)\s*캐럿)',
                            description
                        )
                        carat_values = [m[0] or m[1] for m in matches]
                        for carat_value in carat_values:
                            carat_value = re.sub(r'[^\d.]', '', carat_value).replace(' ', '').replace('：', '')
                            if carat_value not in diamond_carats:
                                diamond_carats.append(carat_value)
            if region == 'jp':
                for txt in desc_raw_text:
                    description = re.sub(r'\s+', ' ', txt).strip().lower()
                    if any(word in description for word in diamond_list):
                        found = True
                        for pattern in patterns:
                            matches = re.findall(pattern, description)
                            for match in matches:
                                carat_value = match.replace(',', '.').strip().replace('：', '')
                                carat_value = re.sub(r'[^\d.]', '', carat_value).replace(' ', '')
                                if carat_value not in diamond_carats:
                                    diamond_carats.append(carat_value)
            if region == 'cn':
                if not result["diamonds"]:
                    diamond_data = "".join(diamond_data)
                    if isinstance(diamond_data, str):
                        diamond_data = re.sub(r'\s+', ' ', diamond_data).strip().lower()
                        if any(word in diamond_data for word in diamond_list):
                            found = True
                            result["diamonds"] = True
                            matches = re.findall(r'(?:钻石|钻)[^0-9]{0,15}?([0-9]+(?:[\.,][0-9]+)?)\s*克拉', diamond_data)
                            for match in matches:
                                carat_value = match.replace(',', '.').strip().replace('：', '')
                                carat_value = re.sub(r'[^\d.]', '', carat_value).replace(' ', '')
                                if carat_value not in diamond_carats:
                                    diamond_carats.append(carat_value)
            result["diamonds"] = found if diamond_carats else False
            if not result["diamonds"]:
                for diamond in diamond_list:
                    if diamond.lower() in product_name.lower():
                        result["diamonds"] = True
                        break
            result["diamond_carats"] = diamond_carats
        except Exception as e:
            logger.error(f"Error parsing diamond data: {e}", exc_info=True)

        # Parse gemstones
        try:
            gemstones = []
            for text in descriptions_data:
                text = re.sub(r'\s+', ' ', text).strip()
                for stone in materials_data["gemstones"][f"{region}"]:
                    stone_normalized = re.sub(r'[-_]', ' ', stone.lower())
                    if stone_normalized in text.lower():
                        for pattern in patterns:
                            carats_match = re.search(pattern, text, re.IGNORECASE)
                            if carats_match:
                                carat_value = carats_match.group(1).replace(',', '.').replace('：', '')
                                stone_name = stone.capitalize()
                                existing_entry = next((gem for gem in gemstones if stone_name in gem), None)
                                if existing_entry:
                                    if carat_value not in existing_entry[stone_name]:
                                        existing_entry[stone_name] += f" | {carat_value}"
                                else:
                                    gemstones.append({stone_name: carat_value})
                                break
            if region in ['au', 'ae', 'fr']:
                descriptions_lower = re.sub(r'\s+', ' ', Descriptions).replace('-', ' ').strip().lower()
                for stone in materials_data["gemstones"][f"{region}"]:
                    stone_clean = re.sub(r'[-_]', ' ', stone.lower())
                    if re.search(rf'\b{stone_clean}\b', descriptions_lower, re.IGNORECASE):
                        stone_name = stone_clean.capitalize()
                        carat_match = re.search(r'(\d+[.,]?\d*)\*?\s*carats', descriptions_lower)
                        if carat_match:
                            carat_value = carat_match.group(1).replace(',', '.').replace('：', '')
                        else:
                            carat_value = None
                        if not any(stone_name in gem for gem in gemstones):
                            gemstones.append({stone_name: carat_value})
            if region == 'kr':
                descriptions_lower = re.sub(r'\s+', ' ', Descriptions).replace('-', ' ').strip().lower()
                for stone in materials_data["gemstones"][f"{region}"]:
                    stone_clean = re.sub(r'[-_]', ' ', stone.lower())
                    if re.search(stone_clean, descriptions_lower, re.IGNORECASE):
                        stone_name = stone_clean.capitalize()
                        carat_value = None
                        pattern1 = rf'{stone_clean}[^\d\n]{{0,20}}(?:\d+\s*개)?[^\d\n]{{0,10}}[:：]?\s*(\d+[.,]?\d*)\*?\s*캐럿'
                        pattern2 = rf'(\d+[.,]?\d*)\*?\s*캐럿(?:의)?[^\n]{{0,40}}{stone_clean}'
                        match1 = re.search(pattern1, descriptions_lower)
                        match2 = re.search(pattern2, descriptions_lower)
                        if match1:
                            carat_value = match1.group(1).replace(',', '.').replace('：', '')
                        elif match2:
                            carat_value = match2.group(1).replace(',', '.').replace('：', '')
                        if not any(stone_name in gem for gem in gemstones):
                            gemstones.append({stone_name: carat_value})
            if region == 'jp':
                descriptions_lower = re.sub(r'\s+', ' ', Descriptions).replace('-', ' ').strip().lower()
                for stone in materials_data["gemstones"][f"{region}"]:
                    stone_clean = re.sub(r'[-_]', ' ', stone.lower())
                    if re.search(stone_clean, descriptions_lower, re.IGNORECASE):
                        stone_name = stone_clean.capitalize()
                        carat_value = None
                        pattern1 = rf'{stone_clean}[^\d\n]{{0,20}}(?:\d+\s*(?:個|粒))?[^\d\n]{{0,10}}[:：]?\s*(\d+[.,]?\d*)\*?\s*カラット'
                        pattern2 = rf'(\d+[.,]?\d*)\*?\s*カラット[^\n]{{0,30}}{stone_clean}'
                        match1 = re.search(pattern1, descriptions_lower, re.IGNORECASE)
                        match2 = re.search(pattern2, descriptions_lower, re.IGNORECASE)
                        if match1:
                            carat_value = match1.group(1).replace(',', '.').replace('：', '')
                        elif match2:
                            carat_value = match2.group(1).replace(',', '.').replace('：', '')
                        if not any(stone_name in gem for gem in gemstones):
                            gemstones.append({stone_name: carat_value})
            if region == 'cn':
                descriptions_lower = re.sub(r'\s+', ' ', Descriptions).strip().lower()
                product_name_lower = product_name.strip().lower()
                for stone in materials_data["gemstones"][f"{region}"]:
                    stone_escaped = re.escape(stone.lower())
                    pattern = rf"{stone_escaped}[:：]\s*([0-9]+(?:\.[0-9]+)?)\s*克拉"
                    matches = re.findall(pattern, descriptions_lower, re.IGNORECASE)
                    if matches:
                        for match in matches:
                            carat_value = match.replace(',', '.').replace('：', '')
                            carat_value = re.sub(r'[^\d.]', '', carat_value).replace(' ', '')
                            stone_name = stone.capitalize()
                            if not any(stone_name in gem for gem in gemstones):
                                gemstones.append({stone_name: carat_value})
                    if stone_escaped in product_name_lower:
                        stone_name = stone.capitalize()
                        if not any(stone_name in gem for gem in gemstones):
                            gemstones.append({stone_name: None})
            ruby_entry = next((gem for gem in gemstones if "Ruby" in gem), None)
            rubies_entry = next((gem for gem in gemstones if "Rubies" in gem), None)
            if ruby_entry and rubies_entry and ruby_entry["Ruby"] is None:
                gemstones.remove(ruby_entry)
            result["gemstones"] = gemstones if gemstones else []
        except Exception as e:
            logger.error(f"Error parsing gemstone data: {e}", exc_info=True)

        # Parse size
        try:
            sizes = list(set(size_list))
            sizes = sorted(sizes)
            result['size'] = sizes if sizes else []
        except Exception as e:
            logger.error(f"Error parsing size data: {e}", exc_info=True)
            result['size'] = []

        # Parse colors
        colors = []

        # Update the data dictionary
        data.update(result)

    except Exception as e:
        logging.error(f"Error parsing material data: {e}", exc_info=True)


def parse_data(response, materials_data, region):
    """
    Parses the data from the given HTML response, extracting specific structured and unstructured
    information related to products and additional attributes like region and materials data. The
    data is organized into a dictionary format and passed to further functions for processing.

    Args:
        response (requests.models.Response): The HTTP response containing the HTML content to parse.
        materials_data (dict): A dictionary containing materials and related information for parsing.
        region (str): The name of the region associated with the product data being parsed.

    Raises:
        Exception: Any exception raised during the parsing process is caught and logged.
    """
    try:

        logger.info("Product data extractions started...")

        html_content = html.fromstring(response.text)

        try:
            json_data1_txt = html_content.xpath("//script[@type='application/ld+json']/text()")
            if json_data1_txt:
                json_data1 = json.loads(json_data1_txt[0])
        except Exception as e:
            logger.warning(f"json data extraction failed: {e}", exc_info=True)
            json_data1 = {}

        try:
            json_data2_txt = html_content.xpath("//*[contains(@class,'product-detail')]/@data-gtm-product")
            if json_data2_txt:
                json_data2_txt = json_data2_txt[0].replace('&quot;', '"')
                json_data2 = json.loads(json_data2_txt)
        except Exception as e:
            logger.warning(f"json data extraction failed: {e}", exc_info=True)
            json_data2 = {}

        try:
            date = datetime.datetime.now().replace(microsecond=0).isoformat()
        except Exception as e:
            logger.warning(f"{e}", exc_info=True)

        try:
            brand = json_data1.get('brand', {}).get('name', '')
            if not brand:
                brand = json_data2.get('brand', '')
        except Exception as e:
            logger.warning(f"brand parsing failed: {e}", exc_info=True)
            brand = "FRED"

        category = "JEWELRY"

        country = region.upper()

        try:
            language = html_content.xpath("//html/@lang")
            language = language[0].split('-')[0]
        except Exception as e:
            logger.warning(f"language parsing failed: {e}", exc_info=True)
            language = 'N/A'

        try:
            product_url = html_content.xpath("//link[@rel='canonical']/@href")
            if product_url:
                product_url = product_url[0]
        except Exception as e:
            logger.warning(f"product_url parsing failed: {e}", exc_info=True)
            product_url = 'N/A'

        try:
            title = html_content.xpath(
                "//*[contains(@class,'product-detail')]//*[contains(@class,'product-title')]//text()")
            subtitle = html_content.xpath(
                "//*[contains(@class,'product-detail')]//*[contains(@class,'product-subtitle')]//text()")
            title = title[0] if title else ''
            subtitle = subtitle[0] if subtitle else ''
            txt_name = f"{title} {subtitle}".strip()
            product_name = re.sub(r'\s+', ' ', txt_name)
        except Exception as e:
            logger.warning(f"product_name parsing failed: {e}", exc_info=True)
            product_name = 'N/A'

        try:
            sku = html_content.xpath("//*[@class='product-id']/text()")
            sku = sku[0].strip() if sku else json_data1.get('sku', '')
        except Exception as e:
            logger.warning(f"sku parsing failed: {e}", exc_info=True)
            sku = 'N/A'

        try:
            price = json_data2.get('price', '')
            if not price:
                price = json_data1.get('offers', {}).get('price', '')
                price = price.split('.')[0] or price.split(',')[0]
        except Exception as e:
            logger.warning(f"price parsing failed: {e}", exc_info=True)
            price = 'N/A'

        try:
            region_currency_map = {
                "AU": "AUD",
                "AE": "AED",
                "FR": "EUR",
                "CN": "CNY",
                "JP": "JPY",
                "KR": "KRW",
            }
            currency = region_currency_map.get(country, "")
            if price == "N/A":
                currency = "N/A"
        except Exception as e:
            logger.warning(f"currency parsing failed: {e}", exc_info=True)
            currency = 'N/A'

        try:
            sub_category = ''
            breadcrumb = html_content.xpath("//div[contains(@class,'category')]/a//text()")
            breadcrumb = [cat.lower().strip() for cat in breadcrumb]
            subcategory_list = ["ring", "Bague", "戒指", "钻戒", "リング", "링", "반지"]
            def normalize(text):
                return re.sub(r's$', '', text.strip().lower())
            normalized_product_name = normalize(title)
            product_match = next(
                (cat for cat in subcategory_list if normalize(cat) in normalized_product_name),
                'other'
            )
            if product_match == 'other':
                for crumb in breadcrumb:
                    normalized_crumb = normalize(crumb)
                    product_match = next(
                        (cat for cat in subcategory_list if normalize(cat) in normalized_crumb),
                        'other'
                    )
                    if product_match:
                        break
            if product_match:
                sub_category = product_match
        except Exception as e:
            logger.warning(f"sub_category parsing failed: {e}", exc_info=True)
            sub_category = 'other'

        try:
            product_image_url = html_content.xpath(
                "//*[@property='og:image']/@content")
            product_image_url = product_image_url[0].strip() if product_image_url else None
            if product_image_url and not product_image_url.startswith("https://www.fred.com"):
                product_image_url = f"https://www.fred.com{product_image_url}"
        except Exception as e:
            logger.warning(f"product_image_url parsing failed: {e}", exc_info=True)
            product_image_url = 'N/A'

        try:
            desc = html_content.xpath('//div[@class="value content"]')[0]
            desc_raw_text = desc.xpath('.//text()[not(ancestor::table) and not(ancestor::a)]')
            Descriptions = ''
            for i in desc_raw_text:
                cleaned = re.sub(r'\s+', ' ', i)
                pattern = r"\s*[^,.]*\b(more information|plus d'informations|詳しい情報|関連した情報|관련된 내용)\b[^,.]*[,.]"
                cleaned_text = re.sub(pattern, "", cleaned, flags=re.IGNORECASE).strip()
                if cleaned_text:
                    Descriptions += cleaned_text + " "
            Descriptions = Descriptions.strip()
            details_data = Descriptions
        except Exception as e:
            logger.warning(f"Descriptions parsing failed: {e}", exc_info=True)
            Descriptions = ''
            details_data = ''

        try:
            data = {
                'date': date,
                'brand': str(brand).upper(),
                'category': category,
                'country': country,
                'language': language,
                'product_url': product_url,
                'product_name': product_name,
                'product_code': sku,
                'price': price,
                'currency': currency,
                'subcategory': sub_category,
                'product_image_url': product_image_url,
                'product_description_1': crawl_obj.clean_text(Descriptions),
                'product_description_2': '',
                'product_description_3': ''
            }
        except Exception as e:
            logging.error(f"Error parsing data: {e}", exc_info=True)

        # Parse materials and queue the result
        try:
            parse_material_data(html_content, details_data, json_data2, desc_raw_text, data, materials_data, region)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)

        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return sku

    except Exception as e:
        logging.error(f"Error parsing data: {e}", exc_info=True)


def fetch_product_data(link, cookies, headers, materials_data, platform, region):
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

    # api_url = f"https://api.scrape.do/?token={token}&url={link}"
    api_url = f"{link}"
    args = {
        "url": api_url,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies": cookies,
        "use_impersonate": True
    }
    response = crawl_obj.fetch_page(**args)
    if response:
        product_code = parse_data(response, materials_data, region)
        page_hash = f"{product_code}_{region}"
        crawl_obj.pagesave(response, platform, region, page_hash, "pdp")

if __name__ == '__main__':

    # Validate input files
    links_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    cookies, headers = crawl_obj.load_cookies_headers(args.platform, args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, cookies, headers, materials_data, args.platform, args.region), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)

