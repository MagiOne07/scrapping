import argparse
import asyncio
import concurrent
import json
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from parsel import Selector

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

countries = ["US", "UK", "AU", "SG", "AE", "FR", "JP", "KR"]
# Load environment variables
load_dotenv()

#Parse arguments
parser = argparse.ArgumentParser(description="Scrape product links from Bulgari.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Bulgari')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

def parse_links(response, data_list, b_url):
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
        html_content = Selector(text=response.text)

        links = html_content.xpath('//a[@class="product__name u-expand u-inline-block u-blue"]/@href').getall()
        links = [link if link.startswith('http') else b_url + link for link in links]

        if not links:
            logger.warning("No product links found in response.")
        else:
            logger.info(f"Found {len(links)} product links.")

        data_list.extend(links)

        # Check for next page
        next_page = html_content.xpath("//a[@class='pages-item-next']/@href").get()
        if next_page:
            return True

        last_page = html_content.xpath("//a[@class='page last']/@href").get()
        if last_page:
            return True
        return False

    except Exception as e:
        logger.error(f"Exception occurred while parsing product links: {e}", exc_info=True)
        return False

def process_url(page_n,base_url, token, headers,params, region,platform):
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
    initial_page = crawl_obj.fetch_product_ids(0, headers, params,region)
    if region == 'ch' or region == 'hk' or region == 'tw':
        initial_page = Selector(text=initial_page)
        total_count_text = initial_page.xpath('//div[@class="products-count bottom"]/text()').get()
        if not total_count_text:
            return []
        try:
            total_count = int(total_count_text.strip().split()[-1])
        except:
            total_count = int(total_count_text.strip().split('共')[-1].replace('件', ''))
        product_ids = initial_page.xpath('//div[@class="product-name pdp-link"]/a/@href').getall()
        page_count = (total_count // 100) + (total_count % 100 > 0)
        with concurrent.futures.ThreadPoolExecutor() as executor:
            page_numbers = [i * 100 for i in range(1, page_count)]
            future_to_page = {executor.submit(crawl_obj.fetch_product_ids, page, headers, params,region): page for page in page_numbers}
            for future in concurrent.futures.as_completed(future_to_page):
                page_data = future.result()
                if page_data:
                    page_data = Selector(text=page_data)
                    product_ids.extend(page_data.xpath('//div[@class="product-name pdp-link"]/a/@href').getall())
        return list(set(product_ids))
    elif region=='cn':
        product_ids = []
        while True:
            try:
                j_data = json.loads(initial_page)
                items = j_data['data'].get('productItems', [])
                if not items:
                    break
                product_ids.extend([item['sku'] for item in items])
                page_n += 1
                initial_page = crawl_obj.fetch_product_ids(page_n, headers, params, region)
            except Exception as e:
                logger.error(f"Failed to process CN region pagination at page {page_n}: {e}")
                break
        return list(set(product_ids))
    else:
        if not initial_page: return []
        total_count = initial_page.get('total', 0)
        product_ids = [pd_id['productId'] for pd_id in initial_page.get('hits', [])]
        page_count = (total_count // 100) + (total_count % 100 > 0)
        with concurrent.futures.ThreadPoolExecutor() as executor:
            page_numbers = [i * 100 for i in range(1, page_count)]
            future_to_page = {executor.submit(crawl_obj.fetch_product_ids, page, headers, params,region): page for page in page_numbers}
            for future in concurrent.futures.as_completed(future_to_page):
                page_data = future.result()
                if page_data:
                    product_ids.extend(pd_id['productId'] for pd_id in page_data.get('hits', []))
        return product_ids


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
        cookies,headers = crawl_obj.load_cookies_headers(args.platform, args.region)
    except Exception as e:
        logger.error(
            f"Failed to load cookies and headers for platform '{args.platform}' in region '{args.region}': {e}",
            exc_info=True)
        return None

    try:
        logger.info(f"Loading params for platform '{args.platform}' in region '{args.region}'..")
        params = crawl_obj.load_params(args.platform, args.region)
    except Exception as e:
        logger.error(
            f"Failed to load params for platform '{args.platform}' in region '{args.region}': {e}",
            exc_info=True)
        return None

    # Read input URLs from JSON file
    try:
        input_urls = crawl_obj.read_input_file(args.platform)
    except Exception as e:
        logger.error(f"Failed to read input file for platform '{args.platform}': {e}", exc_info=True)
        return

    if args.region.upper() in countries:
        Barrier_token = asyncio.run(crawl_obj.capture_request_response(input_urls[args.region][0]))
        headers['Authorization'] = f'Bearer {Barrier_token}'

    # Multithreading to process URLs concurrently
    all_links = []
    with ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        futures = [
            executor.submit(process_url, 0,url, token, headers,params, args.region,args.platform)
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
