import argparse
import asyncio
import json
import logging
import os
import sys
import urllib.parse
from urllib.parse import unquote
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from playwright.async_api import async_playwright

# Add the project root directory to sys.path

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.utils import Crawler
from helper_crawler.scrap_logger import ScrapperLogger

# Load environmente variables
load_dotenv()

#Parse arguments
parser = argparse.ArgumentParser(description="Scrape product links from Loewe.")

parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Loewe')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")


args = parser.parse_args()

logger = ScrapperLogger(script_name=args.platform, region=args.region)

crawl_obj=Crawler(platform=args.platform, region=args.region)

CATEGORY = ['w_sterling_silver', 'w_jewellery', 'm_sterling_silver', 'm_jewellery']

def parse_links(response, data_list, b_url, images):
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
        json_data = json.loads(response.text)

        links = []
        try:
            if "com.cn" in b_url:
                for item in json_data['data']['items']:
                    jewelery_category = item.get('sensor', {}).get("product_third_category")

                    if jewelery_category == '定制珠宝' or jewelery_category == '纯银珠宝':
                        links.append(b_url + item['url'])
                        image = item.get('defaultImage')
                        if image not in images:
                            images.append(image)

                data_list.extend(links)
            else:
                links = [b_url + json_data['hits'][i]['c_productDetailPageURL'] for i in range(len(json_data['hits']))]

                data_list.extend(links)
                try:
                    if json_data['total'] == len(links):
                        return False
                    else:
                        return True
                except:
                    return False
        except:
            pass

    except Exception as e:
        logging.error(f"Error parsing links: {e}")
        return False

def process_url(base_url, token, cookies, headers, region, platform):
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
    try:
        data_list = []
        page = 1

        b_url = crawl_obj.get_base_url(base_url)
        if "women" in base_url and "sterling-silver" in base_url:
            category = "w_sterling_silver"
        elif "women" in base_url and "jewellery" in base_url:
            category = "w_jewellery"
        elif "men" in base_url and "sterling-silver" in base_url:
            category = "m_sterling_silver"
        elif "men" in base_url and "jewellery" in base_url:
            category = "m_jewellery"
        if region == 'jp':
            encode_url = unquote(base_url)
            if 'ウィメンズ' in encode_url and "スターリングシルバー" in encode_url:
                category = "w_sterling_silver"
            elif "メンズ" in encode_url and 'スターリングシルバー' in encode_url:
                category = "m_sterling_silver"
            elif "ウィメンズ" in encode_url and "ジュエリー" in encode_url:
                category = "w_jewellery"
            elif "メンズ" in encode_url and "ジュエリー" in encode_url:
                category = "m_jewellery"

        # for category in CATEGORY:
        target_url = urllib.parse.quote(f"{base_url}?requestType=ajax&page={page}")
        api_url = f"http://api.scrape.do?token={token}&url={target_url}"

        args = {
            "url": api_url,
            "headers": headers,
            "method": "GET",
            "data": None,
            "cookies": cookies,
            "use_impersonate": False,
            "category": category,
            "region": region,
        }
        response = crawl_obj.fetch_page_loewe(**args)

        logging.info(f"{target_url}: {response.status_code}")

        if not response:
            pass

        next_page = parse_links(response, data_list, b_url, images)
        if category not in category_check:
            category_check.append(category)
        if next_page:
            page += 1

        logger.info(f"Scraping complete. Total links collected: {len(data_list)}")
        return data_list

    except Exception as e:
        print("Exception ::", str(e))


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
        cookies, headers, auth = asyncio.run(capture_request_with_auth(input_urls[args.region][0]))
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
        if args.region == "cn":
            crawl_obj.export_listing_file(args.platform, args.region, all_links)
        else:
            crawl_obj.export_listing_file(args.platform, args.region, all_links)

    except Exception as e:
        logger.error(f"Failed to generate link file for platform '{args.platform}' and region '{args.region}'")


if __name__ == '__main__':
    category_check = []
    images = []
    main()
