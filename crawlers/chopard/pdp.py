import sys
from curl_cffi import requests
import datetime
import json
import concurrent.futures
import re
from queue import Queue
from lxml import html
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
parser = argparse.ArgumentParser(description="Scrape product links from Chopard.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Chopard')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()


def parse_material_data(html_content, data, category_list, description, materials_data_json, region):
    """
    Parses the material-related information from HTML content and updates the provided data dictionary.

    This function is designed to extract materials, gemstones, and diamond-related attributes,
    accurately deciphering data present in script tags or the description text. The resultant
    parsed information adds supplementary metadata to the supplied data dictionary.

    Args:
        html_content: lxml.etree._Element
            Parsed HTML content to extract material and diamond details.
        description: str
            String description possibly containing material and gemstone information.
        data: dict
            Data dictionary that will be updated with parsed material details.
        materials_data: dict
            Metadata containing materials, stones, colors for reference lookup.
        region: str
            Region indicator used for parsing regional-specific content.

    Raises:
        Exception: Logs and handles general errors when parsing material data.
    """
    gem_stone_list = list()
    all_stone_ct_matches = list()
    clean_matches = list()
    colour = list()
    material_list = list()
    result = {
        "size": "",
        "material": material_list,
        "color": colour,
        "diamonds": "False",
        "diamond_carats": clean_matches,
        "gemstone": gem_stone_list,
    }

    try:
        # Extract material data
        size_data = html_content.xpath('//div[@ class="field__input jewellery-sizes"]/button/text()')

        material_data = html_content.xpath(
            '//dt[@class="col-5 spec" and contains(text(),"Metal")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 " and contains(text(),"Metal")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 spec" and contains(text(),"金属")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 " and contains(text(),"金属")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 spec" and contains(text(),"Métal")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 " and contains(text(),"Métal")]/following-sibling::dd[1]/text()'
        )
        diamond_data = html_content.xpath(
            '//dt[@class="col-5 " and contains(text(),"Diamonds")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 spec" and contains(text(),"Diamonds")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 " and contains(text(),"ダイヤモンド")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 spec" and contains(text(),"ダイヤモンド")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 " and contains(text(),"Diamants")]/following-sibling::dd[1]/text() | '
            '//dt[@class="col-5 spec" and contains(text(),"Diamants")]/following-sibling::dd[1]/text()'
        )

        # Parse size data
        try:
            if size_data:
                result["size"] = [s.strip() for s in size_data]
            else:
                result["size"] = list()
        except Exception as e:
            logger.error(f"Error parsing size data: {e}", exc_info=True)
            result['size'] = []

        languages = ['en', 'fr', 'ja', 'ko', 'zh','us','uk','tw','sg','kr','jp','hk','fr','cn','ch','ae','au']
        materials_data_metals = []
        materials_data_stones = []
        materials_data_colour = []

        for lang in languages:
            materials_data_colour.extend(materials_data_json['colors'].get(lang, []))
            materials_data_metals.extend(materials_data_json['metals'].get(lang, []))
            materials_data_stones.extend(materials_data_json['gemstones'].get(lang, []))

        colors = materials_data_colour
        metals = materials_data_metals
        stones = materials_data_stones
        try:
            if material_data:
                try:
                    material_list.append(material_data[0].replace("\xa0", ' ').strip())
                except (json.JSONDecodeError, IndexError):
                    logging.warning("Failed to parse material data as JSON.")
            elif category_list:
                materials = [category_list[1].lower().strip() for i in metals if i.lower() in category_list[1].lower()]
                materials_filtered = list(set([
                    i.replace("\xa0", ' ') for i in materials if not any(i != j and i in j for j in materials)
                ]))
                material_list.extend(materials_filtered)
        except Exception as e:
            logger.error(f"Material parsing error: {e}", exc_info=True)

        # Parse diamond data
        # Extract diamond description safely
        try:
            if diamond_data:
                try:
                    result["diamonds"] = "True"
                    clean_matches.append(diamond_data[0].strip())
                except (json.JSONDecodeError, IndexError):
                    logging.warning("Failed to parse material data as JSON.")
            elif len(category_list)>2:
                diamond_list = ['diamonds', 'diamond', 'diamant', 'diamants', 'diamanten', '钻石', 'ヴェダイアモンド', "ダイヤモンド"]
                if any(word.strip() in diamond_list for word in category_list):
                    result["diamonds"] = "True"
                    if region.upper() == "FR" or region.upper() == "CH":
                        match = re.search(r'diamant.*?(\d+,\d+|\d+)\s*carat\s+', description, re.IGNORECASE)
                        if match:
                            diamond_carats = match.group(1).replace(",", ".")
                            clean_matches.append(diamond_carats)
                    else:
                        pattern = r'(\d+(?:\.\d+)?)\s*(?:carat|ct)s?'
                        matches = re.findall(pattern, description.replace(',', '.'), re.IGNORECASE)
                        for i in matches:
                            result["diamonds"] = "True"
                            if "/" in i:
                                clean_matches.extend(i.split("/"))
                            else:
                                clean_matches.append(i)
        except Exception as e:
            logger.error(f"Diamond description parsing failed: {e}", exc_info=True)

        if result["material"]:
            colour = [i for i in colors if any(i.lower() in material.lower() for material in result["material"])]

        try:
            if len(colour)>1:
                if len(category_list)>3+len(colour):
                    gems = category_list[2+len(colour)].strip()
                    colors.append("lapis")
                    colors.append("stone")
                    colors.append("pierre")
                    colors.append("ストーン")
                    colors.append("ラピス")

                    if any(c for c in colors if c in gems):
                        gem_stone_list.append({gems.strip(): None})
                    else:
                        gems_list = gems.split()
                        gem_stone_list.extend({gems.strip(): None} for gems in gems_list)

                    colors.remove("lapis")
                    colors.remove("stone")
                    colors.remove("pierre")
                    colors.remove("ストーン")
                    colors.remove("ラピス")

            else:
                if len(category_list)>3:
                    gems = category_list[3].strip()
                    colors.append("lapis")
                    colors.append("stone")
                    colors.append("pierre")
                    colors.append("ストーン")
                    colors.append("ラピス")
                    if any(c for c in colors if c.lower() in gems.lower()):
                        gem_stone_list.append({gems.strip(): None})
                    else:
                        gems_list = gems.split()
                        gem_stone_list.extend({gems.strip(): None} for gems in gems_list)
                    colors.remove("lapis")
                    colors.remove("stone")
                    colors.remove("pierre")
                    colors.remove("ストーン")
                    colors.remove("ラピス")


            if not gem_stone_list:
                gem_stone_list = [{gem.strip(): None} for gem in category_list if any(gem.strip().lower() in stone.lower() for stone in stones)]
        except Exception as e:
            logger.error(f"Error parsing gemstone data: {e}", exc_info=True)

        if clean_matches:
            result['diamond_carats'] = clean_matches
        if colour:
            filtered_colour = list()
            for m in colour:
                if not any((m != other and m in other) for other in colour):
                    filtered_colour.append(m)
            result["color"] = list(set(filtered_colour))
        if gem_stone_list:
            gemstones = list({tuple(sorted(d.items())): d for d in gem_stone_list}.values())
            output = []
            for item in gemstones:
                for name, value in item.items():
                    for color in materials_data_colour:
                        name = name.replace(color, '').strip()
                    output.append({name: value})
            result['gemstone'] = output
        if material_list:
            result['material'] = material_list

        # Update the data dictionary
        data.update(result)

    except Exception as e:
        logging.error(f"Error parsing material data: {e} {data['product_url']}")


def parse_data(response, materials_data, platform,region):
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
        html_content = html.fromstring(response.text)

        # Extract structured data (JSON-LD)
        try:
            structured_data = html_content.xpath(
                '//div[@data-action="Product-Show"]/@data-gtmdata'
            )
            structured_data = json.loads(structured_data[0]) if structured_data else {}
        except Exception as e:
            logging.error(f"Failed to extract or parse structured product JSON: {e}")
            structured_data = {}

        try:
            category_json = html_content.xpath(
                '//script[contains(text(), "BreadcrumbList") and contains(text(), "@type")]/text()'
            )
            category_data = json.loads(category_json[0]) if category_json else {}
        except Exception as e:
            logging.error(f"Failed to extract or parse structured product JSON: {e}")
            category_data = {}

        if category_data:
            category_list = category_data.get('itemListElement', [])
        else:
            category_list = []

        if len(category_list)>2:
            category = [c["name"] for c in category_list if c["position"] == 3]
        else:
            category = None

        if region.upper() == "JP":
            if structured_data:

                try:
                    product_url = response.url
                except Exception as e:
                    logging.error(f"Failed to extract product URL: {e}")
                    product_url = response.url

                product_code = structured_data.get('item_id', '').replace("@",'')

                try:
                    price = structured_data['productPrice']
                except Exception as e:
                    logging.error(f"Failed to extract price: {e}")
                    price = "N/A"

                # Extract currency
                if price != "N/A":
                    try:
                        currency = structured_data.get('currency', {})
                    except Exception as e:
                        logging.error(f"Failed to extract price: {e}")
                        currency = None
                else:
                    currency = "N/A"

                # Product image URL
                try:
                    image = structured_data.get('item_image_url', [])
                except Exception as e:
                    logging.error(f"Failed to extract product image URL: {e}")
                    image = " "

                try:
                    description1 = html_content.xpath(
                        '//div[@class="rich-text copy-standard description__text"]/text()[normalize-space()]')[0]
                except Exception as e:
                    logging.error(f"Failed to extract product description 1: {e}")
                    description1 = None

                if category_list:
                    temp = category_list[-1]['name']
                    description_list = temp.split(" - ", 1)
                    description = description_list[-1]
                    name =description_list[0]
                    categories = description_list[-1]
                    if categories:
                        category_list_ = categories.split("、")
                        if not category:
                            category = category_list_

                    else:
                        category_list = []
                else:
                    categories = html_content.xpath('//li[@class="breadcrumb__item "]//text()')
                    if categories:
                        categories = crawl_obj.clean_text(' '.join(categories)).split('-')[-1]
                        if categories:
                            category_list_ = categories.split("、")
                            if not category:
                                category = category_list
                    else:
                        description = ''
                        category_list_ = []
            else:
                p_name_and_category = [c["name"] for c in category_list if c["position"] == 2]
                temp_list = p_name_and_category[0].split(" - ")
                name = temp_list[0]
                category_list_ = temp_list[-1].split("、")
                if not category:
                    category = category_list
                product_url = response.url
                product_code = html_content.xpath('//div[@class="product-details product-detail container-fluid pl-0 pr-0"]/@data-pid')[0].replace("@",'')
                price = 'N/A'
                currency = 'N/A'
                image = html_content.xpath('//img[@class="img-block ls-is-cached gallery-image"]/@src')[0]
                description1 = html_content.xpath(
                    '//div[@class="rich-text copy-standard description__text"]/text()[normalize-space()]')[0]
        else:
            if structured_data:
                try:
                    name = structured_data.get('item_name', '')
                except Exception as e:
                    logging.error(f"Failed to extract product Name: {e}")
                    name = " "

                try:
                    product_url = response.url
                except Exception as e:
                    logging.error(f"Failed to extract product URL: {e}")
                    product_url = response.url

                product_code = structured_data.get('item_id', '').replace("@",'')


                try:
                    price = structured_data['productPrice']
                except Exception as e:
                    logging.error(f"Failed to extract price: {e}")
                    price = "N/A"

                if price != "N/A":
                    try:
                        currency = structured_data.get('currency', {})
                    except Exception as e:
                        logging.error(f"Failed to extract price: {e}")
                        currency = None
                else:
                    currency = "N/A"

                # Product image URL
                try:
                    image = structured_data.get('item_image_url', [])
                except Exception as e:
                    logging.error(f"Failed to extract product image URL: {e}")
                    image = " "

                try:
                    description1 = html_content.xpath('//div[@class="rich-text copy-standard description__text"]/text()[normalize-space()]')[0]
                except Exception as e:
                    logging.error(f"Failed to extract product description 1: {e}")
                    description1 = None

                if category_list:
                    description_list = category_list[-1]['name'].split(" - ", 1)
                    description = description_list[-1]
                    if description:
                        category_list_ = description.split(",")
                        if not category:
                            category = category_list_
                    else:
                        category_list_ = []
                else:
                    categories = html_content.xpath('//li[@class="breadcrumb__item "]//text()')
                    if categories:
                        categories = crawl_obj.clean_text(' '.join(categories)).split('-')[-1]
                        if categories:
                            category_list_ = categories.split(",")
                            if not category:
                                category = category_list_
                    else:
                        description = ''
                        category_list_ = []
            else:
                p_name_and_category = category_list[-1]['name']
                temp = p_name_and_category.split('-')
                name = temp[0].strip()
                category_list_ = temp[-1].split(",")
                if not category:
                    category = category_list_
                product_url = response.url
                product_code = html_content.xpath(
                    '//div[@class="product-details product-detail container-fluid pl-0 pr-0"]/@data-pid')[0].replace("@",'')
                price = 'N/A'
                currency = 'N/A'
                image = html_content.xpath('//img[@class="img-block ls-is-cached gallery-image"]/@src')[0]
                description1 = html_content.xpath(
                    '//div[@class="rich-text copy-standard description__text"]/text()[normalize-space()]')[0]

        try:
            description2 = html_content.xpath('(//div[@class="specs-group accordion-tab accordion-item"])[1]//text()')
        except Exception as e:
            logging.error(f"Failed to extract product description 2: {e}")
            description2 = None



        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'CHOPARD',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': html_content.xpath('//html/@lang')[0].split('-')[0] if html_content.xpath('//html/@lang') else '',
            'product_url': product_url,
            'product_name': name,
            'product_code': product_code,
            'price': str(price),
            'currency': currency,
            'subcategory': category[0],
            'product_image_url': image,
            'product_description_1': crawl_obj.clean_text(description1),
            'product_description_2': crawl_obj.clean_text(" ".join(description2)),
            'product_description_3': "",
        }
        # Parse materials and queue the result
        try:
            parse_material_data(html_content, data, category_list_, crawl_obj.clean_text(description+description1+" ".join(description2)), materials_data, region)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)

        # Push to output queue
        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return product_code
    except Exception as e:
        logging.error(f"Unhandled error while parsing full product data: {e}", exc_info=True)


def fetch_product_data(link, token, cookies, headers, materials_data, platform,region):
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
    args = {
        "url": link,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies": cookies,
        "use_impersonate": True,
        "proxies": None
    }

    response = crawl_obj.fetch_page(**args)
    if response:
        product_code = parse_data(response, materials_data, platform,region)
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

    token = os.environ.get("scrapedo_token") # not in use
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, token, cookies, headers, materials_data, args.platform,
                                                     args.region), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)
