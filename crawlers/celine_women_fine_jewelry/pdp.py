import sys
import requests
import datetime
import json
import concurrent.futures
import re
from queue import Queue
from lxml import html
import os
import time
import logging
import argparse
from dotenv import load_dotenv

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product data from celine.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'celine')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()

v_url_temp = []

def get_unique_urls(url_list):
    seen = set()
    unique_urls = []
    for url in url_list:
        if url not in seen:
            unique_urls.append(url)
            seen.add(url)
    return unique_urls

def replace_empty_with_null(obj):
    if isinstance(obj, dict):
        return {k: replace_empty_with_null(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [replace_empty_with_null(v) for v in obj]
    elif obj == "":
        return None
    return obj

def get_response(region,platform,link,attempt):

    response = requests.get(
        # f"https://api.scrape.do/?token={token}&url={link}",
        f"{link}",
        headers=headers_pdp,
        cookies=cookies, )
    # impersonate=random.choice(browser_versions)

    logging.info(f"Attempt {attempt + 1}: Status Code: {response.status_code}")
    if response.status_code != 200:
        raise Exception(f"HTTP Error: Status Code {response.status_code}")

    return response


def parse_material_data(product_name, description, data, materials_data, region,color,size_list):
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
        "size": [],
        "material": [],
        "color":[],
        "diamonds": False,
        "diamond_carats": [],
        "gemstone": []
    }
    try:
        # Extract material data
        material_data = description
        diamond_data = description

        # Parse material data
        for material in material_data:
            for metal in materials_data["metals"][f'{region}']:
                if metal.lower() in (material or "").lower():
                    result["material"] = [material.lower().strip()]
                    break
                elif metal.lower() in product_name.lower():
                    result["material"] = [metal.lower().strip()]
                    break

        # Parse diamond data
        diamond_data_ = {}
        for diamond in diamond_data:
            diamond_list = ['diamond', 'diamant', 'diamanten', '钻石']
            if any(word in diamond for word in diamond_list) or any(
                    word in (diamond or "").lower() for word in diamond_list):
                result["diamonds"] = True
                patterns = [r"(\d*\.\d+)\s*carat", r"(\d*,\d+)\s*carat", r"(\d*,\d+)\s*ct", r"(\d*,\d+)\s*克拉", r"(\d*.\d+)\s*克拉", r"(d+)\s*克拉"]
                matches = []
                for pattern in patterns:
                    found = re.findall(pattern, diamond)
                    # found = re.search(pattern, diamond)
                    if found:
                        if len(found) == 1:
                            matches.append(found[0])
                        else:
                            # Convert matches to float, but only keep those that contain a decimal point
                            float_numbers = [float(f) for f in found if '.' in f]
                            # Get the smallest float value
                            smallest_float = min(float_numbers) if float_numbers else None
                            matches.append(smallest_float)

                # Filter out invalid matches and convert to float
                numbers = []
                for match in matches:
                    match = str(match).replace(',', '.')

                    # Remove non-numeric characters EXCEPT digits, commas, and dots
                    clean_match = re.sub(r"[^\d.]", "", match)  # Keep only digits and dots

                    # Ensure valid number format (only digits with at most one dot)
                    if re.fullmatch(r"\d+(\.\d+)?", clean_match):
                        try:
                            num = clean_match  # Convert to float
                            # num = float(clean_match)  # Convert to float
                            numbers.append(num)
                        except ValueError:
                            continue  # Skip invalid values

                # Get the smallest number
                smallest_number = min(numbers) if numbers else None
                if smallest_number:
                    result["diamond_carats"] = [str(smallest_number).strip()]
                    break
                break
            else:
                result["diamonds"] = False

        found_stones = []
        added = set()
        # Collect unique matched stones
        for stone_data in description:
            for stone in materials_data["gemstones"][f'{region}']:
                if stone.lower().replace("-", " ") in stone_data.lower() and stone not in added:
                    found_stones.append(stone)
                    added.add(stone)

        # # Prepare result dict
        # Apply your rule: max 2, but skip duplicate
        if len(found_stones) == 0:
            result["gemstone"] = []
        elif len(found_stones) == 1:
            result["gemstone"] = [{str(found_stones[0]).capitalize(): None}]
        elif len(found_stones) >= 2:
            for fs in found_stones:
                result["gemstone"] = [{str(found_stones[0]).capitalize(): None}]
            if found_stones[0].lower() == found_stones[1].lower():
                result["gemstone_2"] = []
            else:
                result["gemstone_1"] = [{found_stones[0]: []}]
                result["gemstone_2"] = [{found_stones[1]: []}]

        # Parse colors
        if color == []:
            for color_data in description:
                for color in materials_data["colors"][f'{region}']:
                    if color.lower() in (color_data).lower():
                        result["color"] = [f'{color}']
        else:
            result["color"] = color

        if result["size"] == [] and size_list != []:
            result["size"] = size_list

        # Update the data dictionary
        data.update(result)

    except Exception as e:
        logging.error(f"Error parsing material data: {e}")


def parse_data(response, materials_data,region,link):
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
        if region == 'cn':
            price = html_content.xpath('//div[contains(@class,"component__price")]//text()')
            price = price[0].replace('¥','').replace(',','').strip()
            currency = 'CNY'
            product_url = html_content.xpath('//link[@rel="canonical"]/@href')[0].strip()
            sku = ''
            content_des = html_content.xpath('//div[contains(@class,"wrap-content__desc")]//p//text()')
            if not content_des:
                content_des = html_content.xpath('(//div[contains(@class,"wrap-content__desc")])[1]//text()')
            for s in content_des:
                if "编号" in s:
                    sku = s.split('：')[-1].strip()
            # image_url = html_content.xpath('//li[contains(@id,"products-image")]/button//div/img/@src')
            image_url = html_content.xpath('//div/@data-pswp-src')[0]
            description = html_content.xpath('//div[contains(@class,"item-shortDesc")]/following-sibling::div//div[contains(@class,"content__desc")]/text()')
            details_data_str = ''
            if description != []:
                description = ' '.join(description)
                if content_des:
                    details_data_str = ' '.join(content_des)
            else:
                if content_des:
                    description = ' '.join(content_des)
                else:
                    description = ''
            brand = 'CELINE'
            category = ''
            product_name = html_content.xpath('//div[contains(@class,"component__name")]//text()')[0].strip()
            language = html_content.xpath('//html/@lang')[0].split('-')[0]
            # language = '中文（简体)'
            category_type_list = ['戒指','耳环','项链','手镯','手链','耳钉','胸针','bracelet','necklace','ring','earring']
            sub_category = ''
            for c in category_type_list:
                if c.lower() in product_name.lower():
                    sub_category = c
                elif c.lower() in link.lower():
                    sub_category = c
            if sub_category == '':
                sub_category = "Others"
            details_data = content_des
            # details_data_str = ''
            color = html_content.xpath('//div[contains(@class,"__color-name")]/text()')
            size_list = html_content.xpath('//div[contains(@class,"size-container")]/text()')
            if size_list:
                # Strip leading/trailing spaces **but keep** the final '\n' if it's part of the text
                size_list = [item.strip().rstrip() + '\n' if item.endswith('\n') else item.strip() for item in
                                size_list]
        else:
            # variant_urls = html_content.xpath('//ul[contains(@class,"m-selector__list")]/li[contains(@data-gtm-variant-choice,"Color")]/a/@href')
            structured_data = html_content.xpath('//script[@type="application/ld+json"]/text()')
            structured_data = json.loads(structured_data[0]) if structured_data else {}

            content_pagedataview_main_data = html_content.xpath('//link[@rel="manifest"]/following-sibling::*[1][self::script]/text()')
            content_pagedataview_main_data = ' '.join(content_pagedataview_main_data)
            content_pagedataview = content_pagedataview_main_data.split('window.pageViewData = ')[-1].split('};')[0]
            content_pagedataview_dict = content_pagedataview + '}'
            content_pagedataview_data = json.loads(content_pagedataview_dict) if structured_data else {}

            content_spagedataview = content_pagedataview_main_data.split('window.specificPageViewData = ')[-1].split('};')[0]
            content_spagedataview_dict = content_spagedataview + '}'
            content_spagedataview_data = json.loads(content_spagedataview_dict) if structured_data else {}

            details_data = html_content.xpath('//button[contains(text(),"DETAILS")]/following-sibling::div//p//text()')
            if not details_data:
                details_data = html_content.xpath('//button[contains(text(),"DETAILS")]/following-sibling::div/div/div//text()')
            details_data_str = ' '.join(details_data)
            pdp_data = structured_data.get('@graph',[])
            price = ""
            currency = ""
            product_url = ""
            sku = ""
            image_url = ""
            description = html_content.xpath(
                '//button[contains(text(),"Description")]/following-sibling::div/div/div/text()')
            if description:
                description = ' '.join(description)
            else:
                description = details_data_str
                details_data_str = ''
            if pdp_data:
                for p in range(len(pdp_data)):
                    graph_type = structured_data.get('@graph',{})[p].get('@type','')
                    if graph_type == "Product":
                        product_url = structured_data.get('@graph',[])[p].get('offers',{}).get('url','')
                        sku = structured_data.get('@graph',[])[p].get('sku','')
                        image_url = structured_data.get('@graph',[])[p].get('image',[])[0].get('contentUrl','')
                        price = structured_data.get('@graph',[])[p].get('offers',{}).get('price','')
                        currency = structured_data.get('@graph',[])[p].get('offers',{}).get('priceCurrency','')

            brand = content_spagedataview_data.get('products')[0].get('brand','')
            category = content_spagedataview_data.get('products')[0].get('category','')
            product_name = content_spagedataview_data.get('products')[0].get('name','')
            language = content_pagedataview_data.get('language','')
            sub_category = content_pagedataview_data.get('pageSubSubCategory','')
            if not sub_category:
                category_type_list = ['戒指', '耳环', '项链', '手镯', 'bracelet', 'necklace', 'earring', 'ring']
                sub_category = ''
                for c in category_type_list:
                    if c.lower() in product_name.lower():
                        sub_category = c
                        break
                    elif c.lower() in link.lower():
                        sub_category = c
                        break
                if sub_category == '':
                    sub_category = "Others"
            if price != "":
                price = price.replace(',','')
                price = int(float(price.strip()))
            color = html_content.xpath('//div[contains(@class,"m-selector--color")]/p/text()')
            size_list = html_content.xpath('//div[contains(@class,"m-selector--size")]//ul/li/input/@data-value')
            if size_list:
                # Strip leading/trailing spaces **but keep** the final '\n' if it's part of the text
                size_list = [item.strip().rstrip() + '\n' if item.endswith('\n') else item.strip() for item in
                                size_list]

        if price is None:
            price = "N/A"

        if price=='' or price=="N/A":
            currency = "N/A"

        page_url = link.split('&url=')[1]

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': str(brand).upper(),
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': language,
            'product_url': page_url,
            'product_name': product_name.replace('  ',' '),
            'product_code': sku,
            'price': price,
            'currency': currency,
            'subcategory': sub_category.capitalize(),
            'product_image_url': image_url,
            'product_description_1': crawl_obj.clean_text(description),
            'product_description_2': crawl_obj.clean_text(details_data_str),
            'product_description_3': ''
        }

        try:
            parse_material_data(product_name, details_data, data, materials_data, region, color, size_list)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)

        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return sku
    except Exception as e:
        logging.error(f"Error parsing data: {e}", exc_info=True)


