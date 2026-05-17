import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from parsel import Selector
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.utils import Crawler
from helper_crawler.scrap_logger import ScrapperLogger

load_dotenv()

#Parse arguments
parser = argparse.ArgumentParser(description="Scrape product links from Messika.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Messika')")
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
        try:
            json_data = response.json()
        except:
            json_data = response.text
        html_content = Selector(json_data)
        links = html_content.xpath('//div[@class="selection-item"]/article/a/@href')
        links = [f'https://www.messika.com{link}' for link in links]
        data_list.extend(links)
        try:
            abc = bool(json_data.get('next'))
            if abc:
                check = True
            else:
                check = False
        except:
            check = False
        return check
    except Exception as e:
        logger.error(f"Error parsing links: {e}")
        return False

def process_url(base_url, cookies, headers, region):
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
    while True:
        # api_url = f"http://api.scrape.do?token={token}&url={target_url}"

        args = {
            "url": base_url,
            "method": "GET",
            "data": None,
            "headers": headers,
            "cookies": cookies,
            "use_impersonate": True
        }

        response = crawl_obj.fetch_page(**args)
        logger.info(f"{base_url}: {response.status_code}")

        if not response:
            break

        next_page = parse_links(response, data_list, b_url)
        if not next_page:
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

    token = os.environ.get("scrapedo_token")
    if not token:
        logger.error("API token not found in environment variables.")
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
            executor.submit(process_url, url, cookies, headers, args.region)
            for url in input_urls[args.region]
        ]
        for future in futures:
            try:
                links = future.result()
                all_links.extend(links)
            except Exception as e:
                logger.error(f"Error processing URL: {e}")

    # Save results to a JSON file
    try:
        crawl_obj.export_listing_file(args.platform, args.region, all_links)
    except Exception as e:
        logger.error(f"Failed to generate link file for platform '{args.platform}' and region '{args.region}'")



if __name__ == '__main__':
    main()
