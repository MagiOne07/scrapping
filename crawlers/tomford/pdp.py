import datetime
import json
import html
import concurrent.futures
import re
import sys
from queue import Queue
from parsel import Selector
import requests
import os
import logging
import argparse
from dotenv import load_dotenv


# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from TomFord.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'TomFord')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()

def parse_material_data(html_content, description, data, materials_data, region):
    """
    Parses the material-related information from HTML content and updates the provided data dictionary.
    """
    result = {
        "material": "",
        "diamonds": "",
        "diamond_carats": [],
        "gemstone": "",
        "subcategory": ""
    }
    lan = data['language']
    try:

        # Parse material data
        if description is None:
            description = ''
        metals_data = []
        for metal in materials_data["metals"][lan]:
            # if 'MATERIAL'.lower() in description.lower():
            if metal.lower() in (description or "").lower():
                metals_data.append(metal.lower())
        f_list=[]
        for material in metals_data:
            flag=0
            for mat in metals_data:
                if material in mat:
                  flag+=1
            if flag==1:
                f_list.append(material)

        result["material"] = f_list

        diamond = False
        diamond_list = ['diamond', 'diamant', 'diamanten', '钻石']
        for d in diamond_list:
            if d.lower() in (description or "").lower() or d.lower() in data['product_name'].lower():
                diamond = True
                break

        result["diamonds"] = diamond
        result["diamond_carats"] = []
        gemstone = []
        descriptions_list = html_content.xpath('//div[@id="collapsible-details-description"]//li/text()').getall()
        for des in descriptions_list:
            for s in materials_data["gemstones"][lan]:
                if s.lower() in des.lower():
                    try:
                        ct_values = re.findall(r'\d+\.?\d*ct', des)[0]
                        ct_values=ct_values.replace('ct','')
                    except:
                        ct_values = None
                    gems_dict = {s: ct_values}
                    gemstone.append(gems_dict)

        result['gemstone'] = [dict(t) for t in {frozenset(d.items()) for d in gemstone}]
        final_gem = []
        keys_list = []
        values_list = []
        for item in gemstone:
            for key, value in item.items():
                keys_list.append(key)
                values_list.append(value)
        for key, value in zip(keys_list, values_list):
            count = 0
            for k in keys_list:
                if key in k:
                    count += 1
            if count == 1:
                final_gem.append({key: value})
        result['gemstone']=final_gem

        sub_cat ="other"
        for sub_c in materials_data["subcategory"][lan]:
            if sub_c.lower() in data['product_name'].lower():
                sub_cat = sub_c
                break
        result['subcategory'] = sub_cat
        data.update(result)

    except Exception as e:
        logging.error(f"Error parsing material data: {e}")



def parse_data(response, materials_data, region,link):
    """
    Parses the data from the given HTML response, extracting specific structured and unstructured
    information related to products and additional attributes like region and materials data. The
    data is organized into a dictionary format and passed to further functions for processing.

    Args:
        response (requests.models.Response): The HTTP response containing the HTML content to parse.
        materials_data (dict): A dictionary containing materials and related information for parsing.
        region (str): The name of the region associated with the product data being parsed.

    Raises:
        Exception: Any exception raised during the parsing process is caught and logged.
    """
    try:
        html_content = Selector(text=response.text)
        structured_data = html_content.xpath(
            '//script[contains(text(), "Product") and contains(text(), "@type")]/text()').get()
        structured_data = json.loads(structured_data) if structured_data else {}

        try:
            price = int(float(structured_data['mainEntity']['offers']['price']))
        except:
            price = None

        try:
            currency = structured_data['mainEntity']['offers']['priceCurrency']
        except:
            currency = None
        try:
            description = crawl_obj.clean_text(structured_data['mainEntity']['description'])
            cleaned_text = html.unescape(description)
        except:
            cleaned_text = None

        try:
            image = structured_data['mainEntity']['image'][0]
        except:
            image = None

        name = structured_data.get('name', '')
        if not name:
            name = structured_data.get('mainEntity').get('name', '')
        sku = structured_data.get('mainEntity').get('sku', '')

        # new req size & color
        color = []
        size = []
        product_detail = html_content.xpath(
            "//div[contains(@class, 'c-product-detail__attributes__item')]//button[contains(@class, 'c-product-detail__attr-btn')]/@data-url").get()
        if product_detail:
            try:
                response = requests.get(url=product_detail)
            except:
                product_detail = (html_content.xpath("//div[contains(@class, 'c-product-detail__attributes__item')]//button[contains(@class, 'c-product-detail__attr-btn')]/@data-url").getall())[1]
                response = requests.get(url=product_detail)
        if response.status_code == 200:
            detail_data = json.loads(response.text)
            for data in detail_data['product']['variationAttributes']:
                if data['attributeId'] == 'color':
                    for c in data['values']:
                        if c['selectable']:
                            color.append(c['displayValue'])
                elif data['attributeId'] == 'size':
                    for s in data['values']:
                        if s['selectable']:
                            if s['displayValue'] == "ONE SIZE":
                                pass
                            else:
                                size.append(s['displayValue'])

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'TOM FORD'.upper(),
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': html_content.xpath('//html/@lang').get() if html_content.xpath('//html/@lang').get() else '',
            'product_url': link,
            'product_name': name,
            'product_code': sku,
            'price': price,
            'currency': currency,
            'product_image_url': image,
            'product_description_1': cleaned_text,
            'product_description_2': None,
            'product_description_3': None,
            'size': size,
            'color': color,

        }

        parse_material_data(html_content, data.get('product_description_1', ''), data, materials_data, region)
        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return data['product_code']
    except Exception as e:
        logging.error(f"Error parsing data: {e} {link}",)

def fetch_product_data(link, token, cookies,headers,materials_data,platform,region):
    """
    Fetches product data from the given URL using an external scraping API and processes
    the response data. Employs exponential backoff for retry attempts in case of request
    failures.

    Args:
        link (str): The URL of the webpage to retrieve product data from.
        token (str): The API token to authenticate with the scraping service.
        cookies (dict): HTTP cookies to include in the scraping request.
        materials_data (dict): A data structure to store parsed materials information.
        region (str): The region context for processing the fetched product data.

    Raises:
        Exception: If the received response has a status code other than 200 after
            exhausting all retry attempts.

    Behavior:
        - Sends an HTTP GET request to the scraping API to retrieve the webpage content.
        - Retries up to a predefined maximum number of attempts in case of failures,
          with an exponential backoff delay between attempts.
        - Saves the fetched HTML content to the appropriate file directory using a
          hashed filename based on the URL.
        - Calls the `parse_data` function to process the fetched response data.
    """
    api_url=f"https://api.scrape.do/?token={token}&url={link}"
    args = {
        "url": link,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies": cookies,
        "use_impersonate": True
    }
    response = crawl_obj.fetch_page(**args)
    if response:
        product_code = parse_data(response, materials_data, region,link)
        page_hash = str(region) + "_" + str(product_code)
        crawl_obj.pagesave(response, platform, region, page_hash, "pdp")

if __name__ == '__main__':
    # Validate input files
    links_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data and links
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    cookies, headers = crawl_obj.load_cookies_headers(args.platform, args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, token, cookies,headers, materials_data,args.platform,args.region), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform,args.region, data_list)
