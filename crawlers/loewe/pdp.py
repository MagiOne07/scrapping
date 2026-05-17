import asyncio
import codecs
import datetime
import json
import concurrent.futures
import re
import sys
import time
from queue import Queue

import requests
from lxml import html
import os
import logging
import argparse
from dotenv import load_dotenv
from playwright.async_api import async_playwright


# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

# Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Loewe.")

parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Loewe')")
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
    """
    result1 = {
        "size": [],
        "material": [],
        "diamonds": False,
        "diamond_carats": [],
        "gemstone": [],
    }

    if region == 'cn':  # NOTE : This is for when you scrape for chinese domaain.
        try:
            match = re.search(r'key:"材质",value:"(.*?)"', html_content)
            if "\\u002" in match.group(1):
                raw = match.group(1)

                # Step 1: Decode Unicode escape (e.g., \\u002F -> /)
                intermediate = raw.encode('utf-8').decode('unicode_escape')

                # Step 2: Fix mis-decoded UTF-8 (which was treated as Latin-1)
                material_decoded = intermediate.encode('latin1').decode('utf-8')

                # Step 3: Save result
                result1['material'] = [material_decoded]

            else:
                material = match.group(1)
                result1["material"] = [material]
        except:
            logging.warning("Not getting material.")


        try:
            match2 = re.search(r'key:"尺寸",value:"(.*?)"', html_content)
            if match2:
                if '\\u002' in match2.group(1):
                    size = match2.group(1).encode('utf-8').decode('unicode_escape')
                else:
                    size = match2.group(1)
                result1['size'] = [size]
                print("尺寸:", size)

        except Exception as e:
            logging.warning(f"Not getting size. Error: {e}")
            result1['size'] = []

        except:
            logging.warning("Not getting size.")

        try:
            gemstone_category_list = materials_data['gemstones'][args.region]

            # Normalize the name for comparison
            name_lower = data['product_description_1'].lower()
            name_words = set(name_lower.split())

            gemstone_ = [
                {gemstone: None} for gemstone in gemstone_category_list if gemstone in name_words
            ]

            result1['gemstone'] = gemstone_

        except Exception as e:
            logging.error(f"Failed to extract Gemstone: {e}")
            result1["gemstone"] = []

        data.update(result1)

    else:  # NOTE : This is for others domains except CN like US, UK,...etc.
        try:
            try:
                result1["material"] = [html_content.get('c_schema_data', {}).get('productSchema', {}).get('material', [])]
            except (json.JSONDecodeError, IndexError):
                result1["material"] = []
                logging.warning("Failed to parse material data as JSON.")


            # TODO: Gemstone
            try:
                gemstone_category_list = materials_data['gemstones'][args.region]
                # sub_category_list = materials_data['subcategory'][args.region]

                # Normalize the name for comparison
                name_lower = data['product_description_1'].lower()
                name_words = set(name_lower.split())

                gemstone_ = [
                    {gemstone: None} for gemstone in gemstone_category_list if gemstone in name_words
                ]

                result1['gemstone'] = gemstone_

            except Exception as e:
                logging.error(f"Failed to extract Gemstone: {e}")
                result1["gemstone"] = []

            try:
                sizes = html_content.get('c_pdpColorSwatches')[0]['sizeSwatches']
                result1['size'] = [size['displayValue'] for size in sizes]
            except:
                result1['size'] = []

            try:
                # Only fallback if 'size' is in the name of the variation attribute
                variation_attrs = html_content.get('variationAttributes')
                for attr in variation_attrs:
                    attr_name = attr.get('name', '').lower()
                    if 'size' in attr_name:
                        result1['size'] = [val['name'] for val in attr.get('values', [])]
                        break  # Use the first 'size' match only
            except Exception as e:
                logging.warning(f"Size fallback failed: {e}")

            # Update the data dictionary
            data.update(result1)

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
    try:
        html_content = html.fromstring(response.text)
        if region == 'cn':
            try:
                price = html_content.xpath("//span[@class='font-price']//text()")
                price = int(price[0].strip("¥").replace(",", "").strip())
            except Exception as e:
                logging.error(f"Failed to extract price: {e}")
                price = "N/A"
            try:
                product_name = html_content.xpath('//h1[@class="product-detail-page__left-name"]//text()')
                product_name = product_name[0]
            except Exception as e:
                logging.error(f"Failed to extract product name: {e}")
                product_name = None

            # Construct product data dictionary
            try:
                product_code = link.split('/')[-1]
            except:
                product_code = ""


            # Product image URL
            try:
                # Extracting script data
                script_data = html_content.xpath('//script[contains(text(), "pdp")]//text()')

                if script_data:  # Check if script_data is not empty
                    script_data = script_data[0]  # Get the first matching text
                    match = re.search(r'defaultImage:"([^"]+)"', script_data)

                    if match:
                        encoded_url = match.group(1)
                        # Decode the URL
                        product_image_url = codecs.decode(encoded_url, 'unicode_escape').replace('\\', '')
                    else:
                        logging.error("defaultImage not found in the script data.")
                        product_image_url = " "
                else:
                    logging.error("No script data found containing the pattern 'i;return'.")
                    product_image_url = " "

            except Exception as e:
                logging.error(f"Failed to extract product image URL: {e}")
                product_image_url = " "

            if product_image_url == " ":
                try:
                    # Step 1: Extract script tag that contains the image data
                    script_data_list = html_content.xpath('//script[contains(text(), "source_url")]//text()')

                    if script_data_list:
                        script_data = script_data_list[0]

                        # Step 2: Regex to get source_url value
                        match = re.search(r'source_url\s*:\s*"([^"]+)"', script_data)

                        if match:
                            encoded_url = match.group(1)

                            # Step 3: Decode unicode-escaped URL
                            product_image_url = codecs.decode(encoded_url, 'unicode_escape').replace('\\', '')
                        else:
                            print("'source_url' key not found in the script.")
                    else:
                        print("No script tag containing 'source_url' found.")
                except Exception as e:
                    print(f"Error extracting source image: {e}")

            # Color
            try:
                color_list = []
                color_text = html_content.xpath('//div[@class="product-add-wish-result__product-color"]//text()')
                raw_text = color_text[0].strip()  # '颜色：黑色'
                _, color_cn = raw_text.split('：')  # Split using Chinese colon
                color_cn = color_cn.strip()
                color_list.append(color_cn)
            except Exception as e:
                logging.error(f"Failed to extract color: {e}")
                color_list = []

            # Descriptions extraction
            try:
                # Extracting description from the script
                description_text = html_content.xpath('//script[contains(text(), "description:")]//text()')

                if description_text:  # Check if the description text is not empty
                    description_text = description_text[0]  # Get the first matching text
                    match = re.search(r'description\s*:\s*"([^"]+)"', description_text)

                    if match:
                        description = match.group(1)  # Extract description if found
                    else:
                        logging.error("Description not found in the script data.")
                        description = None
                else:
                    logging.error("No script data found containing the pattern 'description:'.")
                    description = None

            except Exception as e:
                logging.error(f"Failed to extract product description: {e}")
                description = None
            structured_data = response.text
        else:
            # Extract structured data (JSON-LD)
            try:
                structured_data_script = html_content.xpath(
                    '//script[contains(text(), "Product") and contains(text(), "@type")]/text()')
                structured_data = json.loads(structured_data_script[0]) if structured_data_script else {}

                target_product = None

                for query in structured_data['__PRELOADED_STATE__']['__reactQuery']['queries']:
                    state_data = query.get('state', {}).get('data')

                    if isinstance(state_data, dict) and 'minOrderQuantity' in state_data:
                        target_product = state_data
                        break

                # Now you can get the dynamic price from:
                if target_product:
                    price = target_product.get('price', 'N/A')
                    product_name = target_product.get('c_gtm_data').get('name', " ")
                    description = target_product.get('shortDescription', None)
                    description = crawl_obj.clean_text(description)

                    product_image_url = "https://www.loewe.com" + target_product.get('c_imageURL', " ")

                    color_list = []
                    color_list.append(target_product.get('c_schema_data').get('productSchema').get('color', []))

                    product_code = target_product.get('id', "")

                    structured_data = target_product
                else:
                    print("No product with 'minOrderQuantity' found.")
            except Exception as e:
                logging.error(f"Failed to extract or parse structured product JSON: {e}")
                structured_data = {}

        try:
            language = crawl_obj.get_language(args.region)
        except Exception as e:
            logging.error(f"Failed to extract language: {e}")
            language = "N/A"

        # Product URL
        try:
            product_url = link
        except Exception as e:
            logging.error(f"Failed to extract product URL: {e}")
            product_url = None

        # Subcategory
        # TODO
        try:
            sub_category_list = materials_data['subcategory'][args.region]

            # Normalize the name for comparison
            name_lower = product_name.lower()
            if args.region == "cn":
                name_words = name_lower
            else:
                name_words = set(name_lower.split())

            sub_category_ = [
                category for category in sub_category_list if category in name_words
            ]
            sub_category_ = sub_category_[0]
        except Exception as e:
            logging.error(f"Failed to extract subcategory: {e}")
            sub_category_ = "other"

        # Extract currency
        try:
            currency = crawl_obj.get_currency(args.region)
        except Exception as e:
            logging.error(f"Failed to extract currency: {e}")
            currency = "N/A"

        try:
            description_text = " ".join(html_content.xpath("//table[@class='table-informations u-pad-b-sm']//text()"))
            description_data1 = re.sub(r'\s+', ' ', description_text).strip()
        except Exception as e:
            logging.error(f"Failed to extract product description 2: {e}")
            description_data1 = None

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'LOEWE',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': language,
            'product_url': product_url,
            'product_name': product_name,
            'product_code': product_code,
            'price': price,
            'currency': currency,
            'subcategory': sub_category_,
            'product_image_url': product_image_url,
            'product_description_1': description, # todo getting error: TypeError: expected string or bytes-like object
            'product_description_2': description_data1,
            'product_description_3': None,
            'color': color_list
        }

        # Parse materials and queue the result
        try:
            parse_material_data(structured_data, data['product_description_1'], data, materials_data, region)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)

        # Push to output queue
        if product_name and product_image_url != " ":
            data_queue.put(data)

            logger.info("Product data parsed and added to queue.")
        return product_code
    except Exception as e:
        logging.error(f"Unhandled error while parsing full product data: {e}", exc_info=True)


def fetch_product_data(link, token, cookies, headers, materials_data, platform, region):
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
    api_url = f"https://api.scrape.do/?token={token}&geoCode={region}&url={link}"

    max_retries = 5
    retry_delay = 1  # Initial delay in seconds
    for attempt in range(max_retries):
        try:
            if region == 'cn':  # NOTE : This is for handle Chines domain request.
                response = requests.get(
                    api_url,
                    cookies=cookies,
                    headers=headers,
                )
            elif region == 'jp':
                response = requests.get(
                    api_url,
                    headers=headers,
                )
            else:
                response = requests.get(
                    link,
                    headers=headers,
                    cookies=cookies
                )

            logging.info(f"Attempt {attempt + 1}: Status Code: {response.status_code}")
            if response.status_code != 200:
                raise Exception(f"HTTP Error: Status Code {response.status_code}")

            expected_language = crawl_obj.get_language(args.region)
            tree = html.fromstring(response.text)
            html_lang = tree.xpath("//html/@lang")
            detected_lang = html_lang[0] if html_lang else None

            if not detected_lang or expected_language not in detected_lang:
                logging.warning(f"Language mismatch: expected '{expected_language}', got '{detected_lang}'")
                if attempt < 5:
                    raise Exception("Language mismatch")

            # If everything is OK, break the retry loop

            if response:
                product_code = parse_data(response, materials_data, region, link)
                page_hash = str(region) + "_" + str(product_code)
                crawl_obj.pagesave(response, platform, region, page_hash, "pdp")

        except Exception as e:
            logging.error(f"Attempt {attempt + 1} failed for {link}: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
                retry_delay *= 2  # Exponential backoff
            else:
                logging.error(f"All {max_retries} attempts failed for {link}. Giving up.")


async def capture_request_with_auth(url: str):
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


if __name__ == '__main__':
    # Validate input files
    links_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data and links
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    cookies1, headers = crawl_obj.load_cookies_headers(args.platform, args.region)

    cookies, headers1, auth = asyncio.run(capture_request_with_auth(links[0]))

    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(
            lambda link: fetch_product_data(link, token, cookies, headers, materials_data, args.platform, args.region),
            links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)
