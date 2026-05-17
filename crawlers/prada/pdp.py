import sys
import urllib
from urllib.parse import urlparse
import datetime
import json
import concurrent.futures
import re
from queue import Queue
from lxml import html
import os
import logging
import argparse
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()
# Configure logging
parser = argparse.ArgumentParser(description="Scrape product links from Prada.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Prada')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)
# Thread-safe queue for storing data
data_queue = Queue()

def parse_material_data(product_info, description, data, materials_data, region, description_diamond):
    logger.info("Parsing material, gemstone, and size details from the product data.")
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
        "diamonds": False,
        "diamond_carats": [],
        "gemstone": []
    }
    try:
        languages = ['en', 'fr', 'ja', 'ko', 'zh', 'ae', 'au', 'ch', 'jp', 'hk', 'kr', 'sg', 'tw', 'uk', 'us']
        materials_data_stones = []
        materials_data_colour = []
        for lang in languages:
            materials_data_colour.extend(materials_data['colors'].get(lang, []))
            materials_data_stones.extend(materials_data['gemstones'].get(lang, []))

        materials = []
        try:
            for attribute in product_info['attributes']:
                if 'identifier' in attribute:
                    if attribute['identifier'] == 'MaterialGroup':
                        for value in attribute['values']:
                            if 'value' in value:
                                materials.append(value['value'])
        except Exception as materials:
            logger.error(f"Error while extracting 'MaterialGroup' materials: {materials}", exc_info=True)
        sizeList = []
        try:
            for size in product_info['sizeCodes']:
                sizeList.append(size.get('value', ''))
        except Exception as size_data:
            # Log the full traceback to help debug malformed or unexpected data
            logger.error(f"Error while extracting size data : {size_data}", exc_info=True)

        result["material"] = list(set(materials))

        if sizeList:
            result['size'] = sizeList
        else:
            result['size'] = sizeList

        # Check for diamonds and extract carat information
        try:
            diamond_list = ['diamond', 'diamant', 'diamanten', '钻石']
            if any(word in description_diamond for word in diamond_list) or any(word in data['product_name'] for word in diamond_list):
                result["diamonds"] = True
                product_description_2 = product_info.get('shortDescription', '')
                patterns = [r"(\d*.\d+)\s*ct"]
                diamond_carats = []
                for pattern in patterns:
                    carats_match = re.search(pattern, product_description_2)
                    if carats_match:
                        diamond_carats_single = carats_match.group(1).replace(',', '.')
                        diamond_carats.append(diamond_carats_single)
                        break
                result["diamond_carats"] = diamond_carats
        except Exception as e:
            logger.error(f"Error while processing diamond detection or carat extraction: {e}", exc_info=True)

        # Parse gemstones
        try:
            gemstones_found = [stone.lower().replace("-", " ") for stone in materials_data_stones
                               if stone.lower().replace("-", ' ') in (description or '').lower()
                               and stone.lower().replace("-", ' ') in (description_diamond or '').lower()
           ]
        except Exception as e:
            logger.error(f"Error while extracting gemstones from description: {e}", exc_info=True)
            gemstones_found = []
        try:
            gem_stone_list=[]
            if gemstones_found:
                gemstones_found = list(set(gemstones_found))
                if "mother of pearl" in gemstones_found:
                    gemstones_found.remove("pearl")
                gem_stone_list.extend({gems.strip(): None} for gems in gemstones_found)
            if gem_stone_list:
                gemstones = list({tuple(sorted(d.items())): d for d in gem_stone_list}.values())
                output = []
                for item in gemstones:
                    for name, value in item.items():
                        for color in materials_data_colour:
                            name = name.replace(color, '').strip()
                        output.append({name: value})
                result['gemstone'] = output
            else:
                result['gemstone'] = []
        except Exception as e:
            logger.error(f"Error while processing gemstones: {e}", exc_info=True)
        try:
            color = []
            colorData = product_info.get('colors', '')
            color.append(colorData)
            result["color"] = color
        except Exception as e:
            logger.error(f"Error while extracting color data: {e}", exc_info=True)
        # Update the data dictionary
        data.update(result)
    except Exception as e:
        logging.error(f"Error parsing material data: {e}")


