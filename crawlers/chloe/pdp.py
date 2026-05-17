import datetime
import json
import concurrent.futures
import re
import sys
from queue import Queue
from datetime import datetime
import os
import logging
import argparse
from dotenv import load_dotenv
from parsel import Selector
import requests

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from chloe.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'chloe')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

# Thread-safe queue for storing data
data_queue = Queue()


def parse_data(response, materials_data, region):
    try:
        response1 = Selector(response.text)
        language = response1.xpath('//html/@lang').get()

        #todo for color image url
        response_ = response1.xpath('//script[@type="application/ld+json"][contains(text(),"Product")]/text()').get()
        if response_:
            response_json = json.loads(response_)
            product_url = response_json['offers']['url']
            product_image_url = response_json['image']
            price = response_json['offers']['price']
            currency = response_json['offers']['priceCurrency']
        else:
            pass

        product_name = response1.xpath('//h1[@class="productName "]/text()').get().strip()

        #todo for subcategories
        sub_cat_list = materials_data['subcategory'][f"{region.lower()}"]
        subcategory = next((sub for sub in sub_cat_list if sub.lower() in product_name.lower()), "Other")

        #todo for descriptions
        description1 = response1.xpath("//div[@class='attributesUpdater editorialdescription ']/text()[normalize-space()]").getall()
        description1=("".join(description1)).strip()
        description2 = response1.xpath("//div[@class='attributesUpdater itemdescription ']/text()[normalize-space()]").getall()

        #check for subcategory if not found in product name
        if subcategory == "Other":
            subdetails = " ".join(description2)
            sub_cat_list1 = materials_data['subcategory'][f"{region.lower()}"]
            subcategory = next((sub for sub in sub_cat_list1 if sub.lower() in subdetails.lower()), "Other")
        #check for subcategory if also not found in product details
        if subcategory == "Other":
            sub_cat_list1 = materials_data['subcategory'][f"{region.lower()}"]
            subcategory = next((sub for sub in sub_cat_list1 if sub.lower() in description1.lower()), "Other")

        materials = list()
        colors = list()
        stones = list()
        size = list()


        item_code = None
        item_code_keywords = materials_data['item_code_keywords'][f"{region.lower()}"]
        color_keywords = materials_data['color_keywords'][f"{region.lower()}"]
        size_keywords = materials_data['size_keywords'][f"{region.lower()}"]

        #todo for metals, dimonds,gemstone and size
        for item in description2:
            item = item.strip().lower()

            # Check for matches in the "metals" list
            if any(metal.lower() in item for metal in materials_data["metals"][f"{region.lower()}"]):
                matched_metals = [metal for metal in materials_data["metals"][f"{region.lower()}"] if metal.lower() in item]
                materials.extend(matched_metals)
            if 'or' in materials and 'gold' in materials or '금' in materials and 'gold' in materials:
                materials.remove('gold')

            # Check for matches in the "colors" list
            if any(item.lower().startswith(keyword) for keyword in color_keywords):
                if args.region == "jp":colors1 = item.split("：")[1].strip()
                else:colors1 = item.split(":")[1].strip()
                color_temp = [c.strip() for c in re.split(r'[&,]', colors1)]
                color_list=[]
                for col in color_temp:
                    temp=col.split('、')
                    color_list.extend(temp)
                colors.extend(color_list)

                # If the item contains "Item code", process the item code
            elif any(item.lower().startswith(keyword) for keyword in item_code_keywords):
                if args.region == "jp":item_code = item.split("：")[1].strip()
                else:item_code = item.split(":")[1].strip()

            else:
                pass
        for item in description2:
            if any(stone.lower() in item for stone in materials_data["gemstones"][f"{region.lower()}"]):
                unique_stones = {stone: None for stone in materials_data["gemstones"][f"{region.lower()}"] if stone.lower() in item and stone not in colors}
                stones.extend([{stone: None} for stone in unique_stones if {stone: None} not in stones])
        headers = {
            'accept': '*/*',
            'accept-language': 'en-US,en;q=0.9',
            'priority': 'u=1, i',
            'referer': 'https://www.chloe.com/ae/rings_cod50336244oa.html',
            'sec-ch-ua': '"Not)A;Brand";v="8", "Chromium";v="138", "Google Chrome";v="138"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-origin',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36',
            'x-dtpc': '14$491647528_740h23vOULMCIJHQJHEQIKSRKNFCAMBSCLURCUR-0e0',
            'x-requested-with': 'XMLHttpRequest',
            # 'cookie': 'ytos-session-CHLOE=977cbfc3c12e4d2298fee514030ec3c4IPYqGHrZaqbS555ISlZaA; rskxRunCookie=0; rCookie=t0o4isxjx8fx2449x5hvjmcyu6edi; TCPID=1257518421611316498469; kampyle_userid=bdec-1e2a-b587-6f35-6fbb-6d2c-9935-0c0a; __lt__cid=507c0c64-bb59-49a8-9c52-3cc3db4ee007; _pin_unauth=dWlkPU4ySTNaV05sTmpJdE1tWXhOQzAwWmpSa0xUZzNPVE10TVRkaE1HSXlPREEwTVdKaQ; _fbp=fb.1.1752239538062.938568508422919816; _tt_enable_cookie=1; _ttp=01JZWSV0995A5AP3TW8PE2WX76_.tt.1; _gcl_au=1.1.79210240.1752239539; hero-session-917e8a59-8dbc-4f1b-8874-cf120624a6e9=author=client&expires=1783776029674&visitor=undefined; _scid=yLZzzFYUZve4voBN-WNDLKjLP0tc8QgS; _ScCbts=%5B%22578%3Bchrome.2%3A2%3A5%22%5D; _sctr=1%7C1752172200000; hero-session-953a47f5-0e4b-4ae0-897e-07a122e94801=author=client&expires=1783776963314&visitor=undefined; TC_PRIVACY=1%40013%7C10%7C3078%40%404%401752248673007%2C1752248673007%2C1785944673007%40; TC_PRIVACY_CENTER=; RESOURCEINFO=DEVICE=desktop&ORIGINALDEVICE=desktop; UI=abtest=&abtestperc=&abtesth=btqgxjx3yeNlme65K1oKg&cacheversion=f31-v113-chloe-prevenv-prod&device=desktop&version=2025-07-09-1f7dc3c&lang=; dtCookie=v_4_srv_14_sn_FBDF8724D7AA7DC7166872FA5322A27E_perc_100000_ol_0_mul_1_app-3Aee90dbda49c87583_0; YEDGESESSION=b53b40172896000095dd74688d000000ba330000; bm_ss=ab8e18ef4e; __RequestVerificationToken=gP8QtcajIDFmx6r0Paoh9gwAnR4Ok3wyRsfqD4kGBEH207KmVv2I0-gmbLre6MWdYvuK2usn8m02hm2ptMlB7sTfXq41; _gid=GA1.2.153619327.1752489369; bm_mi=4FF716CC5DBFCD5CDE7180A2A17F2E3D~YAAQtTtAFwxI3smXAQAAjwihCBwDVH0vjEycck6tgr6c0UrbkMQbek5rX1W14gPnyGfAr2jzKx2VLPun5ucWNpBw6gv5gDmgWxa1kKEnE/2+r05JpkOMHlR7xPdOZDKZj7LgTaWCqhwTZoxMU3J8zAMk8HD51OnwNYHmunqtx/J5nlWhx3Y+NCEsgeLL+PycVx+pXRRZVeybdRZdJxvjFUyVb/O7zYvL5jxliJaQJJt9GPbaB6ePABNJwoVBU1n/+o2I/fiJUY0XXKYpsM7I8oE6D2hKaTTsp/8wdNqRSKBVnKUKw0kHZ+JyOKmPDqc5jWNFOCo2HU3o05cDyKyUJspzKng+sv+behg=~1; _abck=E293A471691069EDF5D52EC2A7969216~0~YAAQtTtAF0ZI3smXAQAA5wuhCA43D7BYh2wYSezFPgMrSGRMQP6VAzTo+RB51qFuo83XdVNN0tt6sNl/G/SeiITUESH4q9ZxqJQVUo3rYYUjuel+oYHbMb3bx3a8W8ctshT1OHvUKgdZ4XIU0pDcFLTVVW86dNB/hmBy6W0g8BnpKioCCICPdhYfUawGMdmpitFsB22OAqcHybDdU62CsPNY32fFrXwplcuPuKyJFg/HeyxZIkWBbPMjG6QPp9vFW0x9FDML63/73e6MxxkWyX76tNSyBa9DDHPq+14HkCqH0stBmsxOI5apD15HQI8rmqPxRSfECQkVBB+rYtaM1RswLDyosj3K3P0uB2+YFwlGICVq42ibqlZhFN6VosYaGJ08w3hjnbCfctdNLeS3Vn7Xz5OG/Gzo6ZmYbjhXUUH78S0bUYBpWQ18ltkTSpVWO65Ulie0bHZ1UOnKIiu8hRj/1QnmXW9l8hB64ebYIy47CLjcuLQHSdw/JRHDS9iMhXk3v7pblwLHJRU3rbpowKD4eKc8wY9XlsFhPR+JS4VoAG6OmaqU8Q7xwik0mwMYWHe2cL69hL3GDlm+qPt/Hl06WqvfxIGJqFKvO4impjiqySEWQ0kirgx0K9WT2H/KHeMcRnKJ2jOoCRYtdLtJIij0RPopAQ==~-1~-1~1752492966; _cs_mk_ga=0.7566788870019978_1752491433516; bm_sv=8AC5E2AAAF2C5A12B43EBF55FCC13BAD~YAAQtTtAF4hK3smXAQAANSGhCByH3VHVbDysWzEMWRKfXVufHRQQPRWqS7TMwmF2pqbpg5b8Fs3Cq8523EMUf7C29/owSb9j2Pk5VfWghgFdgkC/75JHpJaRLTBD9M3GeUPjhtcie1dXMa02GXLqOOZW2YCFaotDnnrIVjzvuPNLSKzqhntCoP23rF40wI24jcm+rf6868qxpx+YXp6v1N6ZbRRrcf9dCT8M/bg0RsvCHlz5YzKJDUhc5hs9YIIO~1; tfpsi=b491d4d9-8c00-4fea-bbbe-6625a7489ec9; _ga_6H24XPH776=GS2.1.s1752491436$o4$g0$t1752491450$j46$l0$h0; UI-PERSISTENT=abtest=&abtestperc=&abtesth=btqgxjx3yeNlme65K1oKg&country=ae; ak_bmsc=D7F4D9F91FF54BF0496BAC794D1BA5C0~000000000000000000000000000000~YAAQtTtAF8iA3smXAQAAs26jCBxqrf6SYJkYo4AUouoIOGn4Sw/dJyYoNa2xXwiKf65bZ4w4TqS4mn+5xk1mxK/A5BipVNtAwbynKj56S2vwU8bqzWhIuIiPQ5JHU/BTv/i0nkOxBrydCsCeCqk8ZYsGSxFSu98z+/BRe5fcEQecXIJ7zOWJEVgQ0LgckMfMx6XCjL4CpAscE2OuYypdAGxp31RgFfgoywSJ0565dAE/ubuEFG9ZtGVK1UYTe2x/VkL9orbDBd+y1F/Wkhfp5qlXBu0Wxrtbj6wC3eLHNkI4DcJaWZKg2ZtmBA9WqmDKL5lrMEGKtGjLtLwg44S+9SK/g50SbjBVVyi1PFbvVDwG80LnG/DqDINE0+cZ7F2BVwyO+uFtSgwAbsRHLtfSeE7LLJ6dV3zYEJSgxAEU1tk55QNRmjXaC7hlvTOCjIvCR0/WX3dhP9j8WkHEFU8KvrvTTGlHrwAhb1lDK0N7iJZYJeq2J1ASzzhx1vf4D9Jzlx+qr3lTLSwb9x5KGQ==; VISIT=NAZIONE=UNITED+ARAB+EMIRATES&NAZIONE_ISO=AE&LANGID=19&SITE_CODE=CHLOE_AE; AKA_A2=A; _ga=GA1.2.876664507.1752239538; kampyleUserSession=1752491600379; kampyleUserSessionsCount=12; kampyleUserPercentile=8.401895573393892; kampyleSessionPageCounter=1; _uetsid=5a9c2820609e11f0957aa122241ab2d0; _uetvid=abc26be05e5811f09c35731dba8dfd0d; _gat_trackerY=1; ttcsid=1752491436642::bN-gsgQ5yt10JF_Qb_fg.4.1752491601117; _scid_r=2jZzzFYUZve4voBN-WNDLKjLP0tc8QgStFtQZA; hero-session-cc185abb-71ad-4fe1-9a3a-bba949085881=author=client&expires=1784027612714&visitor=undefined; ttcsid_C1C7LC9T0U322RQP7O20=1752491415379::I9bqDmpoIwNMkGLAHxGS.4.1752491629699; bm_so=1CBD027E52AC5B7DBAEE6DEE8BDEAAF0B5A34B6A4AB3CDF42BC7DBB86CB8E36B~YAAQtTtAFx2S3smXAQAATUekCAT+sHUdSSzdLhFg5Cp59Xo5Zc8hGgbFvT5TCsE1G5wM67DN9zeB/qhotIrGXXsa5vwJJP23/YInPD54AMn7n2NkVoxSYVXnVzqhxNeaZSk7cFdAzVZGvH7OP6E1EGi2bOXbeHMFd5p5nDzDEO232Ss9RTw8qaURZlK1SStPC7iXeDdB56B3sVw6630YbIXZAiWoi3iUZyjfuISdazaS8TcQFst/4QiOBSze9GvM4if7IuJsvitXJiLNxUEBMvHXsPc7ar6e8MI+VziEiYONvzmJ5qj+4T2wpLjeer3Tk9uKluHehj5uEOii1q7e/dUscAGCf9UxQscs7N0FUt652kX7TgiRumfErXQBGZMyak7fVQnypWX8d0Mo4yTvAQPU39EavZ9JtM6wvugW87Q0rZDFUmldAfGQZx9bBIiKvpGQIPayQrcifCObVQ==; bm_lso=1CBD027E52AC5B7DBAEE6DEE8BDEAAF0B5A34B6A4AB3CDF42BC7DBB86CB8E36B~YAAQtTtAFx2S3smXAQAATUekCAT+sHUdSSzdLhFg5Cp59Xo5Zc8hGgbFvT5TCsE1G5wM67DN9zeB/qhotIrGXXsa5vwJJP23/YInPD54AMn7n2NkVoxSYVXnVzqhxNeaZSk7cFdAzVZGvH7OP6E1EGi2bOXbeHMFd5p5nDzDEO232Ss9RTw8qaURZlK1SStPC7iXeDdB56B3sVw6630YbIXZAiWoi3iUZyjfuISdazaS8TcQFst/4QiOBSze9GvM4if7IuJsvitXJiLNxUEBMvHXsPc7ar6e8MI+VziEiYONvzmJ5qj+4T2wpLjeer3Tk9uKluHehj5uEOii1q7e/dUscAGCf9UxQscs7N0FUt652kX7TgiRumfErXQBGZMyak7fVQnypWX8d0Mo4yTvAQPU39EavZ9JtM6wvugW87Q0rZDFUmldAfGQZx9bBIiKvpGQIPayQrcifCObVQ==^1752491645108; PV_Counter_7_5_8_4=4; bm_sz=264013832A2861606F8F36426AACF86B~YAAQtTtAF+mT3smXAQAAt16kCBxJqEcNnBc89liVbbbLucAsgGDD1M/EfyyUafpQmAdGUXLffBXkn1MTBAZl8Pv1cHGwdWCrdq9z4ArT8w2SRjD0SzWLjEipoS/3qnDIycPBC3E6MXftYkoBIpTu4+bUpljfO8Uel3hAmns8hDjOY9mnjR5jjuRxlPuyarmo4vtddBMUM4DTMuHfWNFIC7n22h7yfy85jrI8VMkSesRSrFUkqihDv6dviWEinbInqAzELZr8k2mw0gPPiimeLiUIJzTah7Q5DpXQvl7WR+gD0kCYKadbAYqh11W1CpY9offUySXMkHxJpoYwokCY1WUJasZvo4Xx6do12QuMH4eRp9ve84NRc1ezHS1ShYHeD/45osyCWhMuG7nqvEaTMkogLM7LkQHmwCKy2BctAiuWwmavi3QdOvg=~3686713~3621426; bm_s=YAAQtTtAF+aU3smXAQAAiGqkCAMlJCKmi+bLABUsoLOcH+6lY2NlG3LqsZ9bg+pHd6o4Xo0K72d8dOnlJWyikXJr0riCrIr09xlcSsz2hnseK8EcC0eqC1RqPZdo50FxXR+HzgCVgPbYg7K5xqqx80eGDSICVUWAxl0aYILmLFv34eutZq+pLHKaZETaw5ce5TU7sbP0VGAi5nCB9m+UGrOn/xaN5AXC/1CAmdmpwGAAoclV7ZR3ESsslmd140o6EHLgSoMbFEf54w6QM4oGcVys/GaAInEzcqE6Btwst1VTTN+yI755SRNfDuKdlIk16FtnOIONBa/CP01XOduqNlSQHatyLw+IeNUsMMBTWzYIHCTHQNPsStKQR3VobeSLXR7rP2cE1NEYHtfaNlxwXw0DSS1erZOP2YGgbanWLpquFzFQfYUSeLvCyjVCWlEMJXXv5uxlKyd2klu5gZCKSjs2P0jpcr6kcFGX64C+cnLBoH8pMD4Rv3Mu6wX9gZaD00Ta+b18Lz+8qO1TSGyKfGkB2lERBh917CmdHimwAJH6DcHyvCcAVKye36qPbDIzCbgkJrE=; lastRskxRun=1752491650795; RT="z=1&dm=chloe.com&si=a3ffc752-5c74-427e-968b-128297552e48&ss=md308ofs&sl=3&tt=9g4&bcn=%2F%2F684d0d4c.akstat.io%2F&ld=1ghr"',
        }
        code_temp=((product_url.split('cod'))[-1]).replace('.html','')
        params_product_code=code_temp
        params = {
            'code10': f'{params_product_code}',
            'siteCode': f'CHLOE_{region.upper()}',
            'sizeViewType': 'HtmlList',
            'prefixScope': '',
            'sizeId': '0',
            'showPerfumeUnitOfMeasure': 'false',
            'showAvailabilityOnHover': 'false',
            'enableDropDownBehaviour': 'false',
            'dropDownOpenEvent': 'click',
            'showLimitedAvailability': 'true',
            'disableGetCombination': 'false',
            'disableAjaxUpdate': 'false',
            'colorSizeType': '2',
            'shouldEnableShareUrl': 'false',
            'shouldInitShareUrl': 'false',
        }
        if region=='uk':
            params = {
                'code10': f'{params_product_code}',
                'siteCode': 'CHLOE_GB',
                'sizeViewType': 'HtmlList',
                'prefixScope': '',
                'sizeId': '0',
                'showPerfumeUnitOfMeasure': 'false',
                'showAvailabilityOnHover': 'false',
                'enableDropDownBehaviour': 'false',
                'dropDownOpenEvent': 'click',
                'showLimitedAvailability': 'true',
                'disableGetCombination': 'false',
                'disableAjaxUpdate': 'false',
                'colorSizeType': '2',
                'shouldEnableShareUrl': 'false',
                'shouldInitShareUrl': 'false',
            }

        response = requests.get('https://www.chloe.com/ItemPlugin/RenderSelectSizeAsync', params=params,headers=headers)
        parsed_data = Selector(response.text)
        size = parsed_data.xpath('//div[@class="selectSize sizeWSelection panel__content-body"]/ul/li/div/span[@class="sizeValue"]/text()').getall()

        size = [item.strip() for item in size]


        data = {
            'date': datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'CHLOE',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': language,
            'product_url': product_url,
            'product_name': product_name,
            'product_code': item_code,
            'price': re.sub(r'[A-Za-z\$\€\£\,\s]', '', price) if price else '',
            'currency': currency,
            'subcategory': subcategory,
            'material':list(set(materials)),
            'color':colors,
            'diamonds':"False",
            "diamond_carats":[],
            "gemstone": stones,
            'size':size,
            'product_image_url': product_image_url,
            'product_description_1': crawl_obj.clean_text(description1),
            'product_description_2': crawl_obj.clean_text(' '.join(description2)),
            'product_description_3': None
        }
        data_queue.put(data)
        logger.info("Parse data scraped ")
        return data['product_code']
    except Exception as ee:
        logger.error("Error in parse data...")

def fetch_product_data(link, token,headers,materials_data,platform,region):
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
    api_url=f"http://api.scrape.do?url={link}&token={token}&geoCode={region}"
    args = {
        "url": link,
        "headers": headers,
        "method": "GET",
        "data": None,
        # "cookies": cookies,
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
    cookies,headers = crawl_obj.load_cookies_headers(args.platform, args.region)

    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link, token, headers, materials_data,args.platform,args.region), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform,args.region, data_list)
