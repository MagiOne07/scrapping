import argparse
import json
import logging
import os
import urllib
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from urllib.parse import urlparse, urljoin
import sys

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parse arguments
parser = argparse.ArgumentParser(description="Scrape product links from Pomellato.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Pomellato')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)


def parse_links(response, data_list, region):
    """
    Parses product links from a response, appending them to a provided data list.

    This function extracts product links from a provided HTTP response object by parsing JSON
    data and converting HTML content to find specific anchor tags. It constructs full links
    using a base URL and appends them to the given data list. Additionally, it determines
    if there are more pages to process by checking the presence of a "next" key in the JSON data.
    If any errors occur during this process, they will be logged and the function will return False.

    Arguments:
        response (Response): The HTTP response object from which to parse product links.
        data_list (list): The list to which parsed product links will be appended.
        b_url (str): Base URL used to construct full product links.

    Returns:
        bool: True if there is a 'next' page according to the JSON data; otherwise, False.

    Raises:
        No specific exceptions are raised directly, but any exceptions during processing are logged.
    """
    try:
        logger.info("Parsing product links from response...")
        language_map = {
            'cn': 'zh', 'us': 'en', 'ch': 'en', 'uk': 'en',
            'hk': 'en', 'fr': 'fr',  'jp': 'ja', 'kr': 'ko'
        }
        language = language_map.get(region, '')

        region_map = {
            'cn': 'cn', 'us': 'us', 'ch': 'ch', 'uk': 'gb',
            'hk': 'hk', 'fr': 'fr', 'jp': 'jp', 'kr': 'kr'
        }
        region = region_map.get(region, '')

        data = json.loads(response.text)

        if region.upper() == "CN":
            total_count = data['data']['totalCount']
            urls = data['data']['productList']
            for url in urls:
                url1 = urljoin("https://www.pomellato.cn/products/",url['url'])
                data_list.append(url1)
        else:
            total_count = data['total']['value']
            for each in data.get('hits', []):

                # Building the URL path
                url_path = f"https://www.pomellato.com/{language}_{region}/{each['url_path']}"
                data_list.append(url_path)


        return data_list, total_count
    except Exception as e:
        logger.error(f"Exception occurred while parsing product links: {e}", exc_info=True)
        return []


def process_url(base_url, token, headers, region, platform):
    """
        Processes a URL, scrapes paginated content, and aggregates it into a data list.

        This function iterates over paginated content of a URL, sends requests using a
        browser impersonation technique, and retrieves the data. It handles the
        pagination by checking for the presence of a next page link in the response. The
        data from each page is added to the `data_list`. The function stops when there
        are no more pages to process or if the response is invalid.

        Args:
            base_url (str): The base URL to which pagination and additional parameters
                are appended.
            token (str): The API token used for authentication with the scraping
                service.
            cookies (dict): A dictionary of cookies to send with the requests.
            headers (dict): A dictionary of HTTP headers to send with the requests.
            region (str): The region for which the request should be made.

        Returns:
            list: A list containing the aggregated data from all processed pages.
        """
    data_list = []
    page = 0

    if region.upper() == 'CN':
        params = {
            'urlPath': 'jewelry.html',
            'pageSize': '12',
            'returnAll': '0',
            'sort': 'new',
            'sortDir': 'desc',
            'offset': '0',
        }
    else:

        params = {
            '_source_exclude': 'attribute_set_id,configurable_options,description,sgn,*.sgn,msrp_display_actual_price_type,*.msrp_display_actual_price_type,required_options,stock.use_config_min_qty,stock.use_config_notify_stock_qty,stock.stock_id,stock.use_config_backorders,stock.use_config_enable_qty_inc,stock.enable_qty_increments,stock.use_config_manage_stock,stock.use_config_min_sale_qty,stock.notify_stock_qty,stock.qty_increments,stock.stock_status_changed_auto,stock.show_default_notification_message,stock.use_config_qty_increments,stock.is_decimal_divided',
            '_source_include': 'product_category_ref,category,product_exclusive,product_searchcolor_desc,product_catattr,product_displayoptions,product_searchlabel,short_description,technical_description,product_material,media_gallery*,*modelcode,*partcode,*colorcode,activity,configurable_children.attributes,configurable_children.id,configurable_children.final_price,configurable_children.color,configurable_children.original_price,configurable_children.original_price_incl_tax,configurable_children.price,configurable_children.price_incl_tax,configurable_children.sizecode,configurable_children.sku,configurable_children.special_price,configurable_children.special_price_incl_tax,configurable_children.tier_prices,configurable_children.stock,configurable_children.product_exclusive,final_price,id,image,name,new,original_price_incl_tax,original_price,price,price_incl_tax,product_links,sale,special_price,special_to_date,special_from_date,special_price_incl_tax,status,tax_class_id,tier_prices,type_id,url_path,url_key,*image,*sku,*small_image',
            'from': str(page),
            'request': '{"_availableFilters":[{"field":"product_sizeguide","scope":"catalog","options":{}},{"field":"product_exclusive","scope":"catalog","options":{}},{"field":"product_collection","scope":"catalog","options":{}},{"field":"product_displayoptions","scope":"catalog","options":{}},{"field":"product_searchcolor","scope":"catalog","options":{}},{"field":"product_material","scope":"catalog","options":{}},{"field":"product_searchlabel","scope":"catalog","options":{}},{"field":"product_catattr","scope":"catalog","options":{}},{"field":"price","scope":"catalog","options":{}},{"field":"product_sizelabel","scope":"catalog","options":{}}],"_appliedFilters":[{"attribute":"visibility","value":{"in":[2,3,4]},"scope":"default"},{"attribute":"status","value":{"in":[0,1]},"scope":"default"},{"attribute":"category_ids","value":{"in":[15,16,17,18,19,57]},"scope":"default"}],"_appliedSort":[{"field":"featured","options":"asc"}],"_searchText":""}',
            'request_format': 'search-query',
            'response_format': 'compact',
            'size': '12',
        }
    cookies = None
    while True:
        try:
            args = {
                "url": f'{base_url}?{urllib.parse.urlencode(params)}',
                "headers": headers,
                "method": "GET",
                "data": None,
                "cookies": cookies,
                "use_impersonate": True
            }
            logger.info(f"Fetching page {page} for URL: {base_url}")
            response = crawl_obj.fetch_page(**args)
            if not response:
                logger.warning(f"No response returned for page {page}. Exiting loop.")
                break
            logger.info(f"Received response with status: {response.status_code} for page {page}")

            try:
                page_hash = platform + "_" + str(region) + "_" + str(page)
                crawl_obj.pagesave(response, platform, region, page_hash, "pl")
                logger.debug(f"Saved page: {page_hash}")
            except Exception as e:
                logger.error(f"Error saving page {page_hash}: {e}", exc_info=True)

            # new_links = parse_links(response, data_list)
            new_links, total_size = parse_links(response, data_list, region)
            if total_size==len(new_links):
                break
            page += 1
            if region.upper() == "CN":
                params['offset'] = str(int(params['offset'])+12)
            else:
                params['from'] = str(page * 12)
        except Exception as e:
            logger.error(f"Unexpected error on page {page}: {e}", exc_info=True)
            break
    logger.info(f"Scraping complete. Total links collected: {len(data_list)}")
    return data_list


def main():
    """
    Main function for scraping product links from Chanel's website based on region. This function
    handles argument parsing, configuration loading, multithreaded URL processing, and saving
    the results to a JSON file. It ensures error handling for each step of the process.

    Args:
        None

    Returns:
        None

    Raises:
        This function may raise and log exceptions in the following scenarios:
        - If the API token is not available in the environment variables.
        - If there is an error loading cookies for the specified region.
        - If the input URLs JSON file cannot be read.
        - If any URL processing task encounters an error during execution.
        - If there is an error while saving the results to the output JSON file.
    """
    # Load configuration
    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        return

    # read cookies
    try:
        logger.info(f"Loading cookies and headers for platform '{args.platform}' in region '{args.region}'..")
        # cookies, headers = crawl_obj.load_cookies_headers(args.platform, args.region)
        headers = {
            'sec-ch-ua-platform': '"Windows"',
            'Referer': 'https://www.pomellato.com/en_intl/jewelry',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'sec-ch-ua': '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
            'Content-Type': 'application/json',
            'sec-ch-ua-mobile': '?0',
        }
    except Exception as e:
        logger.error(
            f"Failed to load cookies and headers for platform '{args.platform}' in region '{args.region}': {e}",
            exc_info=True)
        return None

    # Read input URLs from JSON file
    try:
        input_urls = crawl_obj.read_input_file(args.platform)
    except Exception as e:
        logger.error(f"Failed to read input file for platform '{args.platform}': {e}", exc_info=True)
        return

    # Multithreading to process URLs concurrently
    all_links = []
    with ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        futures = [
            executor.submit(process_url, url, token, headers, args.region, args.platform)
            for url in input_urls.get(args.region, [])
        ]

        for future in futures:
            try:
                links = future.result()
                all_links.extend(links)
            except Exception as e:
                logging.error(f"Error processing URL: {e}")

    # export_function: Save results to a JSON file
    try:
        crawl_obj.export_listing_file(args.platform, args.region, all_links)
    except Exception as e:
        logger.error(f"Failed to generate link file for platform '{args.platform}' and region '{args.region}'")


if __name__ == '__main__':
    main()
