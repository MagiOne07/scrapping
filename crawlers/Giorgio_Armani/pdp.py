import datetime
import json
import concurrent.futures
import re
import sys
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

# Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Giorgio Armani.")
parser.add_argument("--platform", default="Giorgio_Armani", help="Brand Name (e.g., 'Giorgio Armani')")
parser.add_argument("--region", default="jp", help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", default=100, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj = Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()


def parse_material_data(html_content, description, data, materials_data, region, response , product_name):
    """
    Parses the material-related information from HTML content and updates the provided data dictionary.
    """

    description_2_clean = None
    description_2_clean_for_regex = None
    nuxt_script_raw = html_content.xpath('//script[@id="__NUXT_DATA__"]//text()')
    nuxt_script_str = ''.join(nuxt_script_raw).replace('\\n', '').replace('\\r', '').replace('\\t', '').replace('\n', '').replace('\r', '').replace('\t', '')
    pattern_material = r'(?:MAIN MATERIAL|MATERIAL|Body|本体):[^"]*",\s*"([^"]{20,}?)"'
    description_match = re.search(pattern_material, nuxt_script_str, flags=re.IGNORECASE)
    pattern_desc2_html = r'"([^"]*?<br>[^"]*?)"'
    description_match_2 = re.search(pattern_desc2_html, nuxt_script_str)

    if not description_match_2:
        # Fallback: Match encoded <br>
        pattern_desc2_escaped = r'"(?:MAIN MATERIAL|MATERIAL|Body|本体):[^"]*",\s*"[^"]*",\s*\[[^\]]+\],\s*"([^"]*(?:<br>|\\u003Cbr>)[^"]*)"'
        description_match_2 = re.search(pattern_desc2_escaped, nuxt_script_str)

    if description_match_2:
        description_2 = description_match_2.group(1).strip()
        description_2_clean_for_regex = description_2.split('\\u003Cbr>')
        # Clean escaped <br> tags and HTML tags
        description_2 = description_2.replace('\\u003Cbr>', '<br>').replace('\\\\u003Cbr>', '<br>').replace('\xa0',
                                                                                                            ' ')
        description_2_clean = re.sub(r'<[^>]+>', ' ', description_2).strip()
        description_2_clean = re.sub(r'\s+', ' ', description_2_clean)



    result = {
        "size": [],
        "material": [],
        "diamonds": "",
        "diamond_carats": [],
        "gemstone": []
    }
    material_data = []
    material_data_all = []
    material_data_with_diamond = []
    diamond_data = []

    try:
        # todo MATERIALS
        materials_details_json = html_content.xpath('//script[@id="__NUXT_DATA__"]//text()')
        materials_details_json = str(materials_details_json).replace("['", "").replace("']", "")
        try:
            patterns = [
                r'"MAIN MATERIAL:\s*([^\"]+)"',
                r'"MATERIAL:\s*([^\"]+)"',
                r'"本体:\s*([^\"]+)"',
                r'"Body:\s*([^\"]+)"',
                r'"本体:\s*([^\n\r]+)"',
                r'(\d+%)\s*([A-Z\s\u3040-\u30ff\u4e00-\u9fffーァ-ヶー・]+)'
            ]

            material_data_with_diamond = []

            for pat in patterns:
                match = re.findall(pat, materials_details_json)
                if match:
                    if isinstance(match[0], tuple):
                        material_data_with_diamond = [m[1].strip() for m in match if m[1].strip()]
                    else:
                        sub_matches = re.findall(r'(\d+%)\s*([A-Z\s\u3040-\u30ff\u4e00-\u9fffーァ-ヶー・]+)',
                                                 match[-1].upper())
                        material_data_with_diamond = [m[1].strip() for m in sub_matches if m[1].strip()]
                    break

            material_data_with_diamond = [
                ' '.join(w if w.isupper() else w.capitalize() for w in m.split())
                for m in material_data_with_diamond if m
            ]

            material_data_all = [m for m in material_data_with_diamond if m.upper() != 'DIAMOND']
            material_data_all = list(set(material_data_all))
            material_data_with_diamond = list(set(material_data_with_diamond))

            result['material'] = material_data_all
            result['material_with_diamond'] = material_data_with_diamond

        except Exception:
            try:
                material_data = []
                for material in materials_data.get('metals', {}).get(region, []):
                    if material and material.lower() in product_name.lower():
                        material_data.append(material.strip().upper())
                result['material'] = list(set(material_data))
            except:
                result['material'] = []

        #todo DIAMOND

        try:
            if diamond_data or 'DIAMOND' in result['material_with_diamond'] or 'diamond' in result['material_with_diamond'] or 'Diamond' in result['material_with_diamond'] or 'ダイヤモンド' in result['material_with_diamond']:
                result['diamonds'] = True
            else:
                result['diamonds'] = False
        except:
            result['diamonds'] = False

        try:
            result['gemstone'] = []

            if (
                    diamond_data
                    or 'DIAMOND' in result.get('material_with_diamond', [])
                    or 'diamond' in result.get('material_with_diamond', [])
                    or 'Diamond' in result.get('material_with_diamond', [])
                    or 'ダイヤモンド' in result.get('material_with_diamond', [])
            ):
                # If gemstone not yet identified, try to infer from material
                if result.get('gemstone') == []:
                    gemstone_data = []
                    for gemstone in materials_data.get('gemstones', {}).get(region, []):
                        if gemstone.lower() in ' , '.join(result.get('material', [])).lower():
                            gemstone_data.append(gemstone)
                    result['gemstone'] = list(set(
                        g.lower() for g in gemstone_data if g.lower() not in ('ダイヤモンド', 'diamond', 'diamonds')
                    ))

                # Proceed if gemstone list exists
                if result.get('gemstone'):
                    # Normalize gemstone list
                    if isinstance(result['gemstone'], list) and all(isinstance(g, str) for g in result['gemstone']):
                        gem_list = [g.lower() for g in result['gemstone']]
                    else:
                        gem_list = [list(d.keys())[0].lower() for d in result['gemstone'] if isinstance(d, dict)]

                    gem_pattern = '|'.join(re.escape(g) for g in gem_list)

                    pattern = re.compile(
                        rf'(?:'
                        rf'(\d{{1,3}}\.\d{{1,2}})[\xa0\s]*?(?:ct|カラット).*?({gem_pattern})'
                        rf'|'
                        rf'({gem_pattern}).*?(\d{{1,3}}\.\d{{1,2}})[\xa0\s]*?(?:ct|カラット)'
                        rf')',
                        re.IGNORECASE
                    )

                    output = []
                    matched = set()

                    try:
                        for line in description_2_clean_for_regex:
                            line = line.lower()
                            for m in pattern.finditer(line):
                                if m.group(1) and m.group(2):  # carat first
                                    carat = m.group(1)
                                    gem = m.group(2).lower()
                                elif m.group(3) and m.group(4):  # gem first
                                    gem = m.group(3).lower()
                                    carat = m.group(4)
                                else:
                                    continue

                                output.append({gem: carat})
                                matched.add(gem)

                        # Add unmatched gems with None
                        for gem in gem_list:
                            if gem not in matched:
                                output.append({gem: None})

                        result['gemstone'] = output if output else [{gem: None} for gem in gem_list]

                    except Exception as e:
                        result['gemstone'] = [{gem: None} for gem in gem_list]
                else:
                    # If gemstone not detected but material has gemstones
                    if materials_data.get('gemstones', {}).get(region):
                        result['gemstone'] = list(set(
                            gem.lower()
                            for gem in materials_data['gemstone'][region]
                            if gem.lower() not in ('diamond', 'ダイヤモンド') and gem.lower() in description_2_clean.lower()
                        ))

                        if result.get('gemstone'):
                            gem_list = [g.lower() for g in result['gemstone']]
                            gem_pattern = '|'.join(re.escape(g) for g in gem_list)
                            pattern = re.compile(
                                rf'(?:'
                                rf'(\d{{1,3}}\.\d{{1,2}})[\xa0\s]*?(?:ct|カラット).*?({gem_pattern})'
                                rf'|'
                                rf'({gem_pattern}).*?(\d{{1,3}}\.\d{{1,2}})[\xa0\s]*?(?:ct|カラット)'
                                rf')',
                                re.IGNORECASE
                            )

                            output = []
                            matched = set()

                            try:
                                for line in description_2_clean_for_regex:
                                    line = line.lower()
                                    for m in pattern.finditer(line):
                                        if m.group(1) and m.group(2):  # carat first
                                            carat = m.group(1)
                                            gem = m.group(2).lower()
                                        elif m.group(3) and m.group(4):  # gem first
                                            gem = m.group(3).lower()
                                            carat = m.group(4)
                                        else:
                                            continue

                                        output.append({gem: carat})
                                        matched.add(gem)

                                for gem in gem_list:
                                    if gem not in matched:
                                        output.append({gem: None})

                                result['gemstone'] = output if output else [{gem: None} for gem in gem_list]

                            except Exception as e:
                                result['gemstone'] = [{gem: None} for gem in gem_list]
                    else:
                        result['gemstone'] = []
        except:
            result['gemstone'] = []
        try:
            size_data = html_content.xpath('(//div[@class="flex-1"]//span//span//text())[last()]')
            result['size'] = size_data
        except Exception as e:
            logger.error(f"Error parsing size data: {e}", exc_info=True)
            result['size'] = []
        try:
            pattern = re.compile(
                r'(?:'
                r'(\d{1,3}\.\d{1,2})[\s\u00a0]*?(?:ct|カラット)[\s\w\-:（）()]*?(?:diamonds?|ダイヤモンド)'
                r'|'
                r'(?:diamonds?|ダイヤモンド)[\s\w\-:（）()]*?(?:carats?:|カラット)?[\s\-:（）()]*?(\d{1,3}\.\d{1,2})'
                r'|'
                r'ダイヤモンド[（(][^）)]*?各[\s\u00a0]*?(\d{1,3}\.\d{1,2})[\s\u00a0]*?カラット[）)]'
                r'|'
                r'(?:合計)?[\s\u00a0]*?(\d{1,3}\.\d{1,2})[\s\u00a0]*?(?:ct|カラット)[\sの]*(?:ダイヤモンド)'
                r'|'
                r'(?:ダイヤモンド)?[^。\n\r]{0,15}?(?:合計[:：]?)\s*(\d{1,3}\.\d{1,2})\s*カラット'
                r'|'
                r'(?:合計|総)?カラット(?:数)?[:：]?\s*(\d{1,3}\.\d{1,2})'
                r'|'
                r'total[\s\-]?diamond[\s\-]?weight[:：]?\s*(\d{1,3}\.\d{1,2})\s*ct'
                r'|'
                r'(\d{1,3}\.\d{1,2})\s*ctの(?:ブリリアント)?ダイヤモンド'
                r'|'
                r'ダイヤモンド[^。\n\r:：]{0,30}装飾[:：]\s*(\d{1,3}\.\d{1,2})\s*カラット'
                r'|'
                r'[ァ-ンーA-Za-z\s]*カットのダイヤモンド[^。\n\r:：]{0,20}装飾[:：]\s*(\d{1,3}\.\d{1,2})\s*カラット'  # ✅ Format 9
                r')',
                re.IGNORECASE
            )

            matches = []

            for line in description_2_clean_for_regex:
                line = line.lower()
                for m in pattern.findall(line):
                    # Each match is a tuple (group1, group2) → only one will be non-empty
                    carat = next((val for val in m if val), None)
                    if carat:
                        matches.append(carat)

            # Remove duplicates and sort numerically
            result['diamond_carats'] = sorted(set(matches), key=lambda x: float(x))

        except Exception:
            result['diamond_carats'] = []

        # Update final data
        data.update(result)
    except Exception as e:
        logger.error(f"Error parsing material data: {e}", exc_info=True)


def parse_data(response, materials_data, region):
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
            structured_data_script = html_content.xpath(
                '//script[contains(text(), "Product") and contains(text(), "@type")]/text()')
            structured_data = json.loads(structured_data_script[0]) if structured_data_script else {}
        except Exception as e:
            logging.error(f"Failed to extract or parse structured product JSON: {e}")
            structured_data = {}

        # Extract price
        try:
            price = html_content.xpath('//div[@class="flex gap-x-2"]//span[@class="text-light-6"]//text()')
            price = price[0].strip() if price else structured_data.get('offers', {}).get('price')
            price_digits = ''.join(ch for ch in price if ch.isdigit()) if price else 'N/A'
        except Exception as e:
            logging.error(f"Failed to extract price: {e}")
            price = None
            price_digits = 'N/A'

        # Extract currency
        try:
            if price:
                if "AU$" in price:
                    currency = 'AUD'
                elif "HK$" in price:
                    currency = 'HKD'
                elif "CHF" in price:
                    currency = 'CHF'
                elif "€" in price:
                    currency = 'EUR'
                elif "£" in price:
                    currency = 'GBP'
                elif "₩" in price:
                    currency = 'KRW'
                elif "¥" in price:
                    currency = 'JPY'
                elif "$" in price:
                    currency = 'USD'
                else:
                    currency = "N/A"
            else:
                currency = "N/A"
        except Exception as e:
            logging.error(f"Failed to extract currency: {e}")
            currency = "N/A"

        # Product name
        try:
            product_name = html_content.xpath('//h1[@class="text-book-6 lg:text-book-5 order-1 uppercase lg:order-2"]/text()')
            product_name = product_name[0].strip() if product_name else structured_data.get('name', '')
        except Exception as e:
            logging.error(f"Failed to extract product name: {e}")
            product_name = structured_data.get('name', '')

        # Subcategory
        try:
            sub_category_script = html_content.xpath('//script[contains(text(), "sub_category")]/text()')
            if sub_category_script:
                match = re.search(r'"sub_category":"([^"]+)"', sub_category_script[0]).replace("克拉钻戒", "钻戒")
                sub_category_ = match.group(1) if match else "other"
            else:
                sub_category_ = "other"
                product_name_1 = " ".join(
                    html_content.xpath('//div[@class="description-product"]/p[@class="u-blue has-fade-out"]/text()'))
                for sub_cat in materials_data['subcategory'][region]:
                    if sub_cat.lower() in product_name.lower():
                        sub_category_ = sub_cat.replace("克拉钻戒", "钻戒")
                        break
                    elif "戒指" in product_name_1:
                        sub_category_ = "戒指"
                        break
        except Exception as e:
            logging.error(f"Failed to extract subcategory: {e}")
            sub_category_ = "other"

        # Product URL
        try:
            product_url = html_content.xpath('//link[@rel="canonical"]/@href')
            product_url = product_url[0].strip() if product_url else structured_data.get('url', '')
        except Exception as e:
            logging.error(f"Failed to extract product URL: {e}")
            product_url = structured_data.get('url', '')
        result = {}
        # Descriptions
        description = None
        description_1 = None
        description_2_clean = None
        try:
            # Extract raw text from the <script id="__NUXT_DATA__"> tag
            nuxt_script_raw = html_content.xpath('//script[@id="__NUXT_DATA__"]//text()')

            # Convert list to string and clean brackets
            nuxt_script_str = ''.join(nuxt_script_raw).replace('\\n', '').replace('\\r', '').replace('\\t', '').replace('\n', '').replace('\r', '').replace('\t', '')

            # ----------------------------
            # ✅ Extract description_1 (after MATERIAL or MAIN MATERIAL)
            # ----------------------------
            pattern_material = r'(?:MAIN\s+MATERIAL|MATERIAL|Body|本体):[^"]*",\s*"([^"]{20,}?)"'
            description_match = re.search(pattern_material, nuxt_script_str, flags=re.IGNORECASE)
            if description_match:
                description_1 = description_match.group(1).strip() if description_match else None

            pattern_desc2_html = r'"([^"]*?<br>[^"]*?)"'
            description_match_2 = re.search(pattern_desc2_html, nuxt_script_str)

            if not description_match_2:
                # Fallback: Match encoded <br>
                pattern_desc2_escaped = r'"(?:MAIN MATERIAL|MATERIAL|Body|本体):[^"]*",\s*"[^"]*",\s*\[[^\]]+\],\s*"([^"]*(?:<br>|\\u003Cbr>)[^"]*)"'
                description_match_2 = re.search(pattern_desc2_escaped, nuxt_script_str)

            if description_match_2:
                description_2 = description_match_2.group(1).strip()
                # Clean escaped <br> tags and HTML tags
                description_2 = description_2.replace('\\u003Cbr>', '<br>').replace('\\\\u003Cbr>', '<br>').replace('\xa0', ' ')
                description_2_clean = re.sub(r'<[^>]+>', ' ', description_2).strip()
                description_2_clean = re.sub(r'\s+', ' ', description_2_clean)
            else:
                description_2_clean = None
        except Exception as e:
            print(e)

        # Product image URL
        try:
            image_urls = html_content.xpath('//div[@id="ecommerce-block-slide-0"]//img/@src')
            if image_urls and "placeholder" not in image_urls[0]:
                product_image_url = image_urls[0]
            else:
                fallback_images = html_content.xpath('//img[@class="product-full-image js-zoom-media lazyloaded"]/@src')
                product_image_url = fallback_images[0] if fallback_images and "placeholder" not in fallback_images[
                    0] else " "
        except Exception as e:
            logging.error(f"Failed to extract product image URL: {e}")
            product_image_url = " "

        # Color
        try:
            color_description = html_content.xpath('//div[@class="gap-primitives-1 flex items-center"]//span[@class="text-light-6"]//text()')
            color_list = []
            if color_description:
                colors = color_description[0].strip().replace('、', ',').split(',')
                if colors:
                    color = colors[0].strip().replace('Platinum', '')
                    if '，' not in color:
                        color_txt = colors[0].replace("18K", "").strip()
                        color_list.append(color_txt)
                    else:
                        color_txt = color.split("，")[0].replace("18K", "")
                        color_list.append(color_txt.strip())
            else:
                ''

            if "铂" in "".join(color_list):
                color_list = []
        except Exception as e:
            logging.error(f"Failed to extract color: {e}")
            color_list = []
        # Construct product data dictionary
        product_code = product_url.split("-cod-")[1].rstrip('/').replace('-','') if product_url else None

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'GIORGIO ARMANI',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': html_content.xpath('//html/@lang')[0] if html_content.xpath('//html/@lang') else None,
            'product_url': product_url,
            'product_name': product_name,
            'product_code': product_code,
            'price': re.sub(r'[A-Za-z\$\€\£\,\s]', '', price_digits) if price_digits else "Price on demand",
            'currency': currency,
            'subcategory': sub_category_.replace('earrings', 'earring').replace('bracelets', 'bracelet'),
            'product_image_url': product_image_url,
            'product_description_1': description_1,
            'product_description_2': description_2_clean,
            'product_description_3': None,
            'color': color_list,
        }

        # Parse materials and queue the result
        try:
            parse_material_data(html_content, data['product_description_1'], data, materials_data, region, response , product_name)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)

        # Push to output queue
        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return product_code
    except Exception as e:
        logging.error(f"Unhandled error while parsing full product data: {e}", exc_info=True)


def fetch_product_data(link, token, cookies, headers, materials_data, platform, region):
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

    api_url = f"https://api.scrape.do/?token={token}&url={link}"
    args = {
        "url": api_url,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies": cookies,
        "use_impersonate": True
    }
    response = crawl_obj.fetch_page(**args)
    if response:
        product_code = parse_data(response, materials_data, region)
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
        executor.map(
            lambda link: fetch_product_data(link, token, cookies, headers, materials_data, args.platform, args.region),
            links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)