def parse_data(response, materials_data, region, link):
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
    logger.info("Product data extractions started...")
    try:
        html_content = html.fromstring(response.text)
        structured_data = html_content.xpath("//script[@id='__INITIAL_STATE__']/text()")
        decoded_url = urllib.parse.unquote(structured_data[0][21:-2]) if structured_data else {}
        structured_data = json.loads(decoded_url) if decoded_url else {}
        product_info = structured_data.get('rootModel', {}).get('pdpPrefetched', {})

        prices = product_info.get('price', [])
        if prices:
            for priceUse in prices:
                if priceUse['usage'] == 'Display':
                    price = priceUse['value']
                    break
        else:
            price = ''

        product_url = link
        product_name = product_info.get('name', '')
        if product_name:
            sub_category_list = ["Bracelet", "Ring", "Earring", "Charm", "Brooch", "Necklace", "Pendant", "Cufflinks", "Choker", "Bolotie", "Bolo tie", "Tie clip", "Tieclip", "Headband", "Money clip", "Moneyclip", "Other"]
            sub_category_list.sort(key=len, reverse=True)
            sub_category = 'Other'
            for sub in sub_category_list:
                if sub.lower() in product_name.lower():
                    sub_category = sub
                    break

            if sub_category:
                sub_category_ = sub_category
            else:
                sub_category_ = 'Other'

            try:
                product_code = product_info.get('partNumber', '')
                product_image_url = product_info.get('thumbnail', '')
                product_description_1 = ' '.join(html_content.xpath('//div[@data-element="product-details"]/p/text() | //div[@data-element="product-details"]/p/following-sibling::div/ul/li/text()'))
                description = re.sub(r'\s+', ' ', product_description_1)
                currency = structured_data.get('rootModel', {}).get('genericConfigurations', {}).get('priceConfigurations', {}).get('currentIso', '')

                product_description_use = product_info.get('longdescription', '')

            except Exception as e:
                logger.error(f"Error while extracting product details: {e}", exc_info=True)
                # Set fallback values in case of error
                product_code = product_image_url = description = currency = product_description_use = ''
            try:
                language = 'en'
            except Exception as e:
                logger.error(f"Error while processing language or description: {e}", exc_info=True)
                language = 'en'
                description = ''

            data = {
                'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                'brand': 'PRADA',
                'category': 'JEWELRY',
                'country': region.upper(),
                'language': language,
                'product_url': product_url,
                'product_name': product_name,
                'product_code': product_code,
                'price': price if price else 'N/A',
                'currency': currency if price else 'N/A',
                'subcategory': sub_category_,
                'product_image_url': product_image_url,
                'product_description_1': description,
                'product_description_2': '',
                'product_description_3': ''
            }
            try:
                parse_material_data(product_info, data['product_description_1'], data, materials_data, region, product_description_use)
                data_queue.put(data)
                logger.info("Product data parsed and added to queue.")
                return product_code
            except KeyError as e:
                logger.error(f"KeyError: Missing expected key '{e}' in the data dictionary.")
                return None
            except TypeError as e:
                logger.error(f"TypeError: Invalid type encountered during processing: {e}", exc_info=True)
                return None
            except Exception as e:
                logger.error(f"Unexpected error during processing: {e}", exc_info=True)
                # Return None to signal failure
                return None
    except Exception as e:
        logging.error(f"Error parsing data: {e} {link}")


def fetch_product_data(link, token, cookies, materials_data, platform, region):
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
    request_url = f"https://api.scrape.do/?token={token}&url={urllib.parse.quote(link)}"
    args = {
        "url": request_url,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies": cookies,
        "use_impersonate": False
    }
    response = crawl_obj.fetch_page(**args)
    if response:
        product_code = parse_data(response, materials_data, region, link)
        page_hash = str(region) + "_" + str(product_code)
        crawl_obj.pagesave(response,platform,region,page_hash,"pdp")

if __name__ == '__main__':
    # Validate input files
    links_file, materials_file = crawl_obj.validate_input_files(args.platform,args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data and links
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    cookies,headers = crawl_obj.load_cookies_headers(args.platform,args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    links = list(set(links))

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, token, cookies, materials_data, args.platform, args.region), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform,args.region, data_list)

