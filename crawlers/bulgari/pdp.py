import datetime
import json
import concurrent.futures
import sys
import time
from queue import Queue
import requests
import os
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
parser = argparse.ArgumentParser(description="Scrape product links from Chaumet.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Chaumet')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logger
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()
items = [
    "Bracelet", "Rings", "Earring", "Charm", "Brooch", "Necklaces", "Pendant", "Cufflinks","링","네크리스","Collier","Bague","リング"," ネックレス"
]


def find_match(items, target_phrase):
    """
    Attempts to find a match for the target phrase in the provided list of items.

    Parameters:
        items (list): The list of item categories.
        target_phrase (str): The phrase to search for a match.

    Returns:
        str: The matched item or an empty string if no match found.
    """
    target_phrase = target_phrase.lower()
    for item in items:
        if any(keyword in item.lower() for keyword in target_phrase.split()):

            return item.replace('ring','rings').replace('necklace','necklaces')
    return ""


def parse_data(response, region, product_url,materials_data):
    """
    Parses product data from the response and stores it in the data queue.

    Parameters:
        response (requests.Response): The HTTP response containing the product data.
        region (str): The region where the product is available.
        product_url (str): The URL of the product being parsed.
    """
    try:
        selector = Selector(text=response.text)
        # Extract structured data (LD+JSON)
        response_data = crawl_obj.extract_json_data(selector, '//script[@type="application/ld+json"]/text()')
        if not response_data:
            logger.warning(f"LD+JSON data not found for {product_url}")
            return
        # Extract fields with defaults and fallbacks
        product_name = response_data.get('name', '')
        product_code = response_data.get('sku', '')
        price = response_data.get('offers', {}).get('price', "N/A")
        price_currency = response_data.get('offers', {}).get('priceCurrency', "N/A")
        if price == 0:
            price_currency = "N/A"
            price = "N/A"
        try:
            subcategory=response_data.get('category').upper()
        except:
            subcategory = find_match(items, product_name).upper()
        # Extract image URL
        # image = response_data.get('image', [''])[0]
        image = selector.xpath('//link[@as="image"]/@href').get()
        if not image:
            image = None

        # Extract material and color (handling "Multi" case)
        material = [response_data.get('material', '')]
        if material[0] == 'Multi':
            material = selector.xpath('//*[contains(text(),"Matériau")]/following-sibling::span/span/text()|//*[contains(text(),"Material")]/following-sibling::span/span/text()|//*[contains(text(),"素材")]/following-sibling::span/span/text()').get()

            if material:
                material = material.split(',')
            else:
                material=[]
        color = [response_data.get('color', '')]
        if color[0] == 'Multi':
            color = [selector.xpath('//*[contains(text(),"Colour")]/following-sibling::span/span/text() | //*[contains(text(),"カラー")]/following-sibling::span/span/text()').get()]
            if color[0]==None:
                color = [selector.xpath('//*[contains(text(),"Color")]/following-sibling::span/span/text()').get()]
                if color[0]==None:
                    color=[]
        if 'ko-kr' in response.url:
            material = [selector.xpath('//*[contains(@aria-label,"pdp-refinement-material")]/following-sibling::h3/span/span/text()').get()]
            if material==[None]:
                material=[]
            color = [selector.xpath('//*[contains(@aria-label,"pdp-refinement-color")]/following-sibling::h3/span/span/text()').get()]
            if color==[None]:
                color=[]
        # Extract descriptions
        description = response_data.get('description', '')
        desc_json = crawl_obj.extract_json_data(selector, '//script[@id="mobify-data"]/text()')
        description_2 = None
        if desc_json:
            description_2 = desc_json.get('__PRELOADED_STATE__', {}).get('__reactQuery', {}).get('queries', [])[8].get(
                'state', {}).get('data', {}).get('product', {}).get('longDescription', None)

        # Extract diamond carats and sizes
        diamond_caret=[]
        diamond_carats = selector.xpath('//*[contains(text(),"Diamonds (Carats)")]/following-sibling::span/span/text()').get()
        if diamond_carats:
            diamond_caret.append(diamond_carats)
        if 'fr-fr' in response.url:
            diamond_carats = selector.xpath('//*[contains(text(),"Diamants (carats)")]/following-sibling::span/span/text()').get()
            if diamond_carats:
                diamond_caret.append(diamond_carats)
        if 'ko-kr' in response.url:
            diamond_carats = selector.xpath('//*[contains(@aria-label,"pdp-diamonds-carat")]/following-sibling::h3/span/span/text()').get()
            if diamond_carats:
                diamond_caret.append(diamond_carats)
        if 'ja-jp' in response.url:
            diamond_carats = selector.xpath('//*[contains(text(),"ダイヤモンド（カラット")]/following-sibling::span/span/text()').get()
            if diamond_carats:
                diamond_caret.append(diamond_carats)
        diamonds = bool(diamond_carats)
        sizes = None
        if desc_json:
            sizes = [size['value'] for size in
                     desc_json.get('__PRELOADED_STATE__', {}).get('__reactQuery', {}).get('queries', [])[8].get('state',{}).get(
                         'data', {}).get('product', {}).get('variationAttributes', [{}])[0].get('values', [])]
        try:
            description_3 = desc_json['__PRELOADED_STATE__']['__reactQuery']['queries'][7]['state']['data'][
                'product_view.product_details.pendant_size_section.description.divas_dream'][0]['value']
        except:
            description_3 = None
        # Create the product data dictionary
        #todo of get the gemstone
        try:
            Gemstone = ''.join(list(set(selector.xpath('//*[contains(@aria-label,"pdp-main-stone")]/following-sibling::h3/span/span/text()').getall()))).split(',')
        except:
            Gemstone = []
        final_gems=[]
        try:
            for gem in Gemstone:
                if gem.strip() == 'Diamonds' or gem.strip()=='No Gemstones' or gem.strip()=='Diamants' or gem.strip()=='다이아몬드' or gem.strip()=='ダイヤモンド':
                    if diamond_carats:
                        final_gems.append({gem.strip(): diamond_carats})
                elif gem.strip():
                    final_gems.append({gem.strip(): None})
        except:
            pass

        try:
            lang=selector.xpath('//html/@lang').get().split('-')[0].strip()
        except:
            lang=None
        if price:
            price_currency = price_currency
        else:
            price_currency = "N/A"
        if price=="N/A":
            price_currency="N/A"

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'BULGARI',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': lang,
            'product_url': product_url,
            'product_name': product_name,
            'product_code': product_code,
            'price': price,
            'currency': price_currency,
            'subcategory': subcategory,
            'product_image_url': image,
            'product_description_1': crawl_obj.clean_text(description),
            'product_description_2': crawl_obj.clean_text(description_2),
            'product_description_3': crawl_obj.clean_text(description_3),
            'material': material,
            'color': color,
            "diamonds": diamonds,
            "diamond_carats": diamond_caret,
            "gemstone": final_gems,
            "size": sizes
        }
        # Add the data to the queue for further processing
        data_queue.put(data)
        logger.info(f"Product data parsed and added to queue. ")
        return data['product_code']
    except Exception as e:
        logger.error(f"Error parsing data for {product_url}: {e}")


