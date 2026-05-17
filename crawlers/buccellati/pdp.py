import datetime
import json
import concurrent.futures
import re
import sys
import urllib.parse
from queue import Queue

import dirtyjson
import os
import logging
import argparse
from dotenv import load_dotenv
from parsel import Selector
# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Buccellati.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Buccellati')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()


def filter_substring_stones(gemstone_list):
    filtered = []
    stones = [list(d.keys())[0] for d in gemstone_list]

    # Keep stones that are not substrings of any other stone in the list
    for i, stone_i in enumerate(stones):
        is_substring = False
        for j, stone_j in enumerate(stones):
            if i != j and stone_i in stone_j:
                is_substring = True
                break
        if not is_substring:
            filtered.append(gemstone_list[i])
    return filtered


def extract_subcategories(product_name, sub_category_list,region):

    product_name_lower = product_name.lower()  # Convert product name to lowercase

    # Sort subcategories by length (longer words first to avoid partial matches)
    sorted_categories = sorted(sub_category_list, key=len, reverse=True)

    # Find only exact word matches
    matched_categories = []
    for sub_category in sorted_categories:
        if region in "cn":
            if matched_categories:
                    break
        # print(sub_category)
        pattern = rf'\b{re.escape(sub_category.lower())}\b'
        if "kr".lower() in region.lower():
            pattern = rf'{re.escape(sub_category.lower())}'
        if "cn" in region:
            pattern = rf'{sub_category.lower()}'
        if "tw" in region:
            pattern = rf'{sub_category.lower()}'
        if "jp" in region:
            pattern = rf'{sub_category.lower()}'

        # Match as a whole word
        if re.search(pattern, product_name_lower):
            matched_categories.append(sub_category)

    return " , ".join(matched_categories) if matched_categories else "Other"

def filter_substring_color(gemstone_list):
    filtered = []
    stones = [d for d in gemstone_list]
    # Keep stones that are not substrings of any other stone in the list
    for i, stone_i in enumerate(stones):
        is_substring = False
        for j, stone_j in enumerate(stones):
            if i != j and stone_i in stone_j:
                is_substring = True
                break
        if not is_substring:
            filtered.append(gemstone_list[i])
    return filtered

    # return matched_categories if matched_categories else ["Other"]
