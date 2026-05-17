import datetime
import json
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
parser = argparse.ArgumentParser(description="Scrape product links from Gucci.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Gucci')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()

def chinaData(response,region):
    try:
        html_content=Selector(response.text)
        j_son=html_content.xpath('//script[contains(text(),"window.__INITIAL_STATE__")]/text()').get()
        j_son = (j_son.replace('window.__INITIAL_STATE__=', '')).replace(';(function(){var s;(s=document.currentScript||document.scripts[document.scripts.length-1]).parentNode.removeChild(s);}());','')
        j_data=json.loads(j_son)

        language = html_content.xpath('//html/@lang').get()
        if language:
            language = language.split('-')[0]
        else:
            language = None

        try:
            product_name = j_data['$restfulData__restful_pdpData']['pdpData']['baseInfo']['title']
        except:
            product_name=None

        try:
            product_code = j_data['$restfulData__restful_pdpData']['pdpData']['baseInfo']['spuCode']
        except:
            product_code=None

        try:
            price = int(float(j_data['$restfulData__restful_pdpData']['pdpData']['baseInfo']['salePrice']))
        except:
            price="N/A"

        try:
            image = j_data['$restfulData__restful_pdpData']['pdpData']['sameStyle'][0]['medias'][0]['url']
        except:
            image=None

        desc_1=''
        path_desc=j_data['$restfulData__restful_pdpData']['pdpData']['attribute']['spuItemAttrList']
        for path in path_desc:
            name=path["name"]
            if name=="productDescription":
                try:
                    desc_1=path["subAttrList"][0]["attrValue"]
                except:
                    desc_1=''

        skuList=j_data['$restfulData__restful_pdpData']['pdpData']['skuList']
        size_list=[]
        for sku in skuList:
            try:
                size=sku["skuSize"]
                if size=='U':
                    continue
                else:
                    size_list.append(size)
            except:
                pass

        subcategory="Other"
        for sub_cat in materials_data['subcategory'][language]:
            if sub_cat.lower() in product_name.lower():
                subcategory=sub_cat
                break
            if "イヤリング" in product_name:
                subcategory=sub_cat
                break

        metal_list=[]
        for metal in materials_data['metals'][language]:
            if metal.lower() in desc_1.lower():
                metal_list.append(metal)

        diamond=False
        if "钻石".lower() in desc_1.lower():
            diamond=True
        diamond_carats=[]


        gemstone_list=[]
        for stone in materials_data['gemstones'][language]:
            if stone.lower() in desc_1.lower():
                key=stone
                value=None
                gemstone_list.append({key:value})

        color_list = []
        for col in materials_data['colors'][language]:
            if col.lower() in desc_1:
                color_list.append(col)

        if price=="N/A":
            currency="N/A"

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'GUCCI',
            'category': 'JEWELRY',
            'country': "CN",
            'language':language,
            'product_url': response.url,
            'product_name':product_name,
            'product_code': product_code,
            'price': price,
            'currency': "CNY",
            'subcategory': subcategory,
            'material': metal_list,
            'color':color_list,
            'diamonds': diamond,
            "diamond_carats": diamond_carats,
            "gemstone": gemstone_list,
            'size': size_list,
            'product_image_url': image,
            'product_description_1': crawl_obj.clean_text(desc_1),
            'product_description_2': None,
            'product_description_3': None
        }
        data_queue.put(data)
        logger.info("china data of this link is extracted...")
        return data['product_code']
    except Exception as ee:
        logger.error("Error in china data extraction...",ee)

