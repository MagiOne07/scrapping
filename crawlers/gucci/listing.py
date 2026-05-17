import argparse
import hashlib
import json
import logging
import os
import sys
import urllib.parse
from lxml import html
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parse arguments
parser = argparse.ArgumentParser(description="Scrape product links from Gucci.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Gucci')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

def parse_links(response,base_url, data_list,header,cookies,param,region):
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
        tree = html.fromstring(response.text)
        temp = response.url
        temp = ((((temp.split("com/"))[1]).split('/c'))[0]).split('/')
        country_code = temp[0]
        lng_code = temp[1]
        j_data = json.loads(response.text)
        items = j_data['products']['items']
        if len(items) <= 0:
            logger.info("Page over....")
            return True

        for item in items:
            product_link = item['productLink']

            product_url = f'https://www.gucci.com/{country_code}/{lng_code}/{product_link}'
            data_list.append(product_url)

        page = int(param['page']) + 1
        param['page'] = str(page)
        logging.info(f"Fetching more products from: {response.url}")
        arg = {
            "url": base_url,
            "headers": header,
            "method": "GET",
            "data": param,
            "cookies": None,
            "use_impersonate": True,
            "type": "PLP",
        }
        logger.info("Link of this page is successfully extracted..")
        next_response = crawl_obj.fetch_page(**arg)
        if next_response:
            try:
                page_hash = str(region) + "_" + str(page)
                crawl_obj.pagesave(response, args.platform, args.region, page_hash, "pl")
                logger.debug(f"Saved page: {page_hash}")
            except Exception as e:
                logger.error(f"Error saving page {page_hash}: {e}", exc_info=True)
            parse_links(next_response,base_url, data_list,header,cookies,param,region)
        return True
    except Exception as e:
        logging.error(f"Error parsing links: {e}")
        return

def china(response,data_list,base_url,params,headers,cookies):
    try:

        json_data=json.loads(response.text)

        products=json_data['data']['filteredProducts']['products']
        if len(products)==0:
            logger.info("Page over....")
            return True
        for product in products:
            spuCode = product['baseInfo']['spuCode']
            product_url = f'https://www.gucci.cn/zh/pr/{spuCode}?item_list_name=Others'
            data_list.append(product_url)

        # print(json_data)
        params["variables"]["page"]["offset"]+=12
        arg={
                "url": base_url,
                "headers": headers,
                "method": "POST",
                "data": params,
                "cookies": None,
                "use_impersonate": False,
                 "type": "PLP",
                }
        logger.info("Link of this page is scraped...")
        next_response=crawl_obj.fetch_page(**arg)
        if next_response:
            china(next_response,data_list,base_url,params,headers,cookies)
        return True
    except Exception as ee:
        logger.error("Error in china Link extraction...")

def process_url(base_url, token, cookies, headers, region,platform):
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
    page = 1
    b_url = crawl_obj.get_base_url(base_url)
    try:
        target_url = urllib.parse.quote(f"{base_url}?p={page}")
        api_url = f"http://api.scrape.do?token={token}&url={target_url}"
        for params in crawl_obj.load_params(platform,region):
            if region=='cn':
                headers = {
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Connection': 'keep-alive',
                    'Origin': 'https://www.gucci.cn',
                    'Referer': 'https://www.gucci.cn/',
                    'Sec-Fetch-Dest': 'empty',
                    'Sec-Fetch-Mode': 'cors',
                    'Sec-Fetch-Site': 'same-site',
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
                    'accept': '*/*',
                    'content-type': 'application/json',
                    'hl_c_k': '',
                    'salestoken': '',
                    'sec-ch-ua': '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
                    'sec-ch-ua-mobile': '?0',
                    'sec-ch-ua-platform': '"Windows"',
                    'storecode': 'WEB',
                    'token': 'eyJhbGciOiJIUzUxMiJ9.eyJ0ZW5hbnQiOiJHVUNDSSIsInVzZXJDb2RlIjoiR1VFU1QtR1VDQ0ktMTkzMjAxMjk4NDc3ODc1OCIsIm5pY2tOYW1lIjoiVmlzaXRvciIsInRva2VuIjoiY2ViODhhYmMtNWJmMi00MmYwLWE3ZTItZDAxNDhkMTRhZjk3IiwibGFiZWxzIjpbXSwiaXNSZWNlaXZlRW1haWwiOmZhbHNlLCJpc1JlY2VpdmVNc2ciOmZhbHNlLCJ2aXNpdG9yIjp0cnVlLCJzdGFmZiI6ZmFsc2UsImlhdCI6MTc0OTQ2Mjc2NX0.aoiqHbDNXNeG7kg3wOgjpSqcnm9Qrlh2uoDpV7wZ39f2TI-ACs5UpbE2AH082JicGYYVEHaNUnupe7Jh1igd_w',
                }
                arg={
                    "url": base_url,
                    "headers": headers,
                    "method": "POST",
                    "data": params,
                    "region":region,
                    "cookies": None,
                    "use_impersonate": False,
                    "type":"PLP",
                }
                logger.info(f"Fetching page {page} for URL: {target_url}")
                response = crawl_obj.fetch_page(**arg)

            else:
                arg = {
                    "url": base_url,
                    "headers": headers,
                    "method": "GET",
                    "data": params,
                    "cookies": None,
                    "use_impersonate": False,
                    "type":"PLP"
                }


                logger.info(f"Fetching page {page} for URL: {target_url}")
                response = crawl_obj.fetch_page(**arg)
            if not response:
                logger.warning(f"No response returned for page {page}. Exiting loop.")
                return
            logger.info(f"Received response with status: {response.status_code} for page {page}")

            try:
                page_hash = platform + "_" + str(region) + "_" + str(page)
                crawl_obj.pagesave(response, platform, region, page_hash, "pl")
                logger.debug(f"Saved page: {page_hash}")
            except Exception as e:
                logger.error(f"Error saving page {page_hash}: {e}", exc_info=True)

            # Parse product links
            try:
                if region=='cn':
                    china(response, data_list, base_url, params, headers, cookies)
                else:
                    parse_links(response,base_url, data_list,headers,cookies,params,region)
            except Exception as e:
                logger.error(f"Error parsing links on page {page}: {e}", exc_info=True)

    except Exception as e:
        logger.error(f"Unexpected error on page {page}: {e}", exc_info=True)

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
        cookies, headers = crawl_obj.load_cookies_headers(args.platform, args.region)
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
            executor.submit(process_url, url, token, cookies, headers, args.region,args.platform)
            for url in input_urls[args.region]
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