def parse_data1(response, region, product_url,materials_data):
    try:
        temp=response.text
        response = Selector(text=response.text)
        print()
        try:
            global_json = response.xpath('//html/@lang').get().split('-')[0].strip()
        except:
            global_json = None
        try:
            if region.upper()=='CH' or region.upper()=='HK':
                subcategory = response.xpath('//a[@class="page-breadcrumb-text"]/text()').getall()[-1].strip().upper()
                if 'JEWELRY' in subcategory:
                    subcategory = response.xpath('//a[@class="page-breadcrumb-text"]/text()').getall()[0].strip().upper()
        except:
            subcategory = None
        try:
            product_json = json.loads(response.xpath('''//script[contains(text(),'@type":"Product"')]/text()''').get())
        except:
            product_json = None
        try:
            product_name = product_json['name']
        except:
            product_name = None

        if product_name is None:
            product_name = response.xpath('//span[@class="h1 product-name text-uppercase"]/text()').get()

        if region.upper()=='TW' and product_name is not None:
            subcategory='other'

            for cat in materials_data['subcategory'][region]:
                if cat in product_name:
                    subcategory=cat
                    break
        if subcategory:
            if 'JEWELLERY' in subcategory:
                subcategory = 'other'

                for cat in materials_data['subcategory']['en']:
                    if cat in product_name:
                        subcategory = cat
                        break

        try:
            product_sku = product_json['sku']
        except:
            product_sku = None
        try:
            price = int(eval(product_json['offers']['price']))
        except:
            price = "N/A"
        try:
            if region.upper()=='TW':
                price_currency='TWD'
            if region.upper()=='CH':
                price_currency = 'CHF'
            if region.upper()=='HK':
                price_currency = 'HKD'
        except:
            price_currency = "N/A"
        try:
            image = product_json['image'][0]
        except:
            image = None
        try:
            description = product_json['description']
            if description=='-':
                description=None
        except:
            description = None
        try:
            description_2 = response.xpath('//div[@class="container product-detail product-wrapper"]/@data-product-description').get()
            if description_2=='-':
                description_2=''
        except:
            description_2 = ''
        try:
            material = response.xpath('//*[contains(@href,"sprite.svg#refinementMaterial")]/../following-sibling::span/text()').get()
            if material:
                material = material.split(',')
            else:
                material=[]
        except:
            material = []
        try:
            color = response.xpath('//*[contains(@href,"sprite.svg#refinementColor")]/../following-sibling::span/text()').get()
            color=color.split(',')
            color=list(set(color))
        except:
            color = []
        try:
            diamond_caret = list(set(response.xpath('//*[contains(@href,"sprite.svg#diamondsCarat")]/../following-sibling::span/text()').getall()))
        except:
            diamond_caret = []
        if diamond_caret == []:
            diamond = False
        else:
            diamond = True
        try:
            sizes = list(set(response.xpath('//div[@data-attr="size"]//select/option/@data-attr-value').getall()))
        except:
            sizes = []
        try:
            Gemstone = ''.join(list(set(response.xpath('//*[contains(@href,"sprite.svg#mainStone")]/../following-sibling::span/text()').getall()))).split(',')
        except:
            Gemstone = []
        final_gems = []

        if price:
            price_currency = price_currency
        else:
            if price==0:
                price_currency = "N/A"
                price = "N/A"
            else:price_currency = "N/A"
        if price=="N/A":
            price_currency="N/A"
        if product_name:
            data = {
                'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                'brand': 'BULGARI',
                'category': 'JEWELRY',
                'country': region.upper(),
                'language': global_json,
                'product_url': product_url,
                'product_name': product_name,
                'product_code': product_sku,
                'price': price,
                'currency': price_currency,
                'subcategory': subcategory.replace(' & MORE',''),
                'product_image_url': image,
                'product_description_1': crawl_obj.clean_text(description),
                'product_description_2': crawl_obj.clean_text(description_2),
                'product_description_3': None,
                'material': material,
                'color': color,
                "diamonds": diamond,
                "diamond_carats": diamond_caret,
                "gemstone": final_gems,
                "size": sizes
            }
        else:
            language=''
            if region=='tw':
                language='zh'
            elif region=='ch':
                language='fr'
            elif region=='hk':
                language='en'
            data = {
                'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                'brand': 'BULGARI',
                'category': 'JEWELRY',
                'country': region.upper(),
                'language':language ,
                'product_url': product_url,
                'product_name': None,
                'product_code': None,
                'price': None,
                'currency': None,
                'subcategory': None,
                'product_image_url': None,
                'product_description_1': None,
                'product_description_2': None,
                'product_description_3': None,
                'material': [],
                'color': [],
                "diamonds": None,
                "diamond_carats": [],
                "gemstone": [],
                "size": []
            }
        data_queue.put(data)
        logger.info("Product data parsed and added to queue. ")
        return data['product_code']
    except Exception as ee:
        logger.error(f'Error parsing data: {ee},{response.url}')