def fetch_product_data(link, token, cookies, materials_data,platform, region):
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
    max_retries = 5
    retry_delay = 1  # Initial delay in seconds
    product_code = None
    for attempt in range(max_retries):
        try:
            response = get_response(region,platform,link,attempt)
            html_content = html.fromstring(response.text)
            if '.cn' in link:
                variant_urls = html_content.xpath('//div[contains(@class,"_color-container")]/div/a/@href')
                if variant_urls:
                    for v_url in variant_urls:
                        if 'https://www.celine.cn' not in v_url:
                            v_url = 'https://www.celine.cn' + v_url
                        if v_url not in v_url_temp:
                            v_url = f"http://api.scrape.do?token={token}&url={v_url}"
                            response = get_response(region,platform,link,attempt)
                            product_code = parse_data(response, materials_data, region,v_url)
                            v_url_temp.append(v_url)
            else:
                variant_urls = html_content.xpath('//ul[contains(@class,"m-selector__list")]/li[contains(@data-gtm-variant-choice,"Color")]/a/@href')
                if variant_urls:
                    for v_url in variant_urls:
                        if 'https://www.celine.com' not in v_url:
                            v_url = 'https://www.celine.com' + v_url
                        if v_url not in v_url_temp:
                            v_url = f"http://api.scrape.do?token={token}&url={v_url}"
                            response = get_response(region,platform,link,attempt)
                            product_code = parse_data(response, materials_data, region,v_url)
                            v_url_temp.append(v_url)
                v_url_temp.clear()
            break  # Exit the loop if successful
        except Exception as e:
            logging.error(f"Attempt {attempt + 1} failed for {link}: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
                retry_delay *= 2  # Exponential backoff
            else:
                logging.error(f"All {max_retries} attempts failed for {link}. Giving up.")

    if response:
        page_hash = str(region) + "_" + str(product_code)
        crawl_obj.pagesave(response, platform, region, page_hash, "pdp")

if __name__ == '__main__':

    # Validate input files
    links_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    cookies, headers, cookies_cn, headers_cn, headers_pdp = crawl_obj.load_cookies_headers(args.platform, args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Load links
    try:
        links = get_unique_urls(links)
    except Exception as e:
        logging.error(f"Error loading links: {e}")
        exit(1)


    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, token, cookies, materials_data, args.platform, args.region), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)
