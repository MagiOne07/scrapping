import argparse
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from lxml import html
from dotenv import load_dotenv
from parsel import Selector

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parse arguments
parser = argparse.ArgumentParser(description="Scrape product links from Fred.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Fred')")
parser.add_argument("--region", required=True, help="region code (e.g., 'us')")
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
        response = Selector(response.text)

        links = response.xpath('//div[@class="pdp-link"]/a/@href').getall()
        links = [b_url + link for link in links]

        if not links:
            logger.warning("No product links found in response.")
            return False
        else:
            logger.info(f"Found {len(links)} product links.")

        data_list.extend(links)

        return bool(True)

    except Exception as e:
        logger.error(f"Exception occurred while parsing product links: {e}", exc_info=True)
        return False

def process_url(base_url, cookies, headers, region, platform):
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
        # token (str): The API token used for authentication with the scraping
        #     service.
        # cookies (dict): A dictionary of cookies to send with the requests.
        headers (dict): A dictionary of HTTP headers to send with the requests.
        region (str): The region for which the request should be made.

    Returns:
        list: A list containing the aggregated data from all processed pages.
        :param base_url:
        # :param token:
        # :param cookies:
        :param headers:
        :param region:
        :param platform:
    """

    response_txt = crawl_obj.fetch_page(
        url=base_url,
        headers=headers,
        cookies=cookies
    )
    data_txt = html.fromstring(response_txt.text)

    region = data_txt.xpath("//html/@lang")
    region = "".join(region)

    site_id = data_txt.xpath("//body/@data-site-id")
    Site_ID = "".join(site_id)

    cg_id = data_txt.xpath("//div[contains(@class,'page')]/@data-querystring")
    Cg_ID = "".join(cg_id)

    data_list = []
    start = 0
    b_url = crawl_obj.get_base_url(base_url)
    page = 1

    while True:

        try:
            target_url = f"https://www.fred.com/on/demandware.store/Sites-{Site_ID}-Site/{region}/Search-UpdateGrid?{Cg_ID}&start={str(start)}&sz=40&selectedUrl=https://www.fred.com/on/demandware.store/Sites-{Site_ID}-Site/{region}/Search-UpdateGrid?{Cg_ID}&start={str(start)}&sz=40"
            # api_url = f"http://api.scrape.do?token={token}&url={target_url}"
            api_url = f"{target_url}"

            args = {
                "url": api_url,
                "headers": headers,
                "method": "GET",
                "data": None,
                "cookies": cookies,
                "use_impersonate": True
            }

            logger.info(f"Fetching page {page} for URL: {target_url}")

            response = crawl_obj.fetch_page(**args)
            if not response:
                logger.warning(f"No response returned for page {page}. Exiting loop.")
                break
            logger.info(f"Received response with status: {response.status_code} for page {page}")

            page_hash = ""
            try:
                page_hash = platform + "_" + str(region) + "_" + str(page)
                crawl_obj.pagesave(response, platform, region, page_hash, "pl")
                logger.debug(f"Saved page: {page_hash}")
            except Exception as e:
                logger.error(f"Error saving page {page_hash}: {e}", exc_info=True)

            # Parse product links
            try:
                next_page = parse_links(response, data_list, b_url)
                if not next_page:
                    logger.info("No next page found. Stopping.")
                    break
            except Exception as e:
                logger.error(f"Error parsing links on page {page}: {e}", exc_info=True)
                break

            page += 1
            start += 40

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
        # - If the API token is not available in the environment variables.
        # - If there is an error loading cookies for the specified region.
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
            executor.submit(process_url, url, cookies, headers, args.region, args.platform)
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
