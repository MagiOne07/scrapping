import datetime
import json
import concurrent.futures
import re
import sys
from queue import Queue
from lxml import html
import os
import logging
import argparse
from dotenv import load_dotenv
from parsel import Selector

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

# Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from van cleef arpels clips brooch.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'van cleef arpels clips brooch')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()


# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj = Crawler(platform=args.platform, region=args.region)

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
        "size": [],
        "material": [],
        "diamonds": False,
        "diamond_carats": [],
        "gemstone": [],
        "color": []
    }
    try:
        html_text = html_content.xpath('//*[@class="vca-pdp-temp"]/text()')
        if not html_text:
            raise ValueError("No valid HTML text found")
        html_text = str(html_text[0]).strip()
        tree = Selector(text=html_text)
        try:
            size_element = tree.xpath("//dt[contains(text(),'SIZE') or contains(text(),'Size') or contains(text(),'size')]/following-sibling::dd[@class='vca-body-02']/text()[normalize-space()]").get()
            if size_element:
                size_parts = size_element.split(':')
                size = size_parts[-1].strip() if len(size_parts) > 1 else size_element.strip()
                result["size"] = [size]
        except Exception as e:
            logger.warning(f"Size parsing failed: {e}", exc_info=True)

        try:
            missing_material = tree.xpath('//p[@class="vca-pdp-i-marketing-desc vca-body-01 vca-mb-25"]/text()').get()
            missing_material = re.search(r"18K[^,]*", missing_material)

            material_data = [description] if "18K" in description else [
                missing_material.group(0) if missing_material else description]

            # Parse material data
            for material in material_data:
                for metal in materials_data.get("metals", [])[region]:
                    if metal.lower() in material.lower():
                        result["material"] = [material.split(',')[0].strip().lower()]
                        break
        except Exception as e:
            material_data = {}
            logger.warning(f"Material extraction failed: {e}", exc_info=True)

        try:
            diamond_data = tree.xpath('//h2//span[@class="visually-hidden"]/../text()[normalize-space()]').getall()
            # material_data = [description] if [description] else [description_1]

            patterns = [
                r"(?:\d+\s*stones,\s*)?(\d*\.\d+)\s*carat",
                r"(?:\d+\s*stones,\s*)?(\d*,\d+)\s*carat",
                r"(?:\d+\s*stones,\s*)?(\d*,\d+)\s*carats",
                r"(?:\d+\s*stones,\s*)?(\d*\.\d+)\s*carats"
            ]
            gemstones = {}
            unique_gemstones = set()

            for stone in diamond_data:
                stone_lower = stone.lower().replace('-', ' ')
                for stones in materials_data.get("gemstones", [])[region]:
                    if stones.lower() in stone_lower:
                        gemstone_name = stone.split(':')[0].strip()
                        carat_value = None

                        for pattern in patterns:
                            carats_match = re.search(pattern, stone)
                            if carats_match:
                                carat_value = carats_match.group(1).replace(',', '.')
                                break

                        if "diamond" in gemstone_name.lower():
                            result["diamonds"] = True
                            if carat_value:
                                result["diamond_carats"] = [carat_value]
                        else:
                            if gemstone_name not in unique_gemstones:  # Ensure uniqueness
                                gemstones[gemstone_name] = carat_value if carat_value else None
                                unique_gemstones.add(gemstone_name)
            try:
                result["gemstone"] = [gemstones] if gemstones else []
            except Exception as e:
                logger.warning(f"Gemstone detection failed: {e}", exc_info=True)
        except Exception as e:
            logger.warning(f"Diamond script JSON parsing failed: {e}", exc_info=True)

        try:
            for color_data in material_data:
                for color in materials_data.get("colors", [])[region]:
                    if color.lower() in color_data.lower():
                        result["color"] = [color]
                        break
        except Exception as e:
            logger.warning(f"Color extraction failed: {e}", exc_info=True)

        # Update the data dictionary
        data.update(result)

    except Exception as e:
        logger.error(f"Unhandled exception in parse_material_data: {e}", exc_info=True)


