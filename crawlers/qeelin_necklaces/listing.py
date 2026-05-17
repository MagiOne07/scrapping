import argparse
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from curl_cffi import requests
from dotenv import load_dotenv
import sys

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parse arguments
parser = argparse.ArgumentParser(description="Scrape product links from Qeelin.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Qeelin')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)


def parse_links(response, data_list, region):
    """
    Parses product links from the given HTTP response and appends them to the provided list.

    This function processes the HTML content from the given response object, extracts the links
    contained in `<a>` tags that match specific criteria, and appends these links to the provided
    list. It logs any errors encountered during parsing and indicates success or failure with the
    return value.

    Args:
        response (requests.Response): The HTTP response object containing the page's HTML content
            to be parsed.
        data_list (list): A list to which the extracted links will be appended.

    Returns:
        bool: True if the parsing and appending operation succeeds, False if an error occurs.

    Raises:
        Exception: Logs but does not propagate the exception encountered during HTML parsing.
    """
    try:
        try:
            data = json.loads(response.text)
        except Exception as e:
            logging.error("Error in parsing data")
        try:
            products = data["data"]["product_list"]
        except KeyError:
            logging.error("Missing 'data.product_list' in JSON")
            return False

        if region == 'cn':
            base = 'https://www.qeelinchina.com/sc/jewellery/categories/necklaces/'
        else:
            base = "https://www.qeelin.com/en/jewellery/categories/necklaces/"
        for product in products:
            code = product.get("product_code")
            if not code:
                continue
            url = f"{base}{code}"
            data_list.append(url)

        return True 
    
    except Exception as e:
        logging.error(f"Error parsing links {e}")
        return False



def process_url(base_url, cookies, headers, region, platform):
    """
    Processes the given URL by fetching its content, parsing the links available on the
    page, and storing the parsed data in a list. It simulates a browser version for request
    impersonation to add variability.

    Args:
        base_url (str): The base URL to be processed.
        cookies (dict): The cookies to be attached to the request.
        headers (dict): The headers to be attached to the request for additional request
            customization.
        region (str): The geographical region to be associated with the request processing.

    Returns:
        list: A list containing data parsed from the links available on the processed URL.
    """
    data_list = []

    args = {
        "url":base_url,
        "headers": headers,
        "cookies": cookies,
        "method":"GET",
        "data":None,
        "use_impersonate":True
    }
    logger.info(f"fetching page!!!!")

    response = crawl_obj.fetch_page(**args)
    if response:
        parse_links(response, data_list, region)
        
    try:
        page_hash = platform + "_" + str(region)
        crawl_obj.pagesave(response, platform, region, page_hash, "pl")
        logger.debug(f"Saved page: {page_hash}")
    except Exception as e:
        logger.error(f"Error saving page {page_hash}: {e}", exc_info=True)


    return data_list


def main():
    """
    Main function to scrape product links from Piaget based on the specified region.

    This function orchestrates the process of loading cookies for a region, reading
    input category URLs from a JSON file, processing each URL concurrently to extract
    product links, and saving the results into an output JSON file. It also logs
    errors encountered during the various steps.

    Arguments:
        None

    Raises:
        This function does not raise exceptions directly to the outside, but caught
        exceptions are logged and handled internally.

    Environment Variables:
        None
    """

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
            executor.submit(process_url, url, cookies, headers, args.region,args.platform)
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
