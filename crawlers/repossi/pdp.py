import sys
from urllib.parse import urljoin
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
import html as python_html

## Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Chaumet.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Chaumet')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()



def parse_material_data(html_content, description, data, materials_data_json, region):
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
        "gemstone": all_stone_ct_matches,
    }

    try:
        # Extract material data
        material_data = html_content.xpath(
            '//p[@class="text-black mb-4" and contains(text(),"Description")]/following-sibling::p |'
            '//p[@class="text-black mb-4" and contains(text(),"説明")]/following-sibling::p'
        )
        gemstones_data = html_content.xpath(
            '//p[@class="text-black mb-4" and contains(text(),"Description")]/following-sibling::p | '
            '//p[@class="text-black mb-4" and contains(text(),"説明")]/following-sibling::p'
        )

        size_data = html_content.xpath(
            '//select[@name="options[Size]"]/option/@value'
        )

        # Parse size data
        try:
            if size_data:
                # size = ' | '.join(size_data)
                result["size"] = size_data
            else:
                result["size"] = list()
        except Exception as e:
            logger.error(f"Error parsing size data: {e}", exc_info=True)
            result['size'] = []

        languages = ['en', 'fr', 'ja', 'ko', 'zh','jp','kr']
        materials_data_metals = []
        materials_data_stones = []
        materials_data_colour = []

        for lang in languages:
            materials_data_colour.extend(materials_data['colors'].get(lang, []))
            materials_data_metals.extend(materials_data['metals'].get(lang, []))
            materials_data_stones.extend(materials_data['gemstones'].get(lang, []))

        colors = materials_data_colour
        metals = materials_data_metals
        stones = materials_data_stones

        if data['country'] == 'JP':
            # Parse material data
            try:
                if material_data:
                    material_data = ''.join(
                        [html.tostring(material_data[i], pretty_print=True).decode() for i in range(len(material_data))])
                    try:
                        material_data = python_html.unescape(material_data)
                        material = [i for i in metals if i.lower() in material_data]
                        if material:
                            cleaned_material = [material[0]]
                        else:
                            material = [i for i in metals if i.lower() in data['product_name'].lower() or i.lower() in data['product_description_1'].lower() ]
                            if material:
                                cleaned_material = [material[0]]
                            else:
                                cleaned_material = list()
                    except Exception as e:
                        cleaned_material = list()
                        logger.error(f"Material parsing error: {e}", exc_info=True)

                filtered_material = list()
                for m in cleaned_material:
                    if not any((m != other and m in other) for other in cleaned_material):
                        filtered_material.append(m)
                cleaned_material = list(set(filtered_material))
                result["material"] = cleaned_material
            except Exception as e:
                logger.error(f"Material parsing error: {e}", exc_info=True)

            try:
                gemstones_data = ''.join(
                    [html.tostring(gemstones_data[i], pretty_print=True).decode() for i in range(len(gemstones_data))])
                diamond_description = python_html.unescape(gemstones_data) + description if gemstones_data else ""
                diamond_list = ['diamond', 'diamant', 'diamanten', '钻石', 'ダイヤモンド',"ヴェダイアモンド","ダイアモンド"]
                if any(word in diamond_description or word in description for word in diamond_list):
                    result["diamonds"] = "True"
                    pattern = r'(\d+(?:\.\d+)?)\s*(?:カラット|ct)s?'

                    matches = re.findall(pattern, diamond_description, re.IGNORECASE)

                    gem_stone = [i for i in stones if i.lower() in diamond_description.lower()]
                    if len(gem_stone) > 0:
                        for gemstone in gem_stone:
                            stone_ct_matches = list()
                            pattern1 = fr'{gemstone}\s*[\w\-]*\s+([\d\.]+)\s*(?:ct|カラット)'

                            # Second pattern: when weight comes before the gemstone (e.g., "0.33 ct emerald")
                            pattern2 = fr'([\d\.]+)\s*(?:ct|カラット)\s+{gemstone}'

                            # Find all matches using the first pattern (gemstone before weight)
                            matches1 = re.findall(pattern1, diamond_description, flags=re.IGNORECASE)
                            stone_ct_matches.extend(matches1)

                            # Find all matches using the second pattern (weight before gemstone)
                            matches2 = re.findall(pattern2, diamond_description, flags=re.IGNORECASE)
                            stone_ct_matches.extend(matches2)

                            if stone_ct_matches:
                                gem_stone_list.append({gemstone.strip(): stone_ct_matches[0]})
                                all_stone_ct_matches.extend(stone_ct_matches)
                            else:
                                if any('ルビー' in d.keys() for d in gem_stone_list) and gemstone.strip() == 'やルビー':
                                    continue
                                gem_stone_list.append({gemstone.strip(): None})

                    for i in matches:
                        if "/" in i:
                            clean_matches.extend(i.split("/"))
                        else:
                            clean_matches.append(i)
                    if clean_matches:
                        for i in range(len(all_stone_ct_matches)):
                            if all_stone_ct_matches[0] in clean_matches:
                                clean_matches.remove(all_stone_ct_matches[0])
                    if clean_matches:
                        result["diamond_carats"] = clean_matches
            except Exception as e:
                logger.error(f"Diamond description parsing failed: {e}", exc_info=True)
            if result["material"]:
                colour = [i for i in colors if i in result["material"][0]]
        else:
            # Parse material data
            try:
                if material_data:
                    material_data = ''.join(
                        [html.tostring(material_data[i], pretty_print=True).decode() for i in range(len(material_data))])
                    try:
                        pattern = r'(\d+(\.\d+)?\s*(gr|g|gram))\s*([^\r\n<]+)(?=\s*<|$|[\r\n])'

                        # Search for the pattern
                        match = re.search(pattern, material_data)
                        if match:
                            # If a match is found, capture the material part (group 4 will contain the material text)
                            material_ = match.group(4).strip()

                            # Regex pattern to remove digits and everything after them from the material
                            clean_pattern = r'\s*\d+\s*[\w]*'

                            # Remove digits and everything after them (like 18K)
                            cleaned_material = [re.sub(clean_pattern, '', material_)]
                        else:
                            pattern = r'(?<=\bin\s)(.*?)(?=\swith\b|$)'
                            match = re.search(pattern, data['product_name'])
                            if match:
                                cleaned_material = [match.group(0)]
                            else:
                                r = [i for i in metals if i.lower() in data['product_name'].lower()]
                                if r:
                                    cleaned_material = r
                                else:
                                    r = [i for i in metals if i.lower() in description]
                                    if r:
                                        cleaned_material = r
                                    else:
                                        cleaned_material = list()
                        filtered_material = list()
                        for m in cleaned_material:
                            if not any((m != other and m in other) for other in cleaned_material):
                                filtered_material.append(m)
                        cleaned_material = list(set(filtered_material))
                        if "or" in ''.join(cleaned_material).lower() and "gold" in ''.join(cleaned_material).lower():
                            cleaned_material.remove("or")
                        result["material"] = cleaned_material
                    except (json.JSONDecodeError, IndexError):
                        logging.warning("Failed to parse material data as JSON.")
                else:
                    result["material"] = list()
            except Exception as e:
                logger.error(f"Material parsing error: {e}", exc_info=True)

            # Parse diamond data
            try:
                if gemstones_data:
                    gemstones_data = ''.join(
                        [html.tostring(gemstones_data[i], pretty_print=True).decode() for i in range(len(gemstones_data))])

                    gemstones_data = python_html.unescape(gemstones_data)
                    # Check for diamonds and extract carat information
                    diamond_description = gemstones_data + description if gemstones_data else ""
                    diamond_list = ['diamond', 'diamant', 'diamanten', '钻石' , 'ダイヤモンド',"ヴェダイアモンド"]
                    if any(word in diamond_description or word in description  for word in diamond_list):
                        result["diamonds"] = "True"
                        pattern = r'(\d+(?:\.\d+)?)\s*(?:carat|ct)s?'
                        matches = re.findall(pattern, diamond_description.replace(',','.'), re.IGNORECASE)
                        for i in matches:
                            if "/" in i:
                                clean_matches.extend(i.split("/"))
                            else:
                                clean_matches.append(i)
                        # Parse gemstones
                        pattern = r'(?<=<br>)([^\r\n<]+)(?=\s*stone)'

                        # Find all matches
                        gemstones_found = re.findall(pattern, gemstones_data, flags=re.IGNORECASE)

                        if len(gemstones_found) > 0:
                            for gemstone in gemstones_found:
                                stone_ct_matches = list()
                                pattern1 = fr'{gemstone}\s*[\w\-]*\s+([\d\.]+)\s*(?:ct|carat)'

                                # Second pattern: when weight comes before the gemstone (e.g., "0.33 ct emerald")
                                pattern2 = fr'([\d\.]+)\s*(?:ct|carat)\s+{gemstone}'

                                # Find all matches using the first pattern (gemstone before weight)
                                matches1 = re.findall(pattern1, diamond_description, flags=re.IGNORECASE)
                                stone_ct_matches.extend(matches1)

                                # Find all matches using the second pattern (weight before gemstone)
                                matches2 = re.findall(pattern2, diamond_description, flags=re.IGNORECASE)
                                stone_ct_matches.extend(matches2)
                                if stone_ct_matches:
                                    gem_stone_list.append({gemstone.strip(): stone_ct_matches[0]})
                                    all_stone_ct_matches.extend(stone_ct_matches)
                                else:
                                    gem_stone_list.append({gemstone.strip(): None})

                        else:
                            gemstones_found = [i for i in stones if i.lower() in diamond_description.lower()]
                            for gemstone in gemstones_found:
                                stone_ct_matches = list()
                                pattern1 = fr'{gemstone}\s*[\w\-]*\s+([\d\.]+)\s*(?:ct|carat)'

                                # Second pattern: when weight comes before the gemstone (e.g., "0.33 ct emerald")
                                pattern2 = fr'([\d\.]+)\s*(?:ct|carat)\s+{gemstone}'

                                # Find all matches using the first pattern (gemstone before weight)
                                matches1 = re.findall(pattern1, diamond_description, flags=re.IGNORECASE)
                                stone_ct_matches.extend(matches1)

                                # Find all matches using the second pattern (weight before gemstone)
                                matches2 = re.findall(pattern2, diamond_description, flags=re.IGNORECASE)
                                stone_ct_matches.extend(matches2)
                                if stone_ct_matches:
                                    gem_stone_list.append({gemstone.strip(): stone_ct_matches[0]})
                                    all_stone_ct_matches.extend(stone_ct_matches)
                                else:
                                    gem_stone_list.append({gemstone.strip(): None})

                        if clean_matches:
                            for i in range(len(all_stone_ct_matches)):
                                if all_stone_ct_matches[0] in clean_matches:
                                    clean_matches.remove(all_stone_ct_matches[0])
                        if clean_matches:
                            result["diamond_carats"] = clean_matches
            except Exception as e:
                logger.error(f"Diamond description parsing failed: {e}", exc_info=True)

            if result["material"]:
                temp = result["material"][0].split(" ")
                if len(temp) > 1:
                    colour = [temp[0]]
                else:
                    colour = [i for i in colors if i.lower() in result["material"][0].lower()]

        if colour:
            result["color"] = colour
        if gem_stone_list:
            seen = set()
            unique_dicts = []

            for d in gem_stone_list:
                # Normalize key-value pairs to lowercase (value only if it's a string)
                normalized = tuple((k.lower(), v.lower() if isinstance(v, str) else v) for k, v in d.items())
                if normalized not in seen:
                    seen.add(normalized)
                    unique_dicts.append(d)

            gemstones = list({tuple(sorted(d.items())): d for d in gem_stone_list}.values())
            output = []
            for item in gemstones:
                for name, value in item.items():
                    for color in materials_data_colour:
                        name = name.replace(color, '')
                    output.append({name: value})
            result['gemstone'] = output


        # Update the data dictionary
        data.update(result)

    except Exception as e:
        logger.error(f"Error parsing material data: {e}", exc_info=True)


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
        html_content = html.fromstring(response.text)
        # Extract structured data (JSON-LD)
        try:
            structured_data = html_content.xpath(
                '//script[contains(text(), "Product") and contains(text(), "@type")]/text()')
            structured_data = json.loads(structured_data[0]) if structured_data else {}
        except Exception as e:
            logging.error(f"Failed to extract or parse structured product JSON: {e}")
            structured_data = {}

        try:
            name = structured_data.get('name', '')
        except Exception as e:
            logging.error(f"Failed to extract product name: {e}")
            name = None
        # Extract price
        try:
            price = html_content.xpath('//meta[@itemprop="price"]/@content')
        except Exception as e:
            logging.error(f"Failed to extract price: {e}")
            price = "N/A"
        # Extract currency
        try:
            currency = html_content.xpath(
                '//input[@class="border-solid py-3 pl-12 border-b border-gray-200 focus:border-black focus:outline-none block w-full placeholder-gray-700 text-black text-base"]/@data-cart-currency | '
                '//meta[@id="in-context-paypal-metadata"]/@data-currency'
            )
            if not currency:
                currency = html_content.xpath(
                    '//meta[@itemprop="priceCurrency"]/@content'
                )
        except Exception as e:
            logging.error(f"Failed to extract currency: {e}")
            currency = "N/A"
        # Descriptions
        try:
            description_3 = []
            if region.upper() == "JP":
                description_3 += html_content.xpath(
                    '//p[@class="text-black mb-4" and contains(text(),"説明")]/following-sibling::p/text()'
                )

            else:
                # Description section
                description_3 += html_content.xpath(
                    '//p[@class="text-black mb-4" and contains(text(),"Description")]/following-sibling::p/text()'
                )
        except Exception as e:
            logging.error(f"Failed to extract product description 1: {e}")
            description_3 = None

        # Product image URL
        try:
            images = html_content.xpath('//img[@class="object-contain w-full lazyload"]/@data-srcset')
            images = urljoin("https:",images[0].split()[0])
        except Exception as e:
            logging.error(f"Failed to extract product image URL: {e}")
            images = " "

        languages = ['en','ja']
        static_categories = []
        for lang in languages:
            static_categories.extend(materials_data['subcategory'].get(lang, []))


        category = structured_data.get('category', '')
        if category.lower() not in name.lower():
            category = [i for i in static_categories if i.lower() in name.lower()]
            category = category[0] if category else structured_data.get('category', '')

        product_code = structured_data.get('sku', '')
        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'REPOSSI',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': html_content.xpath('//html/@lang')[0] if html_content.xpath('//html/@lang') else '',
            'product_url': link,
            'product_name': name,
            'product_code': product_code,
            'price': round(float(re.sub(r"[^\d.]", '', price[0]))) if price else None,
            'currency': currency[0] if currency else '',
            'subcategory': category,
            'product_image_url': images,
            'product_description_1': crawl_obj.clean_text(structured_data.get('description', '')),
            'product_description_2': crawl_obj.clean_text(' '.join(description_3)),
            'product_description_3': '',
        }
        # Parse materials and queue the result
        try:
            parse_material_data(html_content, data['product_description_1'], data, materials_data, region)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)
        # Push to output queue
        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return product_code
    except Exception as e:
        # logging.error(response.url)
        logging.error(f"Error parsing data: {e} in {response.url}")


def fetch_product_data(link, token, cookies,headers, materials_data,region,platform):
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

    links = list(set(links))
    while True:
        with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
            results = executor.map(
                lambda link: fetch_product_data(
                    link, token, cookies, headers,
                    materials_data, args.region,args.platform
                ),
                links
            )
        # Convert the queue to a list
        data_list = list(data_queue.queue)
        links = [url for url in links if url not in [i['product_url'] for i in data_list]]
        if len(links) == 0:
            break

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)
