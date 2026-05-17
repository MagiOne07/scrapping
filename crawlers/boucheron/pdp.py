from curl_cffi import requests
import datetime
import json
import concurrent.futures
import re
from queue import Queue
from lxml import html
import os
from parsel import Selector
import logging
import sys
import argparse
from dotenv import load_dotenv
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from boucheron.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'boucheron')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()

def extract_currency(value):
    match = re.match(r'([^\d]+)', value)
    if match:
        return match.group(1)
    return None

def filter_substring_stones(gemstone_list):
    filtered = []
    stones = [list(d.keys())[0] for d in gemstone_list]

    # Keep stones that are not substrings of any other stone in the list
    for i, stone_i in enumerate(stones):
        is_substring = False
        for j, stone_j in enumerate(stones):
            if i != j and stone_i in stone_j:
                is_substring = True
                break
        if not is_substring:
            filtered.append(gemstone_list[i])
    return filtered


def filter_substring_color(gemstone_list):
    filtered = []
    stones = [d for d in gemstone_list]

    # Keep stones that are not substrings of any other stone in the list
    for i, stone_i in enumerate(stones):
        is_substring = False
        for j, stone_j in enumerate(stones):
            if i != j and stone_i in stone_j:
                is_substring = True
                break
        if not is_substring:
            filtered.append(gemstone_list[i])
    return filtered



def clean_string(s):
    remove_words = ['diamond', 'diamant', 'diamanten', '鑽石', '钻石', '다이아몬드가', '다이아몬드']
    # For each remove word, remove any word containing that as a substring (case-insensitive)
    try:
        words = s.split()
        filtered_words = []
        for word in words:
            word_lower = word.lower()
            if not any(rw.lower() in word_lower for rw in remove_words):
                filtered_words.append(word)
        return ' '.join(filtered_words)
    except:
        return s

def extract_subcategories(product_name, sub_category_list,region):

    product_name_lower = product_name.lower()
    sorted_categories = sorted(sub_category_list, key=len, reverse=True)

    matched_categories = []
    for sub_category in sorted_categories:

        pattern = rf'\b{re.escape(sub_category.lower())}\b'
        # if
        if "tw" in region:
            pattern = rf'{sub_category.lower()}'
        if "手链" in product_name:
            pattern = rf'{sub_category.lower()}'
        if "项链" in product_name:
            pattern = rf'{sub_category.lower()}'
        if "吊坠" in product_name:
            pattern = rf'{sub_category.lower()}'
        if re.search(pattern, product_name_lower):
            matched_categories.append(sub_category)

    return " & ".join(matched_categories) if matched_categories else "Other"

