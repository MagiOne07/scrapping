import codecs
import sys
from urllib.parse import urljoin
import demjson3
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
parser = argparse.ArgumentParser(description="Scrape product links from Pomellato.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Pomellato')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()


def parse_material_data(html_content, data, description, description2, materials_data1, region):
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
    carat = list()
    result = {
        "diamonds": "False",
        "diamond_carats": carat,
        "gemstone" : gem_stone_list,
    }
    languages = ['en', 'fr', 'ja', 'ko', 'zh', 'us', 'uk', 'tw', 'sg', 'kr', 'jp', 'hk', 'fr', 'cn', 'ch', 'ae', 'au']
    materials_data_stones = []
    materials_data_colour = []

    for lang in languages:
        materials_data_stones.extend(materials_data['gemstones'].get(lang, []))
        materials_data_colour.extend(materials_data['colors'].get(lang, []))
    stone = materials_data_stones
    try:

        diamond_list = ['diamonds', 'diamond', 'diamant', 'diamants', 'diamanten', '다이아몬드','钻石','钻','ヴェダイアモンド',"ダイアモンド", "ダイヤモンド"]
        # if any(word in (description1 or description2 or description3 or description4 or "").lower() for word in diamond_list):
        if any(word in description.lower() for word in diamond_list):
            result["diamonds"] = "True"


        text_lower = description.lower()
        try:
            carat_values = [float(m.replace(",", ".")) for m in re.findall(
                r'(?i)(?:\d+\s*\w*\s*)?(?:diamond[s]?|diamant[s]?|ダイヤモンド|ダイヤ|钻石|钻|白钻|다이아몬드|다이아).*?\(?[\s≈]*([\d.,]+)\s*(?:cts?|carats?|carat|cat|カラット|克拉|캐럿)\)?',
                text_lower)]
            if not carat_values:
                if re.search(r'(diamond[s]?|diamant[s]?|ダイヤモンド|ダイヤ|钻石|다이아몬드|钻|다이아)', text_lower):
                    matches = re.findall(
                        r'(?i)([\d.,]+)\s*(?:ct[s]?|carat[s]?|cat|カラット|克拉|钻|캐럿)|(?:ct[s]?|carat[s]?|cat|カラット|克拉|캐럿)\s*([\d.,]+)',
                        text_lower)
                    carat_values = [float(m[0].replace(",", ".")) if m[0] else float(m[1].replace(",", ".")) for m in
                                    matches]
                else:
                    carat_values = []

            if result["diamonds"] == "False":
                if any(word in description2.lower() for word in diamond_list):
                    result["diamonds"] = "True"

                text_lower = description2.lower()

                carat_values = [float(m.replace(",", ".")) for m in re.findall(
                    r'(?i)(?:\d+\s*\w*\s*)?(?:diamond[s]?|diamant[s]?|ダイヤモンド|ダイヤ|钻石|钻|다이아몬드|다이아).*?\(?[\s≈]*([\d.,]+)\s*(?:cts?|carats?|carat|cat|カラット|克拉|캐럿)\)?',
                    text_lower)]
                if not carat_values:
                    if re.search(r'(diamond[s]?|diamant[s]?|ダイヤモンド|ダイヤ|钻石|다이아몬드|钻|다이아)', text_lower):
                        matches = re.findall(
                            r'(?i)([\d.,]+)\s*(?:ct[s]?|carat[s]?|cat|カラット|克拉|钻|캐럿)|(?:ct[s]?|carat[s]?|cat|カラット|克拉|캐럿)\s*([\d.,]+)',
                            text_lower)
                        carat_values = [float(m[0].replace(",", ".")) if m[0] else float(m[1].replace(",", ".")) for m in
                                        matches]
                    else:
                        carat_values = []



            carat.extend(list(set(carat_values)))

        except Exception as e:
            logger.error(f"Error parsing diamond data: {e}", exc_info=True)



        excluded_keywords = [
            'diamond', 'gold',  # English
            'diamant', 'or',  # French
            'ダイヤモンド', 'ゴールド',  # Japanese
            '다이아몬드', '금',  # Korean
            '钻石', '黄金',"钻"  # Chinese
        ]


        # Multilingual gemstone names


        try:
            gemstone_names = set(stone)
            # Combine into regex
            gemstone_pattern = '|'.join(
                rf'{re.escape(gem.lower())}e?s?' for gem in gemstone_names
            )
            # Multilingual connector words
            connector_words = ['with', 'in', 'on', 'and', 'or', 'et', 'avec',
                               'と', 'または', '와', '과','与', '및', '또는', '和', '或']
            exclude_words_pattern = '|'.join(map(re.escape, connector_words))
            # Match gemstone with optional number and color

            if region.upper() == "CN":

                text = description.lower()

                if not gem_stone_list:
                    chinese_gemstone_pattern = '|'.join(
                        rf'{re.escape(gem)}' for gem in gemstone_names
                    )
                    chinese_regex = re.compile(
                        rf'(?:\d+)?\s*(颗)?([\u4e00-\u9fff]{{0,2}})({chinese_gemstone_pattern})',
                        re.IGNORECASE
                    )
                    carat_regex = re.compile(
                        r'([\d]+(?:[.,]\d+)?)\s*(克拉|ct|カラット|carat)',
                        re.IGNORECASE
                    )
                    matches = list(chinese_regex.finditer(text))
                    for idx, match in enumerate(matches):
                        classifier = match.group(1) or ''
                        color = match.group(2).strip()
                        stone = match.group(3).strip()
                        phrase = f"{classifier}{color}{stone}".strip()
                        # if any(ex in phrase for ex in excluded_keywords):
                        #     continue
                        # Look ahead after this gemstone match for carat
                        search_window_start = match.end()
                        search_window_end = matches[idx + 1].start() if idx + 1 < len(matches) else search_window_start + 30
                        search_window = text[search_window_start:search_window_end]
                        carat_match = carat_regex.search(search_window)
                        carat = carat_match.group(1).replace(",", ".") if carat_match else None
                        gem_stone_list.append({phrase: carat})

                if not gem_stone_list:
                    text = description2.lower()

                    chinese_gemstone_pattern = '|'.join(
                        rf'{re.escape(gem)}' for gem in gemstone_names
                    )
                    chinese_regex = re.compile(
                        rf'(?:\d+)?\s*(颗)?([\u4e00-\u9fff]{{0,2}})({chinese_gemstone_pattern})',
                        re.IGNORECASE
                    )
                    carat_regex = re.compile(
                        r'([\d]+(?:[.,]\d+)?)\s*(克拉|ct|カラット|carat)',
                        re.IGNORECASE
                    )
                    matches = list(chinese_regex.finditer(text))
                    for idx, match in enumerate(matches):
                        classifier = match.group(1) or ''
                        color = match.group(2).strip()
                        stone = match.group(3).strip()
                        phrase = f"{classifier}{color}{stone}".strip()
                        if any(ex in phrase for ex in excluded_keywords):
                            continue
                        # Look ahead after this gemstone match for carat
                        search_window_start = match.end()
                        search_window_end = matches[idx + 1].start() if idx + 1 < len(matches) else search_window_start + 30
                        search_window = text[search_window_start:search_window_end]
                        carat_match = carat_regex.search(search_window)
                        carat_va = carat_match.group(1).replace(",", ".") if carat_match else None
                        gem_stone_list.append({phrase: carat_va})
            elif region.upper() == "JP":
                full_gemstone_regex = re.compile(
                    rf'((?:\w+\s+){{0,2}})?({gemstone_pattern})',
                    re.IGNORECASE
                )

                carat_regex = re.compile(
                    r'[~≈]?\s*([\d]+(?:[.,]\d+)?)\s*(?:cts?|carats?|ct|カラット|克拉|캐럿)',
                    re.IGNORECASE
                )

                # Words to ignore before gemstone name
                ignore_words = [
                    'a', 'an', 'the',  # Articles
                    'with', 'in', 'on', 'and', 'or', 'et', 'avec', 'ou', 'con', 'e', 'o',
                    'と', 'または', '와', '과', '与', '및', '또は', '또는', '和', '或'
                ]

                gem_stone_list = []

                for match in full_gemstone_regex.finditer(description):
                    color_part = match.group(1) or ''
                    stone_base = match.group(2).strip()

                    # Remove ignored words from the start of color_part
                    color_words = color_part.strip().split()
                    filtered_color_words = [w for w in color_words if w.lower() not in ignore_words]
                    cleaned_color_part = ' '.join(filtered_color_words)

                    full_stone = f"{cleaned_color_part} {stone_base}".strip()

                    # Look ahead for carat value
                    post_text = description[match.end():]
                    carat_match = carat_regex.search(post_text)
                    carat_va = carat_match.group(1).replace(",", ".") if carat_match else None

                    # Clean unwanted prefixes
                    for junk_prefix in ['nd', 'ith', 't ', 'cm ', 'wg x ', 'x ', 'K18RG x K18WG x ', '1石 x ','42 cm ','K18RG x ','K18WG x ']:
                        if full_stone.startswith(junk_prefix):
                            full_stone = full_stone[len(junk_prefix):]

                    gem_stone_list.append({full_stone.strip(): carat_va})
            else:
                text_lower = description.lower()
                if region.upper() == "KR" or region.upper() == 'JP':
                    gemstone_names = set(stone)
                    # Combine into regex
                    gemstone_pattern = '|'.join(
                        rf'{re.escape(gem.lower())}' for gem in gemstone_names
                    )
                    # Multilingual connector words
                    connector_words = ['with', 'in', 'on', 'and', 'or', 'et', 'avec', 'ou', 'con', 'e', 'o',
                                       'と', 'または', '와', '과', '与', '및', '또는', '和', '或']
                    exclude_words_pattern = '|'.join(map(re.escape, connector_words))

                full_gemstone_regex = re.compile(
                    rf'(?:\b\d+\s+)?((?:(?!\b(?:{exclude_words_pattern})\b)[a-zA-Z]+\s+)*?)\b({gemstone_pattern})\b',
                    re.IGNORECASE
                )
                # Multilingual carat value
                carat_regex = re.compile(
                    r'[~≈]?\s*([\d]+(?:[.,]\d+)?)\s*(?:cts?|carats?|ct|カラット|克拉|캐럿)',
                    re.IGNORECASE
                )
                for match in full_gemstone_regex.finditer(text_lower.replace(",", ".")):
                    color_part = match.group(1).strip()
                    stone_base = match.group(2).strip()
                    full_stone = f"{color_part} {stone_base}".strip()
                    post_text = text_lower[match.end():]
                    split_limit = re.split(r'[,\)]|\b(?:' + exclude_words_pattern + r')\b', post_text, maxsplit=1)
                    local_window = split_limit[0]
                    carat_match = carat_regex.search(local_window)
                    carat_va = carat_match.group(1).replace(",", ".") if carat_match else None
                    prefixes = ['nd', 'ith', 't ', 'cm ', 'wg x ', 'x ', '1 ']
                    for prefix in prefixes:
                        if full_stone.startswith(prefix):
                            full_stone = full_stone[len(prefix):]

                    gem_stone_list.append({full_stone.strip(): carat_va})

            if gem_stone_list:
                gemstones = list({tuple(sorted(d.items())): d for d in gem_stone_list}.values())
                cleaned_gemstones = []
                for item in gemstones:
                    for name, value in item.items():
                        for color in materials_data_colour:
                            name = name.replace(color, '')
                        cleaned_gemstones.append({name: value})


                gem_dict = {list(d.keys())[0]: list(d.values())[0] for d in cleaned_gemstones}
                keys = list(gem_dict.keys())
                filtered_keys = []

                if keys:
                    for i, key in enumerate(keys):
                        keep = True
                        for j, other in enumerate(keys):
                            if key != other and key in other:
                                keep = False
                                break
                        if keep:
                            filtered_keys.append(key)

                    output = [{k: gem_dict[k]} for k in filtered_keys if k]
                    result['gemstone'] = output
                else:
                    result['gemstone'] = []
            else:
                result['gemstone'] = []


        except Exception as e:
            logger.error(f"Error parsing gemstone data: {e}", exc_info=True)
            result['gemstone'] = []

        data.update(result)
    except Exception as e:
        logging.error(f"Error parsing material data: {e} {data['product_url']}")


def parse_data(response, materials_data, region, link):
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

        if region.upper() == "CN":
            try:
                name = html_content.xpath('//h1[@class="component-product-info__title font-Bold"]/text()')
                if name:
                    name = crawl_obj.clean_text(name[0])
            except Exception as e:
                logging.error(f"Failed to extract product name: {e}")
                name = ''

            product_url = link

            product_code = html_content.xpath(
                '//div[@class="component-product-info__sku"]/text()'
            )[0].split(":")[-1].strip()

            try:
                price = html_content.xpath('//div[@class="component-product-info__price font-FuturaMedium"]/text()')[0]
            except Exception as e:
                logging.error(f"Failed to extract price: {e}")
                price = "N/A"


            try:
                description1 = html_content.xpath('//div[@class="component-product-info__short"]/text()')
                description1 = " ".join(description1)
            except Exception as e:
                logger.error(f"Error fetching description1: {e}", exc_info=True)
                description1 = ''

            try:
                description2 = html_content.xpath('//div[@class="component-product-info__desc layout-desktop-only"]/text()')
                description2 = " ".join(description2)
            except Exception as e:
                logger.error(f"Error fetching description2: {e}", exc_info=True)
                description2 = ''

            try:
                size = html_content.xpath('//li[contains(@class, "block-select__list-item")]/text()')
            except Exception as e:
                logger.error(f"Error fetching size: {e}", exc_info=True)
                size = []

            try:
                category = html_content.xpath('//meta[@data-hid="keywords"]/@content')
                if category:
                    category = category[0].split(",")[-1]
            except Exception as e:
                logger.error(f"Error fetching Category: {e}", exc_info=True)
                category = 'Other'

            try:
                temp_description = html_content.xpath('//script[contains(text(), "window.__NUXT__") ]/text()')
                if temp_description:
                    image_text = temp_description[0].split('",alt:d,position:1}')[0].split('defaultImage:"')[-1].split('",images:')[0]
                    image = codecs.decode(image_text, 'unicode_escape')
                else:
                    image = ''
            except Exception as e:
                logger.error(f"Error fetching image: {e}", exc_info=True)
                image = None

            languages = ['en', 'fr', 'ja', 'ko', 'zh','us','uk','tw','sg','kr','jp','hk','fr','cn','ch','ae','au']
            materials_data_metals = []
            materials_data_stones = []
            materials_data_colour = []

            for lang in languages:
                materials_data_colour.extend(materials_data['colors'].get(lang, []))
                materials_data_metals.extend(materials_data['metals'].get(lang, []))
                materials_data_stones.extend(materials_data['gemstones'].get(lang, []))

            materials_data_colour = materials_data_colour
            metals = materials_data_metals

            try:
                material = re.findall(
                    r'(?i)(\d+k[\u4e00-\u9fa5\s]*(?:gold|玫瑰金|白金|黄金|金|골드|ゴールド|or))',
                    description1.lower()
                )

                if not material:
                    material = re.findall(
                        r'(?i)(\d+k[\u4e00-\u9fa5\s]*(?:gold|玫瑰金|白金|黄金|金|골드|ゴールド|or))',
                        description2.lower()
                    )

                if not material:
                    material = [i for i in metals if i.lower() in crawl_obj.clean_text(description1.lower())]

                if not material:
                    material = [i for i in metals if i.lower() in crawl_obj.clean_text(description2.lower())]

                material = [crawl_obj.clean_text(i) for i in material]

                material = list(set(material))

                if material:
                    colour = list(set([colour for colour in materials_data_colour for i in material if
                                       colour.lower() in i.lower()]))

                    filtered_colour = list()
                    for m in colour:
                        if not any((m != other and m in other) for other in colour):
                            filtered_colour.append(m)

                else:
                    filtered_colour = list()
                    material = list()

                filtered_material = list()
                for m in material:
                    if not any((m != other and m in other) for other in material):
                        filtered_material.append(m)
                material = list(set(filtered_material))

                if not filtered_colour:
                    material = list(
                        set([i for i in materials_data_metals if i.lower() in crawl_obj.clean_text(description1.lower())]))
                    if not material:
                        material = list(
                            set([i for i in materials_data_metals if i.lower() in crawl_obj.clean_text(description2.lower())]))
                    filtered_material = list()
                    for m in material:
                        if not any((m != other and m in other) for other in material):
                            filtered_material.append(m)
                    material = list(set(filtered_material))

                    colour = list(set([colour for colour in materials_data_colour for i in material if
                                       colour.lower() in i.lower()]))

                    filtered_colour = list()
                    for m in colour:
                        if not any((m != other and m in other) for other in colour):
                            filtered_colour.append(m)

                if not category:
                    category_list = ['项链',
                                     '袖扣',
                                     '手链',
                                     '耳环',
                                     '戒指']
                    category = [c for c in category_list if c in name]
                    if category:
                        category = category[0]
                    else:
                        category = '其他'

                if not material:
                    temp_list = ["白色18K金", "玫瑰色18K金"]
                    for m in temp_list:
                        if m in str(temp_description):
                            material.append(m)

                    filtered_material = list()
                    for m in material:
                        if not any((m != other and m in other) for other in material):
                            filtered_material.append(m)
                    material = list(set(filtered_material))

                    colour = list(set([colour for colour in materials_data_colour for i in material if
                                       colour.lower() in i.lower()]))
                    filtered_colour = list()
                    for m in colour:
                        if not any((m != other and m in other) for other in colour):
                            filtered_colour.append(m)
            except Exception as e:
                logger.error(f"Error fetching material and colour: {e}", exc_info=True)
                material = []
                filtered_colour = []

            data = {
                'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                'brand': 'POMELLATO',
                'category': 'JEWELRY',
                'country': region.upper(),
                'language': 'zh',
                'product_url': product_url,
                'product_name': crawl_obj.clean_text(name),
                'product_code': product_code,
                'price': round(float(re.sub(r"[^\d.]", '', price))) if price else 'N/A',
                'currency': 'CNY' if price != 'N/A' else "N/A",
                'subcategory': category,
                'product_image_url': image,
                'product_description_1': crawl_obj.clean_text(description1),
                'product_description_2': crawl_obj.clean_text(description2.replace(',short_','')),
                'product_description_3': '',
                'color': filtered_colour,
                'material': material,
                'size': size if size else [],

            }

        else:
            try:
                structured_data = html_content.xpath(
                    '//script[contains(text(), "Product") and contains(text(), "@type")]/text()'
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

                category_list = category_data.get('itemListElement',[])

                if len(category_list)>2:
                    category = [c["name"] for c in category_list if c["position"] == 3]
                else:
                    category = "Other"
            except Exception as e:
                logging.error(f"Failed to extract or parse category JSON: {e}")
                category = "Other"

            try:
                name = structured_data.get('name', '')
            except Exception as e:
                logging.error(f"Failed to extract name: {e}")
                name = ''

            product_url = link

            try:
                price = structured_data.get('offers', [{}])[0][0].get('price') if isinstance(
                    structured_data.get('offers', [{}])[0], list) else structured_data.get('offers', [{}])[0].get(
                    'price')
                price = round(float(re.sub(r"[^\d.]", '', price))) if price else None
                if price == 0:
                    price = 'N/A'
            except Exception as e:
                logger.error(f"Error fetching price: {e}", exc_info=True)
                price = "N/A"

            try:
                image = structured_data.get('image', [])[0] if structured_data.get('image', []) else ''
                image = urljoin("https://www.pomellato.com/",image) if image else ""
            except Exception as e:
                logger.error(f"Error fetching image: {e}", exc_info=True)
                image = ''

            try:
                description1 = structured_data['description']
            except:
                description1 = ''
            if not description1:
                description1 = " ".join(html_content.xpath('//p[contains(@class,"cl-black fs-medium-small")][2]'))

            demo_json = html_content.xpath('//script[contains(text(),"window.__INITIAL_STATE__")]/text()')
            demo_json = demo_json[0]

            try:
                des2 = demo_json.split("description:")[1].split(",short_description")[0].replace('"', '')
                if 'null' in des2:
                    demo_json = html_content.xpath('//script[contains(text(),"window.__INITIAL_STATE__")]/text()')
                    des2 = demo_json[0].split(f'{name}",description:')[1].split(",")[0].strip('"')
                description2 = crawl_obj.clean_text(des2)
            except:
                description2 = ''

            try:
                des3 = demo_json.split("material_description:")[1].split("product_assets")[0].strip(',')
                des3 = demjson3.decode(des3)
                des3_list = list()
                for i in des3:
                    temp_des3_list = list()
                    temp_des3_list.append(i['name'].capitalize())
                    temp_des3_list.append(i['description'].capitalize())
                    joint_des3 = " : ".join(temp_des3_list)
                    des3_list.append(joint_des3)
                des3 = ",".join(des3_list)
                description3 = crawl_obj.clean_text(des3)
            except:
                description3 = None



            offers = structured_data.get('offers', [{}])[0] if isinstance(structured_data.get('offers', [{}])[0], list) else None
            if offers:
                size = [offers[i].get('sku').split("_")[-1] for i in range(len(offers))]
            else:
                size = None
            product_code = html_content.xpath(
                '//p[@class="mt35 cl-black fs-medium-small"]/text()'
            )[0].split(":")[-1].strip()

            languages = ['en', 'fr', 'ja', 'ko', 'zh','us','uk','tw','sg','kr','jp','hk','fr','cn','ch','ae','au']
            materials_data_metals = []
            materials_data_stones = []
            materials_data_colour = []

            for lang in languages:
                materials_data_colour.extend(materials_data['colors'].get(lang, []))
                materials_data_metals.extend(materials_data['metals'].get(lang, []))
                materials_data_stones.extend(materials_data['gemstones'].get(lang, []))

            metals = materials_data_metals


            try:
                material = re.findall(
                    r'(?i)(\d+k(?:[\u3000-\u303F\u3040-\u30FFa-zA-Z\s\-]*?)(?:gold|ゴールド))',
                    description1.lower()
                )

                if region.upper() == "KR":
                    material = re.findall(
                        r'(?i)(\d+k(?:[\u1100-\u11FF\u3130-\u318F\uAC00-\uD7AFa-zA-Z\s\-]*?)(?:gold|골드))',
                        description1.lower()
                    )
                if region.upper() == "FR":
                    material = re.findall(
                        r'(?i)(\d+\s?k(?:[\s\-a-zA-Zéèêçàâùïë]*?)?(?:gold|or|골드|ゴールド)|(?:or\s+(?:rose|blanc|jaune)[\sa-zéèêçàâùïë\-]*\d+\s?k))',
                        description1.lower().replace("’", '')
                    )

                if not material:
                    material = [i for i in metals if i.lower() in crawl_obj.clean_text(description1.lower())]

                material = [crawl_obj.clean_text(i) for i in material]

                material = list(set(material))

                if material:
                    colour = list(set([colour for colour in materials_data_colour for i in material if
                                       colour.lower() in i.lower()]))

                else:
                    colour = list()
                    material = list()

                filtered_material = list()
                for m in material:
                    if not any((m != other and m in other) for other in material):
                        filtered_material.append(m)
                material = list(set(filtered_material))
            except Exception as e:
                logger.error(f"Error parsing Material: {e}", exc_info=True)
                material = []
                colour = []


            lan_list = {
                'US': 'en'
                , 'UK': 'en'
                , 'HK': 'en'
                , 'CH': 'en'
                , 'FR': 'fr'
                , 'JP': 'ja'
                , 'KR': 'ko'
            }

            curr_list = {
                'US': 'USD'
                , 'UK': 'GBP'
                , 'HK': 'HKD'
                , 'CH': 'CHF'
                , 'FR': 'EUR'
                , 'JP': 'JPY'
                , 'KR': 'KRW'
            }

            data = {
                'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                'brand': 'POMELLATO',
                'category': 'JEWELRY',
                'country': region.upper(),
                'language': lan_list[region.upper()],
                'product_url': product_url,
                'product_name': name,
                'product_code': product_code,
                'price': price if price else "N/A",
                'currency': curr_list[region.upper()] if price != 'N/A' else 'N/A',
                'subcategory': category[0],
                'product_image_url': image,
                'product_description_1': crawl_obj.clean_text(description1),
                'product_description_2': description2.replace(',short_',''),
                'product_description_3': description3 if price else '',
                'color': colour,
                'material':material,
                'size': size if size else [],

            }
        # Parse materials and queue the result
        try:
            parse_material_data(html_content, data, crawl_obj.clean_text(description1), crawl_obj.clean_text(description2), materials_data,
                                region)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)

        if data['product_name'] != '':
            # Push to output queue
            data_queue.put(data)
            logger.info("Product data parsed and added to queue.")
            return product_code
    except Exception as e:
        logging.error(f"Error parsing data: {e} in {response.url}")


def fetch_product_data(link, token, cookies,headers,materials_data, region,platform):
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

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, token, cookies,headers,materials_data, args.region, args.platform), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)
