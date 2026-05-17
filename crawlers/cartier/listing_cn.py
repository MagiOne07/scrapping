import argparse
import logging
import math
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
import json
import asyncio
from dotenv import load_dotenv


# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parse arguments
"""parser = argparse.ArgumentParser(description="Scrape product links from Cartier.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Cartier')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'us')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()"""


logger = ScrapperLogger(script_name='cartier', region='cn')
crawl_obj=Crawler(platform='cartier', region='cn')

main_fun=crawl_obj.main_fun
cook=''
head=''

for i in range(10):
    cook, head = asyncio.run(main_fun())
    if cook and head:
        break
    else:
        time.sleep(random.randint(5,15))


for i in range(10):
    print(f"[i] Attempt {i+1}")
    cook, head = asyncio.run(main_fun())
    if cook and head:
        break
    else:
        wait = random.randint(5, 15)
        print(f"[!] Retry in {wait} seconds...\n")
        time.sleep(wait)


if not cook or not head:
    logging.error(f"Error while getting the cookies and headers")
    exit()

cookies1 = {
    'cartier_session': f'{cook}'
}

headers1 = {
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'en-US,en;q=0.9',
    'Connection': 'keep-alive',
    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
    'Origin': 'https://www.cartier.cn',
    'Sec-Fetch-Dest': 'empty',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'same-origin',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36',
    'X-CSRF-TOKEN': f'{head}',
    'sec-ch-ua': '"Not)A;Brand";v="8", "Chromium";v="138", "Google Chrome";v="138"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"'
}


def china_inner_listing(page,res):
    try:
        links=[]
        json_data=json.loads(res.text)
        data=json_data.get('lists',{}).get('data',[])
        print(data)
        for link in data:
            linkk=link.get('referenceNumber','')
            if linkk:
                base_link=f"https://www.cartier.cn/creation/{linkk}"
                links.append(base_link)
            else:
                pass

        total=json_data.get('lists',{}).get('total')
        if total is None:
            pass

        if math.ceil(total / 12)==page:
            return False,links

        return True,links
    except Exception as e:
        logger.error(str(e))

def china_category(response,b_url):
    all_data = []
    lists=json.loads(response.text).get('data',{}).get('attrs',[{},{}])[1].get('values',[])
    for lst in lists:
        page=1
        while True:
            try:
                data = f'page={page}&price=0&catalogue=Watch&target={lst}'.encode()
                args = {
                    "url": 'https://www.cartier.cn/creation/getFilterList',
                    "headers": headers1,
                    "method": "POST",
                    "data": data,
                    "cookies": cookies1,
                    "use_impersonate": True
                }
                response = crawl_obj.fetch_page(**args)

                if response.status_code==200 and len(response.text)>1000:
                    next,data=china_inner_listing(page,response)
                    all_data.extend(data)
                    page+=1
                    if not next:
                        break
                else:
                    break
            except Exception as e:
                logger.error(str(e))

    return all_data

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

    response_url=response.url
    if 'ww.cartier.cn' in response_url:
        json_dt=china_category(response,b_url)
        data_list.extend(json_dt)
        return False


def process_url(base_url, region,platform):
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
    b_url = crawl_obj.get_base_url(base_url)
    j=0
    while True:
        try:

            data = 'page_name=collection/all-watches'

            args = {
                "url":'https://www.cartier.cn/page/page_data' ,
                "headers":headers1,
                "method": "POST",
                "data": data,
                "cookies": cookies1,
                "use_impersonate": False
            }
            response = crawl_obj.fetch_page(**args)

            try:
                page_hash = platform + "_" + str(region) + "_" + str(page)
                crawl_obj.pagesave(response, platform, region, page_hash, "pl")
                logger.debug(f"Saved page: {page_hash}")
            except Exception as e:
                logger.error(f"Error saving page {page_hash}: {e}", exc_info=True)

            next_page = parse_links(response, data_list, b_url)
            break

        except Exception as e:
            logger.error(f"Unexpected error on page {page}: {e}", exc_info=True)
            break
    logger.info(f"Scraping complete. Total links collected: {len(data_list)}")
    return list(set(data_list))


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

    # Read input URLs from JSON file
    try:
        input_urls = crawl_obj.read_input_file('cartier')
    except Exception as e:
        logger.error(f"Failed to read input file for platform '{'cartier'}': {e}", exc_info=True)
        return

    # Multithreading to process URLs concurrently
    all_links = []
    for url in input_urls['cn']:
        try:
            links = process_url(url, 'cn', 'cartier')
            all_links.extend(links)
        except Exception as e:
            logging.error(f"Error processing URL: {e}")

    # export_function: Save results to a JSON file
    try:
        crawl_obj.export_listing_file('cartier', 'cn', all_links)
    except Exception as e:
        logger.error(f"Failed to generate link file for platform '{'cartier'}' and region '{'cn'}'")


if __name__ == '__main__':
    main()