def parse_material_data(html_content, description, data, materials_data, region,html_selector):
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
        "size": "",
        "material": list(),
        "diamonds": "",
        "diamond_carats": list(),
        "gemstone": list(),
    }

    try:
        # Extract material data

        material_data = html_content.xpath(
            '//script[contains(text(), "Material") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "Matériau") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "材质") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "소재") and contains(text(), "ImageObject")]/text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"MATERIALS")]/..//div[contains(@class,"value")]//text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"소재")]/..//div[contains(@class,"value")]//text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"材質")]/..//div[contains(@class,"value")]//text()'
        )
        diamond_data = html_content.xpath(
            '//script[contains(text(), "Diamond") and contains(text(), "ImageObject")]/text() | '
            '//script[contains(text(), "Diamants") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "Diamanten") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "钻石") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "다이아몬드") and contains(text(), "ImageObject")]/text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"MATERIALS")]/..//div[contains(@class,"value")]//text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"소재")]/..//div[contains(@class,"value")]//text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"材質")]/..//div[contains(@class,"value")]//text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"stone")]/..//div[contains(@class,"value")]//text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"寶石")]/..//div[contains(@class,"value")]/text() |'
            '//div[contains(@class,"product attribute")]//div[contains(text(),"스톤")]/..//div[contains(@class,"value")]/text()'
        )

        size_list = []
        product_size = html_selector.xpath('//div[contains(@class,"product-size")]//option//text()').getall()

        for size in product_size:
            size_ = size.replace("\n","").replace("TU","").replace(",","").strip()
            if size_:
                size_list.append(size_)
        result["size"] = size_list
        try:
            if material_data:
                try:
                    material_data_list = []

                    for item in material_data:
                        diamond_list = ['diamond', 'diamant', 'diamanten', '鑽石', '钻石', '다이아몬드가', '다이아몬드']
                        if any(word.lower() in item.lower() for word in diamond_list):
                            continue
                        elif any(word.lower() in item.lower() for word in materials_data['gemstones'][f'{region}']):
                            continue
                        else:
                            if item.replace("\n","").replace("\r","").strip():
                                material_data_list.append(item.replace("\n","").replace("\r","").strip())

                    material = ' '.join(material_data).replace("\n","").strip()
                    material_check = re.sub(r'\s+', ' ', material)
                    if material_check:
                        result["material"] = material_data_list
                    else:
                        result["material"] = []
                except (json.JSONDecodeError, IndexError):
                    logging.error("Failed to parse material data as JSON.")

            else:
                try:
                    for metal in materials_data["metals"]:
                        if metal.lower() in (description or "").lower():
                            result["material"] = [metal.lower()]
                            break
                except:
                    result["material"] = []
        except Exception as e:
            logger.error(f"Material parsing error: {e}", exc_info=True)
        diamond_data_ = {}
        if diamond_data:
            try:
                diamond_data_ = json.loads(diamond_data[0])
            except (json.JSONDecodeError, IndexError):
                logging.warning("Failed to parse diamond data as JSON.")

        # Check for diamonds and extract carat information
        diamond_carat = []
        description_ = ''
        try:
            diamond_description = diamond_data_.get('description', '').lower() if diamond_data_ else ""
            if not diamond_description:
                diamond_description = ''.join(diamond_data).replace("\r"," ").replace("\n"," ").strip()
        except Exception as e:
            logger.error(f"Diamond description parsing failed: {e}", exc_info=True)
            diamond_description = ""
        diamond_list = ['diamond', 'diamant', 'diamanten','鑽石', '钻石','다이아몬드가','다이아몬드']
        if any(word in diamond_description for word in diamond_list) or any(word in (description_ or "").lower() for word in diamond_list):
            result["diamonds"] = "True"
            for carat_data_diamond in diamond_data:
                text = ''.join(carat_data_diamond).replace("\n", "").strip()
                if "diamond" in carat_data_diamond.replace("\n","").strip():
                    patterns = [r'(\d{1,3}(?:[\.,]\d+)?)(?:克拉)',r"(\d{1,2},\d{1,2})\s*(carat|carats)",r'(\d+,\d+|\d+\.\d+)\s*ct',r'(\d+\.?\d*)\s*carat',r"(\d+\.?\d*)\s*ct",r'(\d+\.?\d*)캐럿',r"(\d+(\.\d{1,2})?)\s*캐럿",r'(?=.*diamond)(\d{1,2},\d{2})',r"(\d+(\.\d{1,2})?)-carat\s+diamonds?",r"diamonds?\s+(\d+(\.\d{1,2})?)\s+carats?",r"diamond\s+(\d+(\.\d{1,2})?)\s+carat",r"(\d*\.\d+)\s*carat", r"(\d*,\d+)\s*carat", r"(\d*,\d+)\s*ct",r"(\d+\.\d*)-carat"]
                    for pattern in patterns:
                        carats_match = re.search(pattern, text, re.IGNORECASE)
                        if carats_match:
                            result["diamond_carats"] = [carats_match.group(1).replace(',', '.')]
                            break
                if "diamant" in carat_data_diamond.replace("\n","").strip():
                    patterns = [r'(\d{1,3}(?:[\.,]\d+)?)(?:克拉)',r"(\d{1,2},\d{1,2})\s*(carat|carats)",r'(\d+,\d+|\d+\.\d+)\s*ct',r'(\d+\.?\d*)\s*carat',r"(\d+\.?\d*)\s*ct",r'(\d+\.?\d*)캐럿',r"(\d+(\.\d{1,2})?)\s*캐럿",r'(?=.*diamond)(\d{1,2},\d{2})',r"(\d+(\.\d{1,2})?)-carat\s+diamonds?",r"diamonds?\s+(\d+(\.\d{1,2})?)\s+carats?",r"diamond\s+(\d+(\.\d{1,2})?)\s+carat",r"(\d*\.\d+)\s*carat", r"(\d*,\d+)\s*carat", r"(\d*,\d+)\s*ct",r"(\d+\.\d*)-carat"]
                    for pattern in patterns:
                        carats_match = re.search(pattern, text, re.IGNORECASE)
                        if carats_match:
                            result["diamond_carats"] = [carats_match.group(1).replace(',', '.')]
                            break
                if "다이아몬드" in carat_data_diamond:
                    patterns = [r'(\d{1,3}(?:[\.,]\d+)?)(?:克拉)',r"(\d{1,2},\d{1,2})\s*(carat|carats)",r'(\d+,\d+|\d+\.\d+)\s*ct',r'(\d+\.?\d*)\s*carat',r"(\d+\.?\d*)\s*ct",r'(\d+\.?\d*)캐럿',r'(\d+\.\d{2})克拉',r"(\d+(\.\d{1,2})?)\s*鑽石",r"(\d+(\.\d{1,2})?)-carat\s+diamonds?",r"diamonds?\s+(\d+(\.\d{1,2})?)\s+carats?",r"diamond\s+(\d+(\.\d{1,2})?)\s+carat",r"(\d*\.\d+)\s*carat", r"(\d*,\d+)\s*carat", r"(\d*,\d+)\s*ct",r"(\d+\.\d*)-carat"]
                    for pattern in patterns:
                        carats_match = re.search(pattern, text, re.IGNORECASE)
                        if carats_match:
                            result["diamond_carats"] = [carats_match.group(1).replace(',', '.')]
                            break
                if "鑽石" in carat_data_diamond:
                    patterns = [
                        r'(\d{1,3}(?:[\.,]\d+)?)(?:克拉)',
                        r"(\d{1,2},\d{1,2})\s*(carat|carats)",
                        r'(\d+,\d+|\d+\.\d+)\s*ct',
                        r'(\d+\.?\d*)\s*carat',
                        r"(\d+\.?\d*)\s*ct",
                        r'(\d+\.?\d*)캐럿'
                        r"(\d+(\.\d{1,2})?)\s*캐럿",  # Korean 캐럿
                        r"(\d+(\.\d{1,2})?)\s*克拉",
                        r'(\d+\.\d{2})克拉',# Chinese 克拉 (fixed)
                        r"(\d+(\.\d{1,2})?)-carat\s+diamonds?",  # -carat diamonds
                        r"diamonds?\s+(\d+(\.\d{1,2})?)\s+carats?",  # diamonds carats
                        r"diamond\s+(\d+(\.\d{1,2})?)\s+carat",  # diamond carat
                        r"(\d*\.\d+)\s*carat",  # decimal carat
                        r"(\d*,\d+)\s*carat",  # comma-separated carat
                        r"(\d*,\d+)\s*ct",  # comma-separated ct
                        r"(\d+\.\d*)-carat",  # -carat without space
                        r"(\d+(\.\d{1,2})?)\s*顆.*?(\d+(\.\d{1,2})?)\s*克拉",
                        r"(\d+(\.\d{1,2})?)\s*克拉",  # Simple 克拉 case
                        r"(\d+(\.\d{1,2})?)\s*ct",  # CT with optional decimals
                    ]
                    for pattern in patterns:
                        carats_match = re.search(pattern, text, re.IGNORECASE)
                        if carats_match:
                            result["diamond_carats"] = [carats_match.group(1).replace(',', '.')]
                            break
        else:

            result["diamonds"] = "False"
            result["diamond_carats"] = []
        try:
            gemstone_set = set()

            for gen in materials_data['gemstones'][f'{region}']:
                if gen.capitalize() in gemstone_set:
                    continue
                gemstone_set.add(gen.capitalize())
            product_stone = []
            stone_data = html_content.xpath(
                                            '//div[contains(@class,"product attribute")]//div[contains(text(),"소재")]/..//div[contains(@class,"value")]/text() |'
                                            '//div[contains(@class,"product attribute")]//div[contains(text(),"MATERIALS")]/..//div[contains(@class,"value")]/text() |'
                                            '//div[contains(@class,"product attribute")]//div[contains(text(),"stone")]/..//div[contains(@class,"value")]/text() |'
                                            '//div[contains(@class,"product attribute")]//div[contains(text(),"스톤")]/..//div[contains(@class,"value")]/text() |'
                                            '//div[contains(@class,"product attribute")]//div[contains(text(),"寶石")]/..//div[contains(@class,"value")]/text()'
                                            )

            def normalize_text(text):
                text = text.lower()
                text = re.sub(r"[-_]", " ", text)
                text = re.sub(r"\s+", " ", text)
                return text.strip()
            # stone_data = normalize_text(stone_data)
            gemstones_found = list()
            for stone_gem in stone_data:
                stone_gem = normalize_text(stone_gem)
                if "diamond".lower() in stone_gem.lower():
                    continue
                if "다이아몬드" in stone_gem:
                    continue
                if "鑽石" in stone_gem:
                    continue
                for stone in gemstone_set:
                    if stone.lower() in (stone_gem).lower():
                        key = stone
                        value = None
                        patterns = [r"(\d{1,2},\d{1,2})\s*(carat|carats)",r"(\d+\.?\d*)\s*ct",r'(\d+\.\d{2})克拉',r'(\d+\.?\d*)캐럿',r'(\d+(\.\d+)?)\s*(carat|carats|캐럿|克拉)', r"(\d*\.\d+)\s*carat", r"(\d*,\d+)\s*carat",
                                    r"(\d*,\d+)\s*ct", r"(\d+\.\d*)-carat"]
                        for pattern in patterns:
                            carats_match_stone = re.search(pattern, f'{stone_gem}', re.IGNORECASE)
                            if carats_match_stone:
                                value = carats_match_stone.group(1)
                        gemstones_found.append({
                            f"{key}":value
                        })

            if not gemstones_found:
                result["gemstone"] = list()
            else:
                grouped_stones = {}

                for gem in gemstones_found:
                    for stone, value in gem.items():
                        if stone in grouped_stones:
                            if value == None:
                                continue
                            grouped_stones[stone].append(value)
                        else:
                            if value == None:
                                grouped_stones[stone] = value
                            else:
                                grouped_stones[stone] = [value]


                gemstones_found = [
                    {stone: " | ".join(values) if values is not None else None}
                    for stone, values in grouped_stones.items()
                ]

                result["gemstone"] = filter_substring_stones(gemstones_found)
                gemstone_check = set()

                if result["gemstone"]:
                    set_gemstone = [list(d.keys())[0] for d in result["gemstone"]]
                    sort_gemstone = sorted(set_gemstone, key=len, reverse=True)
                    for g in sort_gemstone:
                        # if g.lower() in
                        if not any(g.lower() in existing.lower() for existing in gemstone_check):
                            gemstone_check.add(g)
                    filtered_gemstone = [gem for gem in result["gemstone"] if list(gem.keys())[0] in gemstone_check]
                    result["gemstone"] = filtered_gemstone
        except Exception as e:
            logger.error(f"Error parsing gemstone data: {e}", exc_info=True)
        try:
            color_list = []
            for color in html_selector.xpath('//*[@name="other_colors"]//li//a//div/@title').getall():

                if "Carat".lower() in color.lower():
                    continue
                colors = color.replace("Edition","").replace("gold","").replace("에디션","").replace("골드","").strip()
                if colors:
                    colors = re.sub(r'\s+', ' ', colors)
                    color_list.append(colors)


            if color_list:
                color_unique = set()
                for ch in materials_data['colors'][f'{region}']:
                    # Check if the color (lowercased) exists in any gemstone description
                    if any(ch.lower() in color_.lower() for color_ in color_list):
                        color_unique.add(ch.lower())

                color_ = filter_substring_color(list(color_unique))

                result["color"] = list(color_)
            else:
                result["color"] = color_list
        except Exception as e:
            result["color"] = []
            logger.error(f"Error parsing color data: {e}", exc_info=True)
        # Update final data
        data.update(result)
    except Exception as e:
        result = {
            "size": "",
            "material": list(),
            "diamonds": "",
            "diamond_carats": list(),
            "gemstone": list(),
        }
        try:
            data.update(result)
        except Exception as e:
            logging.error(f"Error parsing material data: {e}")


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
        html_content = html.fromstring(response.text)
        try:
            html_selector = Selector(response.text)
        except Exception as e:
            logging.error(f"Failed to extract or parse structured product html: {e}")
            structured_data = {}
        try:
            product_name = html_selector.xpath('//meta[@property="og:title"]/@content').get()
        except Exception as e:
            logging.error(f"Failed to extract product name: {e}")
            product_name = ''
        try:
            product_code = ''.join(html_selector.xpath('//div[@class="product-info-main"]//div[contains(@class,"sku-container")]//text()').getall()).replace("\n","").strip().rsplit(" ")[-1]
        except Exception as e:
            logging.error(f"Failed to extract product code: {e}")
            product_code = ''

        product_url = html_selector.xpath('//meta[@property="og:url"]/@content').get()
        try:
            product_img = html_selector.xpath('//meta[@property="og:image"]/@content').get().strip()
            if "?" in product_img:
                product_img = product_img.split("?")[0]
        except Exception as e:
            logging.error(f"Failed to extract product image: {e}")
            product_img = ''
        try:
            structured_data = html_content.xpath('//script[contains(text(), "Product") and contains(text(), "@type")]/text()')
            structured_data = json.loads(structured_data[0]) if structured_data else {}
        except Exception as e:
            logging.error(f"Failed to extract product name: {e}")
            structured_data = {}
        try:
            price = html_content.xpath('//meta[@itemprop="price"]/@content')
        except Exception as e:
            logging.error(f"Failed to extract product price: {e}")
            price = ''
        if "us" in region:
            currency = "USD"
        elif "uk" in region:
            currency = "GBP"
        elif "tw" in region:
            currency = "TWD"
        elif "sg" in region:
            currency = "SGD"
        elif "kr" in region:
            currency = "KRW"
        elif "jp" in region:
            currency = "JPY"
        elif "hk" in region:
            currency = "HKD"
        elif "fr" in region:
            currency = "EUR"
        elif "cn" in region:
            currency = "CNY"
        elif "ch" in region:
            currency = "CHF"
        elif "ae" in region:
            currency = "AED"

        try:
            product_description = html_selector.xpath('//div[contains(@class,"product-description")]//text()').get()
        except Exception as e:
            logging.error(f"Failed to extract product description: {e}")
            product_description = ''
        try:
            sub_category_ = product_name
            sub_category_last = extract_subcategories(sub_category_, materials_data['subcategory'][f'{region}'],region)
            category_set = set()
            for i in sub_category_last.split("&"):
                if not any(i.lower().strip() in existing.lower().strip() for existing in category_set):
                    category_set.add(i.strip())
            sub_category_last = ' & '.join(category_set)
        except Exception as e:
            logging.error(f"Failed to extract product sub category: {e}")
            sub_category_last = "Other"
        if not price:
            currency = 'N/A'
        try:
            langu = html_content.xpath('//html/@lang')[0] if html_content.xpath('//html/@lang') else ''
            if "-" in langu:
                langu = langu.split("-")[0]
        except Exception as e:
            logging.error(f"Failed to extract product language: {e}")
            langu = ''
        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'BOUCHERON',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': langu,
            'product_url': product_url,
            'product_name': product_name,
            'product_code': product_code,
            'price': re.sub(r'[A-Za-z\$\€\£\,\s]', '', price[0]) if price else "N/A",
            'currency': currency if currency else "N/A",
            'subcategory': sub_category_last,
            'product_image_url': product_img,
            'product_description_1': crawl_obj.clean_text(product_description),
            'product_description_2': '',
            'product_description_3': '',
        }
        try:
            parse_material_data(html_content, data['product_description_1'], data, materials_data, region,html_selector)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)

        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return product_code
    except Exception as e:
        logging.error(f"Unhandled error while parsing full product data: {e}", exc_info=True)


def fetch_product_data(link, token,cookies, materials_data, platform,region):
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
        page_hash=str(region) + "_" + str(product_code)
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
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
            executor.map(
                lambda link: fetch_product_data(link, token, cookies, materials_data, args.platform, args.region),links)
    except Exception as e:
        print(e)
    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)