def parse_material_data(html_content, description, data, materials_data, region, response):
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
    result = {
        "size": html_content.xpath("//span[contains(text(),'Size')]/../..//ul/li[position()>1]/@data-text").getall(),
        "material": "",
        "subcategory":"",
        "diamonds": "",
        "diamond_carats": "",
        "gemstone": "",
    }
    if region=='fr':
        color_region='fr'
    elif region=='ch':
        color_region='fr'
    elif region=='cn':
        color_region='cn'
    elif region=='tw':
        color_region='cn'
    elif region=='jp':
        color_region='jp'
    elif region=='kr':
        color_region='kr'
    else:
        color_region='en'
    try:
        size = response.text.split('"spConfig":')[1].split('"gallerySwitchStrategy')[0]
    except Exception as e:
        size = None
        result['size'] = []
    if size:
        json_loads = dirtyjson.loads(size)
        json_dumps = json.dumps(json_loads)
        size_json = json.loads(json_dumps)
        size_list = []
        for i in size_json['attributes']['378']['options']:
            size_list.append(i['label'])
        result['size'] = size_list
    else:
        result['size'] = []
    try:
        # Extract material data
        material_data = html_content.xpath(
            '//script[contains(text(), "Material") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "Matériau") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "材质") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "소재") and contains(text(), "ImageObject")]/text() |'
            '//td[contains(@class,"material_description")]//p/text()'
        ).getall()
        diamond_data = html_content.xpath(
            '//script[contains(text(), "Diamond") and contains(text(), "ImageObject")]/text() | '
            '//script[contains(text(), "Diamants") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "Diamanten") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "钻石") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "다이아몬드") and contains(text(), "ImageObject")]/text() |'
            '//tr[contains(@class,"gemstone_description")]//p/text() |'
            '//td[@data-th="Gemstone"]//p/text()'
        ).getall()

        # Parse material data
        met_list=list()
        if material_data:
            try:
                if ',' in ''.join(material_data):
                    material = ''.join(material_data).replace("\n", "").replace("  ", "").split(',')
                elif '，' in ''.join(material_data):
                    material = ''.join(material_data).replace("\n", "").replace("  ", "").split('，')
                elif '、' in ''.join(material_data):
                    material = ''.join(material_data).replace("\n", "").replace("  ", "").split('、')
                else:
                    material = ''.join(material_data).replace("\n", "").replace("  ", "").split(',')
                result["material"] = material
            except:
                pass

        else:
            mat_text = html_content.xpath("//span[@class='product attribute overview']//text()").get()
            for metal in materials_data["metals"][color_region]:
                if metal.lower() in (mat_text or "").lower():
                    material = metal.lower()
                    met_list.append(material)

            filtered_material = list()
            for m in met_list:
                if not any((m != other and m in other) for other in met_list):
                    filtered_material.append(m)
            result['material'] = list(set(filtered_material))

        if result['material']=='':
            result["material"] = []
        subcat = materials_data["subcategory"][color_region]
        subcat_ = extract_subcategories(data['product_name'], subcat,region)
        category_set = set()
        for i in subcat_.split(","):
            if not any(i.lower().strip() in existing.lower().strip() for existing in category_set):
                category_set.add(i.strip())
        sub_category_last = ' , '.join(category_set)
        result['subcategory'] = sub_category_last


        # Parse diamond data
        diamond_data_ = {}
        if diamond_data:
            try:
                diamond_data_ = json.loads(diamond_data[0])
            except (json.JSONDecodeError, IndexError):
                pass
        if not diamond_data:
            diamond_description = diamond_data_.get('description', '').lower() if diamond_data_ else ""
        else:
            diamond_description = "".join(diamond_data)

        diamond_list = ['diamond', 'diamant', 'diamanten', '钻石', '이아몬드', 'DIAMONDS','DIAMANTS','彩钻','ダイヤモンド','钻石','钻石','鑽']
        if any(word in diamond_description.lower() for word in diamond_list) or any(
                word in (description or "").lower() for word in diamond_list):
            result["diamonds"] = True

            patterns = [r"(\d*\.\d+)\s*carat", r"(\d*,\d+)\s*carat", r"(\d*,\d+)\s*ct", r"DIAMONDS\s+CT\.\s*([0-9\.]+)",
                        r'(\d{1,2},\d{1,2})\s*CT', r'(\d+\.\d+)\s*克拉', r'\d+\.\d+', r'(\d+\.\d+)\s*캐럿',
                        r"(\d+(\.\d+)?)(?=\s*克拉)",r"(\d+(\.\d+)?)(?=克拉)",r"(\d+(\.\d+)?)(?=克拉)"]
            for pattern in patterns:
                carats_match = re.search(pattern, diamond_description)
                if carats_match:
                    try:
                        carat = carats_match.group(1).replace(',', '.').rstrip('.')
                    except:
                        carat = carats_match.group(0).replace(',', '.').rstrip('.')
                    result["diamond_carats"] = [carat]
                    break
                else:
                    result['diamond_carats']=[]

        if any(word in data['product_name'] for word in diamond_list):
            result['diamonds'] = True

            patterns = [r"\b[A-Z]+\b\s+(\d{1,2},\d{1,2})" ,r"(\d*\.\d+)\s*carat", r"(\d*,\d+)\s*carat", r"(\d*,\d+)\s*ct", r"DIAMONDS\s+CT\.\s*([0-9\.]+)",r'(\d{1,2},\d{1,2})\s*CT',r'(\d+\.\d+)\s*克拉',r'\d+\.\d+',r'(\d+\.\d+)\s*캐럿'
                ,r"(\d+(\.\d+)?)(?=\s*克拉)",r"(\d+(\.\d+)?)(?=克拉)"]
            for pattern in patterns:
                carats_match = re.search(pattern, diamond_description)
                if carats_match:
                    try:
                        carat=carats_match.group(1).replace(',', '.').rstrip('.')
                    except:
                        carat = carats_match.group(0).replace(',', '.').rstrip('.')
                    result["diamond_carats"] = [carat]
                    break
                else:
                    result['diamond_carats'] = []

        if result['diamonds'] != True:
            result['diamonds'] = False
            result['diamond_carats']= []

        # Parse gemstones
        gemstone_list = []

        dim_varible=False
        try:
            gemstone_xpath = html_content.xpath('//td[@data-th="Gemstone"]//p//text()').get().replace("\n", "").strip()

            if not gemstone_xpath:
                gemstone_xpath = ''
            gemstones_found = []

            for stone in materials_data["gemstones"][color_region]:
                if stone.lower().replace("-", ' ') in (gemstone_xpath).lower().replace("-"," "):
                    patterns = [r'0\.0(?=克拉)',r"[^\s\d\.,\w]?\S*?([0-9]+\.[0-9]+)",r"\b[A-Z]+\b\s+(\d{1,2},\d{1,2})" ,r"(\d*\.\d+)\s*carat", r"(\d*,\d+)\s*carat", r"(\d*,\d+)\s*ct", r"CT\.\s(\d+\.\d+)",
                                r'CT\.\s*(\d+(\.\d+)?)',r'(\d{1,2},\d{1,2})\s*CT',r'(\d{1,2}\.\d{1,2})\s*克拉',r'\d+\.\d+',r'(\d+\.\d+)\s*カラット',r'(\d+\.\d+)\s*캐럿',
                                r"(\d+(\.\d+)?)(?=カラット)",r"(\d+(\.\d+)?)(?=\s*CT)",r"(\d+(\.\d+)?)(?=캐럿)",r"(\d+[\.,]\d+)(?=\s*CT)",r"\d+\.\d+",
                                r"(\d+(\.\d+)?)(?=캐럿)",r'(\d+,\d+)',r'CT:\s*([0-9]+(?:\.[0-9]+)?)',r'CT：\s*([0-9]+(?:\.[0-9]+)?)']
                    for pattern in patterns:
                        carats_match = re.search(pattern, gemstone_xpath)
                        if carats_match:
                            try:
                                cartes = carats_match.group(1).replace(',', '.')
                                break
                            except:
                                cartes = carats_match.group().replace(',', '.')
                                break
                        else:
                            cartes = None
                    gemstones_found.append({
                        f"{stone}": f"{cartes}"
                    })
                    try:
                        if result['diamond_carats']:
                            if result['diamond_carats'][0] == cartes:
                                dim_varible=True
                    except Exception as e:
                        pass



            grouped_stones = {}

            for gem in gemstones_found:
                for stone, value in gem.items():
                    # If this is the first time we see "stone," create an empty list.
                    if stone not in grouped_stones:
                        grouped_stones[stone.lower()] = []
                    # Only append if the value is not None.
                    if value is not None:
                        grouped_stones[stone.lower()].append(value)

            # Now build the final list of dicts:
            gemstones_found = []
            for stone, values in grouped_stones.items():
                if values:
                    # We saw at least one real value ⇒ join them with " | "
                    unique_values = sorted(set(values), reverse=True)
                    gemstones_found.append({stone: " | ".join(unique_values)})
                    # gemstones_found.append({stone: " | ".join(values)})
                else:
                    # We never saw a non‐None value ⇒ output None
                    gemstones_found.append({stone: None})

            # if len(gemstones_found) > 0:
            result["gemstone"] = gemstones_found if gemstones_found else []



            # Replace the result["gemstone"] list with filtered list
            result["gemstone"] = filter_substring_stones(result["gemstone"])
        except Exception as e:
            result["gemstone"]=[]

        try:
            if dim_varible==True:
                result['diamond_carats']=[]
        except Exception as e:
            pass

        # Parse colors
        color_list = set()
        col_text = html_content.xpath("//span[@class='product attribute overview']//text() | //div[@id='panel-description']/text()").getall()
        col_text=' '.join(col_text)
        if col_text:
            color_description = col_text + data['product_name']
        for color in materials_data["colors"][color_region]:
            if color.lower() in (''.join(result['material'])).lower():
                color_list.add(color)
        for color in materials_data["colors"][color_region]:
            if color.lower() in data['product_name'].lower() and color not in color_list:
                color_list.add(color)
        for color in materials_data['colors'][color_region]:
            if color.lower() in (col_text).lower():
                color_list.add(color)
        if color_list:
            color_list = list(color_list)
        else:
            color_list = list(color_list)

        result["color"] = color_list
        try:
            if result['color']==[]:
                for color in materials_data["colors"][color_region]:
                    if color.lower() in description.lower() and color not in color_list:
                        color_list.add(color)
        except:
            result["color"] = color_list

        # result["color"] = color_list

        color_ = filter_substring_color(list(color_list))
        result["color"] = list(color_)



        description_1 = html_content.xpath("//span[@class='product attribute overview']//text()").get()
        if not description_1:
            description_1 = ''
        description_1 = re.sub(r'\s+', ' ', description_1).strip()
        data["product_description_1"] = description_1
        description_2 = html_content.xpath("//div[@id='panel-description']/text()").get()
        description_2 = ''.join(description_2).replace("\n", "") if description_2 else ""
        description_2 = re.sub(r'\s+', ' ', description_2).strip()
        if not description_2:
            description_2 = ''
        data["product_description_2"] = description_2

        # Update the data dictionary
        data.update(result)

    except Exception as e:
        logger.error(f"product_details error {response.url} {e}")
        print(f"main error = {e}")