def parse_material_data(html_content, description1,description2, data, materials_data,language):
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
    try:
        result = {
            "material": "",
            "color": "",
            "diamonds": "",
            "diamond_carats": "",
            "gemstone": "",
        }

        material_list=[]

        temp_des="".join(description2)
        for material in materials_data['metals'][language]:
            if material.lower() in temp_des.lower():
                material_list.append(material)

        f_list=[]

        for material in material_list:
            flag=0
            for mat in material_list:
                if material in mat:
                  flag+=1
            if flag==1:
                f_list.append(material)


        result["material"] =f_list

        color_list=[]
        for col in materials_data["colors"][language]:
            if col.lower() in temp_des.lower():
                temp_des=temp_des.lower().replace(col.lower(),'')
                color_list.append(col)
        result['color']=color_list

        # Extract diamonds
        description2_temp="".join(description2)
        diamond_list = ['diamond', 'ダイヤモンド', '다이아몬드', '美鑽']
        diamond = False
        if any(word in (description2_temp or "").lower() for word in diamond_list):
            diamond = True
        result["diamonds"] = diamond



        # Extract gemstones from the description
        gemstone=[]
        if description2 is None:
            description2=''
        for des in description2:
            for s in materials_data["gemstones"][language]:
                if s.lower() in des.lower():
                    des=des.lower()
                    des=des.replace(s.lower(),"")
                    match = re.search(r'([\d.]+)\s*carats', des, re.IGNORECASE)

                    if match:
                        ct_values = match.group(1)

                    else:
                        ct_values=None

                    gems_dict = {s: ct_values}
                    gemstone.append(gems_dict)

        result['gemstone'] = [dict(t) for t in {frozenset(d.items()) for d in gemstone}]

        # Extract diamond carats
        diamond_carats=[]
        result["diamond_carats"]=diamond_carats

        # Update the data dictionary with extracted material info
        logger.info("parse_material_data is running...")
        data.update(result)
    except Exception as ee:
        logger.warning("Exception in mat_data.....",ee)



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
        html_content=Selector(response.text)
        j_son1 = html_content.xpath('(//script[@type="application/ld+json"]/text())[1]').get()
        j_son1 = re.sub(r'[\x00-\x1F]+', ' ', j_son1)
        j_data1 = json.loads(j_son1)

        j_son2 = html_content.xpath('(//script[@type="application/ld+json"]/text())[2]').get()
        j_son2 = re.sub(r'[\x00-\x1F]+', ' ', j_son2)
        j_data2 = json.loads(j_son2)

        language = html_content.xpath('//html/@lang').get()
        if language:
            language = language.split('_')[0]
        else:
            language = None

        product_description_list = html_content.xpath(
            '//div[@class="accordion-drawer"]//div[@class="product-detail"]/p/text() |  //div[@class="accordion-drawer"]//div[@class="product-detail"]/ul/li//text() | //article[@title="product-description"]/p/text() | (//section[@data-testid="accordion-panel"])[1]//ul/li/text()').getall()
        if len(product_description_list)>0:
            desc_2 = " ".join(product_description_list)
        else:
            desc_2 = ''
        try:
            price = int(float(j_data1['offers'][0]['price']))
            if price==0:
                price=''
        except (KeyError, ValueError, TypeError, IndexError):
            try:
                price = int(float(j_data2['offers'][0]['price']))
                if price==0:
                    price=''
            except (KeyError, ValueError, TypeError, IndexError):
                price = ''

        try:
            Currency=j_data1['offers'][0]["priceCurrency"]
        except:
            try:
                Currency=j_data2['offers'][0]['priceCurrency']
                Currency=Currency.upper()
            except:
                Currency=''
                price = ''
        if price=='':
            Currency=''

        image = html_content.xpath('(//img[@class="item-content product-detail-carousel-image zoom-item"])[1]/@srcset').get()
        if image:
            image=f'https:{image}'
        else:
            try:
                image=j_data2['image'][0]
            except:
                image=None



        product_name=j_data1.get("name",'')
        if not product_name:
            product_name=j_data2.get("name",'')

        subcategory="Other"
        for sub_cat in materials_data["subcategory"][language]:
            if sub_cat.lower() in product_name.lower() :
                subcategory=sub_cat
                break
            if "ピアス".lower() in product_name.lower():
                subcategory="イヤリング"
                break


        product_description_1 = html_content.xpath('(//div[@class="accordion-drawer"]/ul)[1]/li | (//div[@class="accordion-drawer"]/p)[1]/text()').getall()
        if len(product_description_1) > 0:
            desc_1 = " ".join(product_description_1)
        else:
            product_description_1 = html_content.xpath('//div[@class="materials-and-care_materials-and-care__eKdju"]/p/text() | //div[@class="materials-and-care_materials-and-care__eKdju"]/ul/li/text()').getall()
            if len(product_description_1)>0:
                desc_1 = " ".join(product_description_1)
            else:
                desc_1 = ''

        size = html_content.xpath('//div[@class="sizes"]//div[@onclick="trackClickToOpenSizeSelect()"]//select[@name="size"]/option/text() | //ul[@id="dropdown-size_select"]//div[contains(@class,"_listitem-content_custom")]/text()').getall()
        if len(size) > 0:
            temp_size = []
            for drop_d in size:
                if 'U' in drop_d or '| Find in store' in drop_d or '店' in drop_d or "매장 재고 확인" in drop_d or 'Select Size' in drop_d or 'Select size.' in drop_d or "サイズを選ぶ" in drop_d or '사이즈 선택' in drop_d and 'Select size.' in drop_d:
                    continue
                temp_size.append(drop_d.strip())
            # temp_size.pop(0)
            size = temp_size
        else:
            size=html_content.xpath('//ul[@class="select2-results__options"]/li/span/span/text() | //ul[@class="size-picker_size-picker-list__MDoRr"]/li//div/span/text()').getall()
            if len(size) > 0:
                temp_size = []
                for drop_d in size:
                    if 'U' in drop_d or '| Find in store' in drop_d or '店' in drop_d or "매장 재고 확인" in drop_d or 'Select Size' in drop_d or 'Select size.'.lower():
                        continue
                    temp_size.append(drop_d.strip())
                temp_size.pop(0)
                size = temp_size
            else:
                size = []
        try:
            product_id=j_data2['productID']
        except:
            try:
                product_id=j_data1['productID']
            except:
                product_id=None

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'GUCCI',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language':language ,
            'product_url': response.url,
            'product_name': product_name,
            'product_code': product_id,
            'price': price,
            'currency': Currency,
            'subcategory': subcategory,
            'product_image_url': image,
            'product_description_1': crawl_obj.clean_text(desc_1),
            'product_description_2': crawl_obj.clean_text(desc_2) ,
            'product_description_3': None,
            'size': size
        }
        logger.info("Running the parse_data...")
        parse_material_data(html_content, data['product_description_1'],product_description_list, data, materials_data,language)
        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
        return data['product_code']
    except Exception as e:
        logging.error(f"Error parsing data: {e}")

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
    if region=='cn':
        headers = {
            'Accept-Language': 'en-US,en;q=0.9',
            'Connection': 'keep-alive',
            'Origin': 'https://www.gucci.cn',
            'Referer': 'https://www.gucci.cn/',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-site',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
            'accept': '*/*',
            'content-type': 'application/json',
            'hl_c_k': '',
            'salestoken': '',
            'sec-ch-ua': '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'storecode': 'WEB',
            'token': 'eyJhbGciOiJIUzUxMiJ9.eyJ0ZW5hbnQiOiJHVUNDSSIsInVzZXJDb2RlIjoiR1VFU1QtR1VDQ0ktMTkzMjAxMjk4NDc3ODc1OCIsIm5pY2tOYW1lIjoiVmlzaXRvciIsInRva2VuIjoiY2ViODhhYmMtNWJmMi00MmYwLWE3ZTItZDAxNDhkMTRhZjk3IiwibGFiZWxzIjpbXSwiaXNSZWNlaXZlRW1haWwiOmZhbHNlLCJpc1JlY2VpdmVNc2ciOmZhbHNlLCJ2aXNpdG9yIjp0cnVlLCJzdGFmZiI6ZmFsc2UsImlhdCI6MTc0OTQ2Mjc2NX0.aoiqHbDNXNeG7kg3wOgjpSqcnm9Qrlh2uoDpV7wZ39f2TI-ACs5UpbE2AH082JicGYYVEHaNUnupe7Jh1igd_w',
        }
        args = {
            "url": link,
            "headers": headers,
            "method": "GET",
            "data": None,
            "cookies": None,
            "region": region,
            "use_impersonate": False
        }
    else:
        args = {
            "url": link,
            "headers": headers,
            # "headers": None,
            "method": "GET",
            "data": None,
            "cookies": None,
            "use_impersonate": False
        }


    if region=='cn':
        response = crawl_obj.fetch_page(**args)
        if response:
            product_code=chinaData(response,region)
            page_hash = str(region) + "_" + str(product_code)
            crawl_obj.pagesave(response, platform, region, page_hash, "pdp")
    else:
        response = crawl_obj.fetch_page(**args)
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
        executor.map(lambda link: fetch_product_data(link, token, cookies,headers, materials_data,args.platform,args.region), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform,args.region, data_list)
