import argparse
import hashlib
import logging
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from dotenv import load_dotenv
from parsel import Selector


# Parse arguments
parser = argparse.ArgumentParser(description="Scrape product links from chloe.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'chloe')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Load environment variables
load_dotenv()

def fetch_product_links(url,headers,platform,region):
    """Extract product links from a category page."""
    try:
        args_ = {
            "url": url,
            "headers": headers,
            "method": "GET",
            "data": None,
            "use_impersonate": True
        }
        response = crawl_obj.fetch_page(**args_)
        sel=Selector(response.text)
        try:
            page_hash =hashlib.sha256(url.encode()).hexdigest()
            crawl_obj.pagesave(response, platform, region, page_hash, "pl")
            logger.debug(f"Saved page: {page_hash}")
        except Exception as e:
            logger.error(f"Error saving page {page_hash}: {e}", exc_info=True)

        country_code = url.split("https://www.chloe.com/")[-1].split("/chloe/shop-online")[0]
        try:
            total_products = int(sel.xpath('//span[@class="totalQuantity"]/text()').get().strip())
        except:
            total_products = 0
        total_pages = math.ceil(total_products / 24)

        site_code = sel.xpath('//input[@name="siteCode"]/@value').get().strip()
        product_links = set(sel.xpath('//article[@data-department="jwllr"]/a/@href').getall())

        # Generate Pagination URLs with Params
        pagination_urls = [
            ("https://www.chloe.com/Search/RenderProductsAsync", {
                'agerange': '',
                'authorlocalized': '',
                'brand': '',
                'collection': '',
                'color': '',
                'colortype': '',
                'department': 'jwllr',
                'departmentId': '',
                'environment': '',
                'fabric': '',
                'fabricColor': '',
                'facetsvalue': '',
                'family': '',
                'filter': '',
                'gallery': '',
                'gender': 'D',
                'gridid': '',
                'heeltype': '',
                'issale': '',
                'itembinding': '',
                'itemsToLoadOnNextPage': '24',
                'linkdepartment': '',
                'linkdepartmentId': '',
                'look': '',
                'macro': '',
                'macroMarchio': '215',
                'material': '',
                'micro': '',
                'microcolor': '',
                'minMaxPrice': '',
                'model': '',
                'modelFabric': '',
                'modelnames': '',
                'occasion': '',
                'page': str(p),
                'partialItems': '24',
                'partialLoadedItems': '24',
                'price': '',
                'prints': '',
                'productsPerPage': '24',
                'rsiUsed': 'false',
                'sale': 'False',
                'salesline': '',
                'searchType': '',
                'season': '',
                'section': '',
                'site': '',
                'size': '',
                'sortRule': '',
                'stone': '',
                'structure': '',
                'style': '',
                'suggestion': 'false',
                'suggestionValue': '',
                'textSearch': '',
                'textSearchFilters': '',
                'themecollection': '',
                'totalItems': str(total_products),
                'totalPages': str(total_pages),
                'virtualnavigation': '',
                'waist': '',
                'washtype': '',
                'wedge': '',
                'weight': '',
                'ytosQuery': 'true',
                'yurirulename': 'searchwithdepartmentseasonmain',
                'siteCode': site_code,
            }) for p in range(2, total_pages + 1)
        ]
        # Prepare list of argument dictionaries
        args_list = [
            {
                "url": url[0] + "?" + urlencode(url[1]),
                "headers": headers,
                "method": "GET",
                "data": None,
                "cookies": None,
                "use_impersonate": True
            }
            for url in pagination_urls
        ]

        # Multithreaded fetch
        with ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
            future_pages = executor.map(lambda arg: crawl_obj.fetch_page(**arg), args_list)
            for page_sel in future_pages:
                try:
                    page_hash = hashlib.sha256(page_sel.url.encode()).hexdigest()
                    crawl_obj.pagesave(page_sel, platform, region, page_hash, "pl")
                    logger.debug(f"Saved page: {page_hash}")
                except Exception as e:
                    logger.error(f"Error saving page {page_hash}: {e}", exc_info=True)
                page_sel=Selector(page_sel.text)
                product_links.update(page_sel.xpath('//article[@data-department="jwllr"]/a/@href').getall())

        logger.info("All links are successfully scraped ")
        return product_links
    except Exception as ee:
        logger.error("Error in fetch_product_links during link extraction ")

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

    # Read input URLs from JSON file
    try:
        input_urls = crawl_obj.read_input_file(args.platform)
    except Exception as e:
        logger.error(f"Failed to read input file for platform '{args.platform}': {e}", exc_info=True)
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
    # Multithreading to process URLs concurrently
    category_urls = input_urls[args.region]
    all_links = []
    # Wrap all arguments into a list of tuples
    args_list = [(url, headers, args.platform, args.region) for url in category_urls]
    with ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        future_links = executor.map(lambda arg: fetch_product_links(*arg), args_list)
        for links in future_links:
            all_links.extend(links)

    # export_function: Save results to a JSON file
    try:
        crawl_obj.export_listing_file(args.platform, args.region, all_links)
    except Exception as e:
        logger.error(f"Failed to generate link file for platform '{args.platform}' and region '{args.region}'")


if __name__ == '__main__':
    main()
