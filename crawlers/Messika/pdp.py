import sys
import os
import datetime
import json
import concurrent.futures
import re
from queue import Queue
import html
from json_repair import repair_json
import time
import argparse
from dotenv import load_dotenv
from parsel import Selector
from lxml import html as httmmll

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Messika.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Messika')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logger
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()


def parse_material_data(html_content, description,description2, data, materials_data, region,color,size):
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
        "size": "",
        "material": [],
        "diamonds": "",
        "diamond_carats": "",
        "gemstone": "",
        # "gemstone_2": ""
    }
    try:
        # Extract material data
        material_data = html_content.xpath(
            '//script[contains(text(), "Material") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "Matériau") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "材质") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "소재") and contains(text(), "ImageObject")]/text()'
        )
        diamond_data = html_content.xpath(
            '//script[contains(text(), "Diamond") and contains(text(), "ImageObject")]/text() | '
            '//script[contains(text(), "Diamants") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "Diamanten") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "钻石") and contains(text(), "ImageObject")]/text() |'
            '//script[contains(text(), "다이아몬드") and contains(text(), "ImageObject")]/text()'
        )

        # Parse material data
        product_name = data.get('product_name')
        result["material"] = []

        if product_name:
            # Fallback: Try to detect from metal names in description or product name
            text_to_check = f"{description or ''} {product_name}".lower()
            for metal in materials_data["metals"][region]:
                if metal.lower() in text_to_check:
                    result["material"] = [metal.lower()]
                    break


        diamond_data_ = {}
        if diamond_data:
            try:
                diamond_data_ = json.loads(diamond_data[0])
            except (json.JSONDecodeError, IndexError):
                logger.warning("Failed to parse diamond data as JSON.")
        desc1 = (description or "").lower()
        desc2 = (description2 or "").lower()

        # Diamond words list
        diamond_words = ['diamond', 'diamant', 'diamanten', '钻石','ダイヤモンド','다이아몬드']

        # First check in description
        if any(word in desc1 for word in diamond_words):
            result["diamonds"] = "True"
        # If not found in description, then check description2
        elif any(word in desc2 for word in diamond_words):
            result["diamonds"] = "True"
        # If not found in both
        else:
            result["diamonds"] = "False"

        texts = [desc1, desc2]  # include any number of descriptions
        carat_values = []

        # Carat and diamond keywords
        carat_keywords = ['克拉', 'carat', 'ct', 'カラット', 'キャラット']
        diamond_keywords = ['钻石', 'diamond', 'ダイヤモンド']

        # Regex pattern to find things like "0.06克拉", "0.25 carat", etc.
        carat_pattern = re.compile(r'(\d+\.?\d*)\s*(' + '|'.join(carat_keywords) + ')')

        for text in texts:
            for match in carat_pattern.finditer(text):
                carat_value = match.group(1)
                start_idx = match.start()

                # Look behind the carat match by up to 20 characters
                context_before = text[max(0, start_idx - 20):start_idx]

                # If any diamond keyword is nearby, accept it
                if any(dk in context_before for dk in diamond_keywords):
                    carat_values.append(carat_value)

        # Remove duplicates and sort numerically
        unique_carats = sorted(set(carat_values), key=lambda x: float(x))
        result["diamond_carats"] = unique_carats

        desc1 = (description or "").lower()
        desc2 = (description2 or "").lower()
        combined_desc = desc1 + "\n" + desc2  # split by lines

        gemstones_found = []
        added_stones = set()

        # Go line-by-line for better match
        for line in combined_desc.split("\n"):
            for stone in materials_data["stones"][region]:
                stone_clean = stone.lower().replace("-", " ")
                if stone_clean in line and stone_clean not in added_stones:
                    # Regex: look for stone + number + (ct|carat) in the same line
                    pattern = rf"{stone_clean}[^\.0-9a-zA-Z]{{0,5}}(\d+\.?\d*)\s*(ct|carat)?"
                    match = re.search(pattern, line)

                    if match:
                        carat_value = match.group(1)
                        gemstones_found.append({stone: carat_value})
                    else:
                        gemstones_found.append({stone: None})

                    added_stones.add(stone_clean)
        # Save to result
        result["gemstone"] = gemstones_found
        result["color"] = color
        result["size"] = size

        # Update the data dictionary
        data.update(result)

    except Exception as e:
        logger.error(f"Error parsing material data: {e}")


