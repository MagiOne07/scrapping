from curl_cffi import requests
import datetime
import json
import concurrent.futures
import re
from queue import Queue
import hashlib
from lxml import html
import os, sys
import argparse
from dotenv import load_dotenv
import logging


# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Piaget.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Piaget')")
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
    Parses material-related data from a given HTML content and description, extracting details such as material,
    gemstones, diamonds, and diamond carats using specified materials data.

    Parameters:
        html_content (str): The HTML content of the item. Not utilized in the function logic.
        description (str): A string containing the item description from which the material
                           and gemstone data will be parsed.
        data (dict): A dictionary to be updated with the parsed material data.
        materials_data (dict): A dictionary containing reference materials data, including keys:
            - metals (list of str): List of metals to match in the description.
            - stones (list of str): List of gemstones to identify in the description.

    Returns:
        None: Updates the input `data` dictionary in place with the parsed material and gemstone details.

    Notes:
        The function matches metals using regex to capture specific patterns or general names. It also searches
        for known diamonds and gemstones, and handles cases for multiple gemstones. Diamond carat information is
        extracted using a specific numerical pattern.
    """
    result = {
        "material": [],
        "color": [],
        "diamonds": "",
        "diamond_carats": "",
        "gemstone": []
    }

    # Extract material (metal) from the description
    for metal in materials_data["metals"]:
        metal_pattern = re.compile(rf'(\d+K\s*{re.escape(metal)}|\d+K[ァ-ンー一-龥]+)', re.IGNORECASE)

        
        match = metal_pattern.search(description)
        if match:
            result["material"] = [match.group(0)]  # Use the full matched string (e.g., "18K Rose Gold")
            break
        elif metal.lower() in description.lower():
            result["material"] = [metal]  # Fallback to just the metal name if no prefix is found
            break

    # Extract gemstones from the description
    gemstones_found = []

    if region == 'jp':

        description = re.sub(r'\d+個', '', description)

        # Extract words (including Japanese characters)
        for stone in materials_data["gemstones"][f"{region}"]:
            if stone in description:
                gemstones_found.append(stone)
                
        for gem in gemstones_found:
            unit_pattern = r"(?:カラット|cts?)"
            carat_regex = rf"{re.escape(gem)}.*?[（\(]\s*約\s*([\d\.]+)\s*{unit_pattern}\s*[）\)]"
            
            carat_matches = re.findall(carat_regex, description)

            if carat_matches:
                # 重複を除いて数値順にソート
                unique = sorted(set(carat_matches), key=float)
                result["gemstone"].append({ gem: " | ".join(unique) })
            else:
                # カラットが見つからなかった場合は None を入れる
                result["gemstone"].append({ gem: None })
                
    elif region == 'kr':
        
        description = re.sub(r'\d+개의', '', description)

        for stone in materials_data["gemstones"][f"{region}"]:
            if stone in description:
                gemstones_found.append(stone)
                
        for gem in gemstones_found:
            carat_matches = re.findall(
                rf"{re.escape(gem)}.*?[（\(]\s*약\s*([\d\.]+)\s*캐럿\s*[）\)]",
                description
            )
            if carat_matches:
                unique = sorted(set(carat_matches), key=float)
                result["gemstone"].append({ gem: " | ".join(unique) })
            else:
                result["gemstone"].append({ gem: None })
                
                
    elif region == 'tw':
        
        # description = re.sub(r'\d+颗', '', description)
        description = re.sub(r'\d+[颗顆]', '', description)
        
        # for stone in materials_data["stones"]:
        for stone in materials_data["gemstones"][f"{region}"]:
            if stone in description:
                gemstones_found.append(stone)
                
        for gem in gemstones_found:
            carat_matches = re.findall(
                rf"{re.escape(gem)}.*?[（(]\s*[约約]\s*([\d\.]+)\s*克拉\s*[）)]",
                description
            )
            if carat_matches:
                unique = sorted(set(carat_matches), key=float)
                result["gemstone"].append({gem: " | ".join(unique)})
            else:
                result["gemstone"].append({gem: None})
                
    elif region == 'cn':
        # Simplified Chinese branch
        # Remove simplified counts “颗”
        description = re.sub(r'\d+颗', '', description)

        # Match only simplified stone names
        # for stone in materials_data["stones"]:
        for stone in materials_data["gemstones"][f"{region}"]:
            if stone in description:
                gemstones_found.append(stone)

        # Extract “约X克拉” using simplified characters
        for gem in gemstones_found:
            pat = (
                rf"{re.escape(gem)}.*?[（(]\s*约\s*([\d\.]+)\s*克拉\s*[）)]"
            )
            carat_matches = re.findall(pat, description)
            if carat_matches:
                unique = sorted(set(carat_matches), key=float)
                result["gemstone"].append({ gem: " | ".join(unique) })
            else:
                result["gemstone"].append({ gem: None })


    else:
        # Normal case for non-Japanese text (split by spaces)
        # for stone in materials_data["stones"]:
        for stone in materials_data["gemstones"][f"{region}"]:
            pat = rf"\b{re.escape(stone)}s?\b"
            if re.search(pat, description, flags=re.IGNORECASE):
                gemstones_found.append(stone)

        # Extract carats for each gemstone
        for gem in gemstones_found:
            carat_matches = re.findall(rf"{gem}.*?\(?approx\.?\s*(\d+\.\d+)\s*ct\)?", description, re.IGNORECASE)
            if carat_matches:
                unique_carats = sorted(set(carat_matches), key=float)  # Remove duplicates and sort
                result["gemstone"].append({gem: " | ".join(str(carat) for carat in unique_carats)})
            else:
                result["gemstone"].append({gem: None})

        # Extract diamonds
    diamond_list = ['diamond', 'ダイヤモンド', '다이아몬드', '美鑽', 'diamin_ist','美钻','钻石','鑽石']
    if any(word in (description or "").lower() for word in diamond_list):
        result["diamonds"] = True
    else:
        result["diamonds"] = False


    # diamond_pattern = r'(' + '|'.join(diamond_list) + r').*?\(approx\.\s*(\d+\.\d+)\s*ct\)'
    if region == 'jp':
        diamond_pattern = re.compile(
            r'(?:ダイヤモンド'
            r'|ブリリアントカットダイヤモンド'
            r'|ラウンドブリリアントカットダイヤモンド)'
            r'\s*'
            r'\d*'
            r'\s*'
            r'(?:'
            r'[（(]\s*'
                r'(?:計\s*)?'
                r'(?:約\s*)?'
                r'([\d\.]+)\s*'
                r'(?:カラット|ct)\s*'
            r'[）)]'
            r'|'
            r'(?:計\s*)?'
            r'(?:約\s*)?'
            r'([\d\.]+)\s*'
            r'(?:カラット|ct)'
            r')'
    )

    elif region == 'kr':
       diamond_pattern = (
            r'다이아몬드'  # the word “다이아몬드”
            r'(?:\d*개의?)?'  # optional “46개의” etc., non-capturing
            r'\s*\(\s*약\s*'  # “(약 ”
            r'([\d.]+)'  # capture the number
            r'\s*캐럿\s*\)'  # “캐럿)”
        )    
        
    elif region == 'tw':
        diamond_pattern = (
            r'(?:明亮形切割圓形美鑽|圓形美鑽|美鑽)'  # any 美鑽 phrase
            r'\d*顆?'                               # optional count
            r'（?'                                  # full-width ‘(’
            r'(?:計)?(?:約|約重)?\s*'               # optional “計”, “約” or “約重”
            r'([\d.]+)\s*'                          # capture carat value
            r'克拉'                                 # “克拉”
            r'）?'                                  # full-width ‘)’
        )
        
    elif region == 'cn':
        diamond_pattern = (
            r'(?:明亮(?:式)?切割圆形美钻|圆形美钻|美钻|钻石)'
            r'\d*颗?'
            r'[（(]?'
            r'(?:约重|约)?\s*'
            r'([\d\.]+)\s*克拉'
            r'[）)]?'
        )

    else:
        diamond_list = ["diamond","diamonds"]
        diamond_pattern = re.compile(
            r'(?:' + r'|'.join(diamond_list) + r')'        # match “diamond” or “diamonds”
            + r'.*?\(approx\.\s*'                         # then “(approx.” plus any spaces
            + r'([\d]+(?:\.\s*[\d]+)?)\s*'                 # capture “0.13” or “0. 13”
            + r'cts?\.?\)',                                # match “ct)” or “ct.)”
            re.IGNORECASE
        )


    # Extract diamond carats

    carats_match = re.findall(diamond_pattern, description)
    if carats_match:
            if region == 'jp':
                carats = [g1 or g2 for (g1, g2) in carats_match]
                result["diamond_carats"] = carats
            else:
                result["diamond_carats"] = [carat for carat in carats_match]  # Clean formatting
    else:
        result["diamond_carats"] = []

    # Update the data dictionary with extracted material info
    data.update(result)


def parse_data(response, materials_data, region):
    """
    Parses data from a given HTML response and extracts product details.

    This function processes the HTML content in the given response to extract
    structured product information, such as name, description, price, image URL,
    and other attributes. The data is formatted into a dictionary and queued for
    further processing. Data includes additional details like material information,
    which is extracted and parsed with separate logic.

    Raises:
        Various Exceptions: Logs any error that occurs while parsing or processing.

    Args:
        response (requests.Response): The HTTP response object containing the HTML
            content of the web page to parse.
        materials_data (dict): A container to hold parsed material-specific
            information for further processing.
        region (str): A string indicating the geographical region or country where
            the product belongs.

    """
    
    try:
        html_content = html.fromstring(response.text)
        
        if region == 'cn':   
            raw = html_content.xpath(
                '//script[@data-cy="structured-data"]/text()')
            if raw:
                # strip off any leading/trailing whitespace/newlines
                clean = raw[0].strip()
                structured_data = json.loads(clean)
            else:
                structured_data = {}
        else:
            # raw2 = html_content.xpath(
            #     '//script[@data-cy="structured-data" and contains(text(), \'"@type":"Product"\')]/text()')
            raw2 = html_content.xpath(
                '//script[@data-cy="structured-data"]/text()')
            structured_data = json.loads(raw2[0]) if raw2 else {}

        desc_2 = html_content.xpath(
            '//div[@class="technical-details__content"]/div[@class="technical-details__content-section"]/p/text()')

        size_list=[]
        size = html_content.xpath('//select[@data-cy="product-size-select-desktop"]/option[position()>1]/text()')
        if size:
            size_list.extend(size)

        cleaned_sizes = [word.replace('- CONTACT US', '').replace('- 联系我们','').replace('- お問い合わせ','').replace('- 문의하기','') for word in size_list if word.strip()]


        sub_category = html_content.xpath(
            '//dt[contains(text(), "Product type")]/following-sibling::dd[1]/text() |'
            '//dt[contains(text(), "製品タイプ")]/following-sibling::dd[1]/text() |'
            '//dt[contains(text(), "제품 타입")]/following-sibling::dd[1]/text() |'
            '//dt[contains(text(), "作品类型")]/following-sibling::dd[1]/text() |'
            '//dt[contains(text(), "產品類型")]/following-sibling::dd[1]/text()'
        )
        
        
        
        if region == 'cn':
            language = 'zh'
        elif region == 'jp':
            language = 'jp'
        elif region == 'tw':
            language = 'zh'
        else:
            language = 'en'


        product_url = structured_data.get('offers', {}).get('url', '')
        image_url = structured_data.get('image', '')
        description_1 = structured_data.get('description', '')
        product_name_raw = structured_data.get('name', '')
        sku2 = structured_data.get('sku', '')
        
        price = structured_data.get('offers', {}).get('price', '') or 'N/A'
        currency = structured_data.get('offers', {}).get('priceCurrency', '')
        
        if price == 'N/A':
            currency = 'N/A'
        
        if region == 'cn':
            if sku2 == 'G36U6700':
                product_name_raw = 'Piaget伯爵Rose系列手链'
        
        
        if region == 'sg' or region == 'kr' or region == 'au' or region == 'ch' or region == 'ae' or region == 'fr' or region == 'cn' or region == 'us' or region == 'uk' or region == 'hk' or region == 'jp' or region == 'tw':
            product_name = ''
            name_list = html_content.xpath('//h1[contains(@class,"product-banner__title")]/text()')

            if name_list:
                product_name = name_list[0].strip()
            if product_name == '':
                # Fallback #1: Open Graph
                og_title = html_content.xpath('//meta[@property="og:title"]/@content')
                if og_title:
                    product_name = og_title[0].strip()
                else:
                    # Fallback #2: <title>
                    title_tag = html_content.xpath('//title/text()')
                    product_name = title_tag[0].strip() if title_tag else ''

            description = html_content.xpath('//p[@class="product-banner__description"]/text()')
            product_description_1 = description[0].strip() if description else ''
            # product_description_1 = ''.join(product_description_1)
            
            if product_description_1 == '':
                desc = html_content.xpath("//meta[@property='og:description']/@content")
                product_description_1 = desc[0].strip() if desc else ''
                product_description_1 = ''.join(product_description_1)
                
            desc_2 = ''
            image = html_content.xpath('//button/picture/img/@src')
            image2 = image[0] if image else 'N/A'
            if image2 !='N/A':
                image = ''.join(image2)
            else:
                image3 = html_content.xpath("//div[@class='slider__body']//img/@src")
                image = image3[0]
            
            try:
                price = structured_data.get('offers', {}).get('price', '') or 'N/A'
            except:
                price = 'N/A'
            
            if price == 'N/A':
                currency='N/A'
            else:
                if region == 'sg':
                    currency = 'SGD'
                elif region == 'au':
                    currency = 'AUD'
                elif region == 'ch':
                    currency = 'CHF'
                elif region == 'ae':
                    currency = 'AED'
                elif region == 'uk':
                    currency = 'GBP'
                elif region == 'us':
                    currency = 'USD'
                elif region == 'fr':
                    currency = 'EUR'
                elif region == 'hk':
                    currency = 'HKD'
                elif region == 'jp':
                    currency = 'JPY'
                elif region == 'kr':
                    currency = 'KRW'
                elif region == 'tw':
                    currency = 'TWD'
                elif region == 'cn':
                    currency = 'RMB'
                else:
                    currency = 'N/A'

            if region == 'jp':
                language = 'ja'
            elif region in ['tw','cn']:
                language = 'zh'
            elif region == 'kr':
                language = 'ko'
            else:
                language = 'en'
            

            product_url = html_content.xpath('//link[@rel="canonical"]/@href')
            product_url3 = product_url[0] if product_url else ''
            product_url2 = ''.join(product_url3)
            
            sku_raw = product_url2.split('-')
            sku = sku_raw[-1]
            sku=sku.upper()

            if region == 'cn':
                if sku == 'G36U6700':
                    product_name_raw = 'Piaget伯爵Rose系列手链'
            
            data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'PIAGET',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': language,
            'product_url': product_url2,
            'product_name': product_name,
            'product_code': sku,
            'price': price,
            'currency': currency,
            'subcategory': crawl_obj.clean_text(sub_category[0]) if sub_category else '',
            'product_image_url': image,
            'product_description_1': crawl_obj.clean_text(product_description_1),
            'product_description_2': crawl_obj.clean_text(desc_2[0]) if desc_2 else '',
            'product_description_3': '',
            'size': crawl_obj.clean_text(cleaned_sizes)
        }

        else:
            data = {
                'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                'brand': 'PIAGET',
                'category': 'JEWELRY',
                'country': region.upper(),
                'language': language,
                'product_url': product_url,
                'product_name': product_name_raw,
                'product_code': sku2,
                'price': price,
                'currency': currency,
                'subcategory': crawl_obj.clean_text(sub_category[0]) if sub_category else '',
                'product_image_url': image_url,
                'product_description_1': crawl_obj.clean_text(description_1),
                'product_description_2': crawl_obj.clean_text(desc_2[0]) if desc_2 else '',
                'product_description_3': '',
                'size': crawl_obj.clean_text(cleaned_sizes)
            }

        parse_material_data(html_content, data['product_description_1'], data, materials_data, region)
        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
    except Exception as e:
        logging.exception(f"Error parsing data: {e}")



def fetch_product_data(link, cookies, headers, materials_data, region, platform):

    api_url=f"{link}"
    # api_url = 'https://www.piaget.com/ae-en/jewelry/piaget-sunlight/yellow-gold-sapphire-diamond-pendant-g33r1600'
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
    links_file, materials_file = crawl_obj.validate_input_files(args.platform,args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data and links
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)


    # Load cookies
    headers,cookies = crawl_obj.load_cookies_headers(args.platform, args.region)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, cookies, headers, materials_data, args.region, args.platform), links)
    # Convert the queue to a list
    data_list = list(data_queue.queue)

    crawl_obj.file_export(args.platform,args.region, data_list)