def chinaData(response,product_id,region):
    try:
        product_url=f'https://www.bulgari.cn/zh-cn/products/{product_id}'
        j_data=json.loads(response.text)
        try:
            product_name=j_data['data']['name']
        except:
            product_name=None

        try:
            product_sku=j_data['data']['productGroup'][0]['sku']
        except:
            product_sku=None
        if not product_sku:
            try:
                product_sku=j_data['data']['sku']
            except:
                product_sku=None

        try:
            price=j_data['data']['price']
            price=price.replace('¥','').replace(',','')
            price=int(price)
        except:
            price="N/A"

        if price=="N/A":
            currency="N/A"
        else:
            currency='CNY'

        try:
            subcategory=j_data['data']['product_category']['code']
        except:
            subcategory=None
        if  not subcategory:
            try:
                subcategory=j_data['data']['productGroup'][0]['product_category']['code']
            except:
                subcategory=None

        try:
            image=j_data['data']['images'][0]['big_url']
        except:
            image=None

        try:
            description=j_data['data']['shortDesc']
        except:
            description=''

        try:
            description_2=j_data['data']['description']
        except:
            description_2=''
        materials_list=[]
        try:
            material=j_data['data']['material']['label']
            materials_list.append(material)
        except:
            pass



        color_list=[]
        try:
            color=j_data['data']['leftVideoRightText']['detail']['color']['label']
            color_list.append(color)
        except:
            pass



        try:
            if '钻石' in description_2:
                diamond=True
            else:
                diamond=False
        except:
            diamond=False
        try:
            gemstone=j_data['data']['leftVideoRightText']['detail']['main_stone']['label']
            gemstone=gemstone.split(';')
        except:
            gemstone=[]
        final_gems=[]
        for gem in gemstone:
            final_gems.append({gem:"None"})


        try:
            size_list=j_data['data']['attributes'][0]['values']
        except:
            size_list=[]
        sizes=[]
        for size in size_list:
            sizes.append(size['label'])

        diamond_caret=[]


        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'BULGARI',
            'category': 'JEWELRY',
            'country': 'CN',
            'language': 'zh',
            'product_url': product_url,
            'product_name': product_name,
            'product_code': product_sku,
            'price': price,
            'currency': currency,
            'subcategory': subcategory,
            'product_image_url': image,
            'product_description_1': crawl_obj.clean_text(description),
            'product_description_2': crawl_obj.clean_text(description_2),
            'product_description_3': None,
            'material': materials_list,
            'color': color_list,
            "diamonds": diamond,
            "diamond_carats": diamond_caret,
            "gemstone": final_gems,
            "size": sizes
        }
        data_queue.put(data)
        logger.info('Data of china region of this product url in scraped successfully')
        return data['product_code']
    except Exception as ee:
        logger.error(f"Error in china data {ee}")