def parse_data(response, materials_data, region,url):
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
        if response.status_code == 200 and response.text.strip():
            link = response.url
            html_content = html.fromstring(response.text)

            try:
                pro_first_json = html_content.xpath('//hr[@class="vca-hr-light vca-show-on-mobile-only"]/..//script[@type="application/ld+json"]/text()')[0]
                small_json = json.loads(pro_first_json)
            except Exception as e:
                logger.warning(f"Pro_first_json extraction failed: {e} : {link}", exc_info=True)
                small_json = {}
            currency = ''
            try:
                currency = small_json['offers']['priceCurrency']
                if not currency:
                    currency = 'N/A'
            except Exception as e:
                logger.warning(f"Currency parsing failed: {e} : {link}", exc_info=True)

            try:
                price_path = html_content.xpath('//section[@class="vca-product vca-product-v1 vca-component"]/@data-tracking')[0]
                price_json = json.loads(price_path)
            except Exception as e:
                logger.warning(f"price_json parsing failed: {e} : {link}", exc_info=True)
                price_json = {}

            price = ''
            try:
                product_info = price_json[0]
                price = product_info['price']
                if "N/A" not in price:
                    price = re.sub(r"\.\d+", "", price)
                elif price == "N/A":
                    price = 'N/A'
            except Exception as e:
                logger.warning(f"Price parsing failed: {e}", exc_info=True)
                product_info = {}

            item_brand = ''
            try:
                item_brand = product_info["item_brand"] if "item_brand" in product_info else product_info["productbrand"]
            except Exception as e:
                logger.warning(f"Brand Name parsing failed: {e}", exc_info=True)

            sub_category = ''
            try:
                sub_category = product_info["item_category"] if "item_category" in product_info else product_info[
                    "productcategory"]
            except Exception as e:
                logger.warning(f"Sub Category parsing failed: {e}", exc_info=True)

            reference_id = ''
            try:
                reference_id = small_json['sku']
            except Exception as e:
                logger.warning(f"Reference ID parsing failed: {e}", exc_info=True)

            product_url = ''
            try:
                product_url = html_content.xpath('//section[@class="vca-product vca-product-v1 vca-component" ]/@data-product-page-path')[0]
                product_url = f'https://www.vancleefarpels.com{product_url}'
            except Exception as e:
                logger.warning(f"Product URL parsing failed: {e}", exc_info=True)

            image_url = ''
            try:
                image_url = small_json['image'][0]
            except Exception as e:
                logger.warning(f"Product Image parsing failed: {e}", exc_info=True)

            description = ''
            try:
                description = html_content.xpath('//h1[@class="vca-pdp-name vca-listing-03"]/span/text()')[0].strip()
            except Exception as e:
                logger.warning(f"Product Description parsing failed: {e}", exc_info=True)

            try:
                html_text = html_content.xpath('//*[@class="vca-pdp-temp"]//text()')
                if not html_text:
                    raise ValueError("No valid HTML text found")
                html_text1 = str(html_text[0]).strip()
                tree = Selector(html_text1)
            except Exception as e:
                logger.warning(f"html Text parsing failed: {e}", exc_info=True)
                tree = []


            description_2 = ''
            try:
                all_dis_2 = []
                desc_2 = small_json['description']
                if desc_2:
                    all_dis_2.append(desc_2)
                ref = tree.xpath('//*[contains(text(),"REFERENCE")]/text()').get()
                ref_id = tree.xpath('//dt[contains(text(),"REFERENCE")]/../dd/text()').get()
                if ref:
                    refs = f"{ref} : {ref_id}"
                    all_dis_2.append(refs)
                stone = tree.xpath('//dt[@class="vca-capital-link"]//*[contains(text(),"STONE")]/text()').get()
                stone_dis = tree.xpath('//*[contains(text(),"STONE")]/../following-sibling::dd[1]//text()[normalize-space()]').getall()
                stone_dis_cleaned = []
                for text in stone_dis:
                    cleaned = text.replace('STONE', '').strip()
                    if cleaned:
                        stone_dis_cleaned.append(cleaned)

                stone_dis_str = ', '.join(stone_dis_cleaned)
                if stone and stone_dis:
                    stones = f"{stone} : {stone_dis_str}"
                    all_dis_2.append(stones)
                clasp = tree.xpath('//dt[contains(text(),"CLASP")]/text()').get()
                clasp_dis = tree.xpath('//*[contains(text(),"CLASP")]/following-sibling::dd[1]/text()').get()

                if clasp:
                    clasps = f"{clasp} : {clasp_dis}"
                    all_dis_2.append(clasps)
                size = tree.xpath("//dt[contains(text(),'SIZE') or contains(text(),'Size') or contains(text(),'size')]/text()").get()
                size_dis = tree.xpath("//dt[contains(text(),'SIZE') or contains(text(),'Size') or contains(text(),'size')]/following-sibling::dd[1]/text()").get()
                if size:
                    sizes = f"{size} : {size_dis}"
                    all_dis_2.append(sizes)

                description_2 = " | ".join(all_dis_2).replace('','').strip()

            except Exception as e:
                logger.warning(f"Product Description_2 parsing failed: {e}", exc_info=True)

            product_name = ''
            try:
                product_name = small_json['name']
            except Exception as e:
                logger.warning(f"Product Name parsing failed: {e}", exc_info=True)

            language = "en"

            if "N/A" in price:
                currency = "N/A"

            # Construct product data dictionary
            product_code = reference_id if reference_id else ''
            if product_code:
                data = {
                    'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                    'brand': str(item_brand.upper()),
                    'category': 'JEWELRY',
                    'country': region.upper(),
                    'language': language,
                    'product_url': product_url,
                    'product_name': product_name,
                    'product_code': reference_id,
                    'price': price,
                    'currency': currency,
                    'subcategory': sub_category,
                    'product_image_url': image_url,
                    'product_description_1': crawl_obj.clean_text(description),
                    'product_description_2': crawl_obj.clean_text(description_2),
                    'product_description_3': '',
                }

                # Parse materials and queue the result
                try:
                    parse_material_data(html_content, description, data, materials_data, region)
                except Exception as e:
                    logger.warning(f"Material parsing failed: {e}", exc_info=True)

                data_queue.put(data)
                logger.info("Product data parsed and added to queue.")
                return product_code
            else:
                datas = {
                    'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                    'brand': 'VCA',
                    'category': 'JEWELRY',
                    'country': region.upper(),
                    'language': language,
                    'product_url': url,
                    'product_name': '',
                    'product_code': '',
                    'price': '',
                    'currency': '',
                    'subcategory': '',
                    'material': [],
                    'size': [],
                    'diamonds': '',
                    'diamond_carats': [],
                    "gemstone": [],
                    "color": [],
                    'product_image_url': '',
                    'product_description_1': '',
                    'product_description_2': '',
                    'product_description_3': '',
                }
                data_queue.put(datas)
                logger.info("Product data parsed and added to queue.")
                return product_code
    except Exception as e:
        logging.error(f"Error parsing data: {e} : {url}")


def fetch_product_data(link, cookies, headers, materials_data, platform, region):
    """
    Fetches product data from the given URL using an external scraping API and processes
    the response data. Employs exponential backoff for retry attempts in case of request
    failures.

    Args:
        link (str): The URL of the webpage to retrieve product data from.
        # token (str): The API token to authenticate with the scraping service.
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
    args = {
        "url": link,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies": cookies,
        "use_impersonate": True
    }
    response = crawl_obj.fetch_page(**args)
    if response:
        product_code = parse_data(response, materials_data, region, link)
        page_hash = str(region) + "_" + str(product_code)
        crawl_obj.pagesave(response, platform, region, page_hash, "pdp")


if __name__ == '__main__':
    # Validate input files
    links_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data and links
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    cookies, headers = crawl_obj.load_cookies_headers(args.platform, args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(
            lambda link: fetch_product_data(link, cookies, headers, materials_data, args.platform, args.region),
            links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)


