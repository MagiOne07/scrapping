import argparse
import logging
import os
import sys
import urllib
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from urllib.parse import urlencode, urlparse, parse_qs, urlunparse

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

load_dotenv()
parser = argparse.ArgumentParser(description="Scrape product links from Louis Vuitton.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Louis Vuitton')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Mapping region codes to their corresponding API locale paths

REGION_LOCALE_MAP = {
    "us": "eng-us",
    "fr": "fra-fr",
    "cn": "zhs-cn",
    "hk": "eng-hk",
    "uk": "eng-gb",
    "jp": "jpn-jp",
    "kr": "kor-kr",
    "ae":"eng-ae",
    "sg":"eng-sg",
    "au":"eng-au",
    "tw":"zht-tw",
}


def update_query_param(url, key, value):
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    query[key] = [str(value)]
    new_query = urlencode(query, doseq=True)
    return urlunparse(parsed._replace(query=new_query))

def parse_links(json_data, data_list):
    try:
        hits = json_data.get("hits", [])
        for item in hits:
            url = item.get("url")
            if url and url not in data_list:
                data_list.append(url)
        return bool(json_data.get("nbPages", 0))
    except Exception as e:
        logging.error(f"Error parsing JSON links: {e}")
        return False
def process_url(base_url,token, cookies, headers, region, platform):
    data_list = []
    page = 0
    total_pages = 1

    # Scrape.do config (can be moved outside the loop if constant)
    scrape_headers = {
        "sd-client_id": "607e3016889f431fb8020693311016c9",
        "sd-client_secret": "60bbcdcD722D411B88cBb72C8246a22F"
    }


    while page < total_pages:
        api_url = update_query_param(base_url, "page", page)
        api_url = f"http://api.scrape.do?token={token}&super=true&extraHeaders=true&url={urllib.parse.quote(api_url)}"
        args = {
            "method": "GET",
            "use_impersonate": True,
            "url": api_url,
            "headers": scrape_headers
        }

        try:
            response_json = crawl_obj.fetch_page(**args)
            response_json = response_json.json()
        except Exception as e:
            logger.error(f"Failed to fetch page {page} for {api_url}: {e}")
            break

        if not response_json:
            break

        try:
            total_pages = response_json.get("nbPages", 1)
        except Exception:
            total_pages = 1

        next_page_exists = parse_links(response_json, data_list)
        if not next_page_exists:
            break

        page += 1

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

    try:
        locale = REGION_LOCALE_MAP.get(args.region, args.region)
        api_url = f"https://api.louisvuitton.com/eco-eu/search-merch-eapi/v1/{locale}/plp/products/t1svd8ld?page=0&viewMore=true"
        input_urls = {args.region: [api_url]}
    except Exception as e:
        logger.error(f"Failed to read input file for platform '{args.platform}': {e}", exc_info=True)
        return

    # Multithreading to process URLs concurrently
    all_links = []
    with ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        futures = [
            executor.submit(process_url, url,token, cookies, headers, args.region,args.platform)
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