def parse_data(response,response2,link, materials_data, region):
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
        html_content = httmmll.fromstring(response.text)
        structured_data = html_content.xpath(
            '//script[contains(text(), "Product") and contains(text(), "@type")]/text()')
        structured_data = json.loads(structured_data[0]) if structured_data else {}
        description_ = structured_data[0]["description"]["html"]
        description = re.sub(r'<[^>]*>', '', description_)

        response_ = Selector(response2.text)
        html_content2 = response_.xpath('//*[contains(text(),"application/ld+json")]/text()').get()
        try:
            json_string = repair_json(html_content2)
            json_data = json.loads(json_string)
            jdata = None
            for jd in json_data:
                if type(jd) == str and 'application/ld+json' in jd:
                    good_json_string = repair_json(jd)
                    jdata = json.loads(good_json_string)
                    break
            if jdata:
                # print("Parsed JSON:", jdata)
                name1 = jdata[1][3]['children'][1][3]['product']['name'].replace('\\u0026','&')
                title1 = jdata[1][3]['children'][1][3]['product']['title']
                name = name1+" "+title1
                price = jdata[1][3]['children'][1][3]['product']['price_range']['minimum_price']['regular_price']['value']
                currency = jdata[1][3]['children'][1][3]['product']['price_range']['minimum_price']['regular_price']['currency']

                try:

                    # Step 1: Extract and decode unicode-escaped text (only once)
                    description2_with_junk = jdata[1][3]['children'][1][3]['product']['details_du_produit'].encode().decode("unicode_escape")

                    # Step 2: Decode HTML entities (&amp;, &nbsp;, etc.)
                    decoded_html = html.unescape(description2_with_junk)

                    # Step 3: Replace <br> tags with newlines for better formatting
                    decoded_html = decoded_html.replace("<br />", "\n").replace("<br/>", "\n").replace("<br>", "\n")

                    # Step 4: Remove all remaining HTML tags
                    description2 = re.sub(r'<[^>]+>', '', decoded_html)

                    # Step 5: Clean junk encoding characters (like Ã\x82Â\xa0)
                    description2 = description2.encode("latin1", errors="ignore").decode("utf-8", errors="ignore")

                    # Optional: Strip leading/trailing whitespace
                    description2 = description2.strip()
                    description2 = re.sub(r'\s+', ' ', description2)

                    if description2 =='$6b' or description2 ==' ':
                        try:
                            description2 = "".join(response_.xpath("//*[contains(., 'Item details')]/following-sibling::div[@class='content']//text()[normalize-space()]").getall()).replace("\xa0", "").strip()
                        except:
                            description2 =" "

                except Exception as e:
                    print(e)
                    description2 = ''

                try:
                    color_list=[]
                    color = jdata[1][3]['children'][1][3]['product']['product_link_options']
                    for each_color in color:
                        color_type = each_color['label']
                        color_list.append(color_type)
                except:
                    color_list =""

                try:
                    size_list=[]
                    all_size = jdata[1][3]['children'][1][3]['product']['configurable_options'][0]['values']
                    for each_size in all_size:
                        one_size = each_size['label']
                        size_list.append(one_size)
                except:
                    size_list= size_list

                try:
                    product_code = jdata[1][3]['children'][1][3]['product']['product_link_options'][0]['product']['sku']
                except:
                    product_code = jdata[1][3]['children'][1][3]['product']['sku']

                try:
                    sub_category=jdata[1][3]['children'][1][3]['product']['type_extended']['label']
                except:
                    sub_category =""
                try:
                    image = jdata[1][3]['children'][1][3]['product']['media_gallery'][0]['messika_product_large']
                except:
                    image =""

                try:
                    if region != 'cn':
                        language =" "
                        match_url =jdata[1][3]['children'][1][3]['product']['alternates']
                        for url_ in match_url:
                            urls = url_['url']
                            if urls == link:
                                language = url_['language_code']
                                if "-" in language:
                                    language = language.split('-')[0]
                                break
                    else:
                        language ="zh"

                except:
                    language = ""
        except (IndexError, json.JSONDecodeError) as e:
            print(link)
            print("Failed to extract/parse JSON:", e)

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'Messika',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': language,
            'product_url':link ,
            'product_name': name,
            'product_code': product_code.split('-')[0] ,
            'price': price,
            'currency': currency,
            'subcategory': sub_category,
            'product_image_url': image,
            'size':size_list,
            'product_description_1': description,
            'product_description_2': description2,
            'product_description_3': ''
        }

        parse_material_data(html_content, data['product_description_1'],description2, data, materials_data, region,color_list,size_list)
        data_queue.put(data)
        return product_code
    except Exception as e:
        logger.error(f"Error parsing data: {e}")


def fetch_product_data(link, token, cookies, materials_data, region, platform):
    """
    Fetches product data from the given URL using an external scraping API with exponential backoff retry.

    Args:
        link (str): Product page URL to fetch.
        token (str): API token (currently unused).
        cookies (dict): Session cookies for request.
        materials_data (dict): Container for material info extracted from parsing.
        region (str): Region identifier (used in saving and hashing).
        platform (str): Platform name used for directory saving.

    Raises:
        Exception: If all retry attempts fail.
    """

    max_retries = 5
    retry_delay = 1  # seconds

    for attempt in range(max_retries):
        try:
            # First request without impersonation (e.g., for header hints, etc.)
            response_fallback = crawl_obj.fetch_page(
                url=link,
                method="GET",
                use_impersonate=False
            )

            # Main request with impersonation
            response = crawl_obj.fetch_page(
                url=link,
                headers=headers,
                method="GET",
                cookies=cookies,
                use_impersonate=True
            )

            logger.info(f"Attempt {attempt + 1}: Status Code: {response.status_code}")

            if response.status_code != 200:
                raise Exception(f"HTTP Error: Status Code {response.status_code}")

            # Parse and save
            product_code = parse_data(response, response_fallback, link, materials_data, region)
            page_hash = f"{region}_{product_code}"
            crawl_obj.pagesave(response, platform, region, page_hash, "pdp")

            break  # Successful execution, break the retry loop

        except Exception as e:
            logger.error(f"Attempt {attempt + 1} failed for {link}: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
                retry_delay *= 2  # Exponential backoff
            else:
                logger.error(f"All {max_retries} attempts failed for {link}. Giving up.")



if __name__ == '__main__':

    # Validate input files
    links_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    cookies, headers = crawl_obj.load_cookies_headers(args.platform, args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logger.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, token, cookies, materials_data, args.region,args.platform), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform, args.region, data_list)