def parse_data(response, materials_data, region,api_url):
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
        res_s = Selector(response.text)
        language = res_s.xpath("//html/@lang").get()
        product_url = api_url
        product_name = res_s.xpath("//h1//text()").getall()
        product_name = ''.join(product_name).replace("\n", "").strip()
        product_name = re.sub(r'\s+', ' ', product_name).strip()
        product_code = res_s.xpath("//div[@class='product attribute sku']/div[@class='value']/text()").get()
        product_code = ''.join(product_code).replace("\n", "")
        product_code = re.sub(r'\s+', ' ', product_code).strip()
        price = res_s.xpath("//meta[@property='product:price:amount']/@content").get()

        if region == 'us':
            currency = 'USD'
        elif region == 'uk':
            currency = 'GBP'
        elif region == 'au':
            currency = 'AUD'
        elif region == 'sg':
            currency = 'SGD'
        elif region == 'hk':
            currency = 'HKD'
        elif region == 'ae':
            currency = 'AED'
        elif region == 'fr':
            currency = 'EUR'
        elif region == 'ch':
            currency = 'CHF'
        elif region == 'cn':
            currency = 'CNY'
        elif region == 'tw':
            currency = 'TWD'
        elif region == 'jp':
            currency = 'JPY'
        elif region == 'kr':
            currency = 'KRW'
        else:
            currency = ''
        product_image_url = res_s.xpath("//div[@class='product media']//@src").get()
        product_description_1 = res_s.xpath("//div[@id='panel-description']/text()").get()
        product_description_1 = ''.join(product_description_1).replace("\n", "").replace("  ","") if product_description_1 else ""

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'BUCCELLATI',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': language,
            'product_url': product_url,
            'product_name': product_name,
            'product_code': product_code,
            'price': price.strip(),
            'currency': currency.strip().replace(",", ""),
            'product_image_url': product_image_url,
            'product_description_1': product_description_1,
            'product_description_2': '',
            'product_description_3': ''
        }

        parse_material_data(res_s, data['product_description_1'], data, materials_data, region,response)
        data_queue.put(data)
        return product_code
    except Exception as e:
        logging.error(f"Unhandled error while parsing full product data: {e}", exc_info=True)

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
    api_url=link
    logger.info(f"Initiating Product Detail Page (PDP) crawler for '{platform}' in the '{region}' region")
    request_url = f"https://api.scrape.do/?token={token}&url={urllib.parse.quote(api_url)}"
    args = {
        "url": request_url,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies": cookies,
        "use_impersonate": True
    }
    response = crawl_obj.fetch_page(**args)
    if response:

        product_code = parse_data(response, materials_data, region,api_url)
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