def fetch_product_data(product_id, region,platform,materials_data):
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
    try:
        input_urls = crawl_obj.read_input_file(platform)
    except Exception as e:
        logger.error(f"Error reading category from JSON file: {e}")
        return

    max_retries = 5
    retry_delay = 1  # Initial delay in seconds

    if region == 'tw' or region == 'hk' or region == 'ch':
        for attempt in range(max_retries):
            try:
                args={
                    "url":product_id,
                    "headers":headers
                }
                response=crawl_obj.fetch_page(**args)
                logger.info(f"Attempt {attempt + 1}: Status Code: {response.status_code}")
                if response.status_code != 200:
                    raise Exception(f"HTTP Error: Status Code {response.status_code}")
                product_code=parse_data1(response, region, product_id, materials_data)
                page_hash = str(region) + "_" + str(product_code)
                crawl_obj.pagesave(response, platform, region, page_hash, "pdp")
                break  # Exit the loop if successful
            except Exception as e:
                logger.error(f"Attempt {attempt + 1} failed for product ID {product_id}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    logger.error(f"All {max_retries} attempts failed for product ID {product_id}. Giving up.")
    elif region=='cn':
        params = {
            'identifier': f'{product_id}',
        }
        headers1 = {
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-origin',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
        }
        args = {
            "url": 'https://www.bulgari.cn/rest/zh_cn/V1/catalog/product/',
            "headers": headers1,
            "data":params,
        }
        response = crawl_obj.fetch_page(**args)
        logger.info(f"Status Code: {response.status_code}")
        if response.status_code != 200:
            raise Exception(f"HTTP Error: Status Code {response.status_code}")
        product_code = chinaData(response,product_id,region)
        page_hash = str(region) + "_" + str(product_code)
        crawl_obj.pagesave(response, platform, region, page_hash, "pdp")
        # break  # Exit the loop if successful
    else:
        base_url = crawl_obj.get_base_url(input_urls[region][0])
        product_url = f'{base_url}product/{product_id}'
        for attempt in range(max_retries):
            try:
                args={
                    "url":product_url,
                    "headers":headers
                }
                response=crawl_obj.fetch_page(**args)
                logger.info(f"Attempt {attempt + 1}: Status Code: {response.status_code}")
                if response.status_code != 200:
                    raise Exception(f"HTTP Error: Status Code {response.status_code}")
                product_code=parse_data(response, region, product_url, materials_data)
                page_hash = str(region) + "_" + str(product_code)
                crawl_obj.pagesave(response, platform, region, page_hash, "pdp")
                break  # Exit the loop if successful
            except Exception as e:
                logger.error(f"Attempt {attempt + 1} failed for product ID {product_id}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    logger.error(f"All {max_retries} attempts failed for product ID {product_id}. Giving up.")

if __name__ == '__main__':
    # Validate input files
    product_ids_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not product_ids_file or not materials_file:
        exit(1)

    # Load materials data and links
    materials_data, product_ids = crawl_obj.read_material_links_file(materials_file, product_ids_file)

    # Load cookies
    cookies, headers = crawl_obj.load_cookies_headers(args.platform, args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logger.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, args.region,args.platform,materials_data), product_ids)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform,args.region, data_list)
