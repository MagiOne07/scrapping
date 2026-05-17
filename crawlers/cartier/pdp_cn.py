import datetime
import json
import concurrent.futures
import re
import sys
import time
from queue import Queue
import os
import logging
import argparse
from dotenv import load_dotenv
import random
from bs4 import BeautifulSoup
from lxml import etree
import requests
import html as htmlll
import asyncio


# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler

# Load environment variables
load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Cartier.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Cartier')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)

main_fun=crawl_obj.main_fun

cook,head=asyncio.run(main_fun())

# Thread-safe queue for storing data
data_queue = Queue()

missing_url=[]
def clean_string(input_string):
    try:
        input_string = htmlll.unescape(input_string)  # Decode &nbsp; to actual space
        cleaned_string = re.sub(r'<.*?>', '', input_string)
        cleaned_string = re.sub(r'[\xa0\u200b\u200c\u200d]', ' ', cleaned_string)
        cleaned_string = re.sub(r'[\n\t]', ' ', cleaned_string)
        cleaned_string = re.sub(r' {2,}', ' ', cleaned_string)
        cleaned_string = cleaned_string.strip()
        return cleaned_string
    except Exception as e:
        return input_string

def clean_and_deduplicate_strings(string_list):
    if not string_list:
        return []

    processed_initial_list = []
    for s in string_list:
        if str(s).startswith('or '):
            s=s.lstrip('or ')
        processed_string = re.sub(r'\b\d+[kK]\b\s*', '', s).strip()
        processed_string = re.sub(r'\s+', ' ', processed_string).strip()

        if processed_string:
            processed_initial_list.append(processed_string)

    if not processed_initial_list:
        return []

    processed_initial_list.sort(key=len, reverse=True)

    final_result = []
    seen = set()

    for current_string in processed_initial_list:
        is_redundant = False
        for existing_string in final_result:
            if current_string in existing_string and current_string != existing_string:
                is_redundant = True
                break
        if current_string in seen:
            is_redundant = True

        if not is_redundant:
            updated_final_result = []
            removed_shorter = False
            for res_str in final_result:
                if res_str in current_string and res_str != current_string:
                    removed_shorter = True
                else:
                    updated_final_result.append(res_str)
            if not removed_shorter or current_string not in updated_final_result:
                final_result = updated_final_result
                final_result.append(current_string)
                seen.add(current_string)

    final_cleaned_and_deduplicated = []
    final_result.sort(key=len, reverse=True)

    for item in final_result:
        is_sub = False
        for existing_item in final_cleaned_and_deduplicated:
            if item in existing_item:
                is_sub = True
                break
        if not is_sub:
            final_cleaned_and_deduplicated.append(item)

    final_cleaned_and_deduplicated.sort()
    return final_cleaned_and_deduplicated

def extract_description(html_content):
    try:
        xpaths = [
            "//p[@id='introducetxt']//text()",
        ]
        cleaned_texts=''
        for xpath in xpaths:
            texts = html_content.xpath(xpath)
            cleaned_texts = [text.strip() for text in texts if text.strip()]
            if cleaned_texts:
                break
        return clean_string(' '.join(cleaned_texts))
    except Exception as e:
        logger.error(f"Failed to extract product description 1 : {e}", exc_info=True)
        return ''

def extract_description1(html_content):
    try:
        description_text = " ".join(html_content.xpath("//h3[contains(text(),'コレクション紹介')]/following-sibling::p/text()"))
        description_data2 = description_text.strip()
        return clean_string(description_data2)
    except Exception as e:
        logging.error(f"Failed to extract product description 2: {e}")
        description_data2 = None
        return description_data2

def extract_description2(html_content):
    try:
        description_text = " ".join(html_content.xpath("//table/text()"))
        description_data2 = re.sub(r'\s+', ' ', description_text).strip()
        return clean_string(description_data2)
    except Exception as e:
        logging.error(f"Failed to extract product description 2: {e}")
        description_data2 = None
        return description_data2

def extract_sub_category_backend(html_content,materials_data,region):
    try:
        sub=html_content.xpath("//script[contains(text(),'eeAction')]/text()")[0]
        sub_text=sub.split('.push(')[1].strip().split(');')[0]
        data = json.loads(sub_text)
        sub_category=data.get('products',{}).get('category','other')
        return sub_category
    except:
        try:
            sub = html_content.xpath("//script[contains(text(),'function getCookie(cname)')]/text()")[0]
            sub_text = sub.split("productRef =")[1].strip().split('window.listName =')[0]
            if sub_text:
                for sub_cat in materials_data['sub_category'][region]:
                    if sub_cat.lower() in sub_text.lower():
                        sub_category_ = sub_cat
                        return sub_category_
        except:
            return 'other'
        return 'other'

def extract_price(html_content,meta_json_data):
    try:
        try:
            json_data=meta_json_data.get('offers',{})[0].get('price','')
        except:
            json_data = meta_json_data.get('offers', {}).get('price', '')
        if json_data:
            return json_data
        else:
            try:
                price_text=html_content.xpath(
                    "//p[@id='introducetxt']//../../div[contains(text(),'￥')]/text() "
                )

                if price_text:
                    try:
                        if price_text[0].index('.')==1:
                            price_text=price_text[0].replace('.','').strip()
                    except:
                        price_text=price_text[0].replace('\xa0','').strip().replace("-￥",'')

                    match = re.search(r'\d{1,3}(?:,\d{3})+', price_text)
                    if match:
                        return match[0].strip().replace(',','').split('.')[0]
                    else:
                        try:
                            price_text = str(price_text[0]).split('"fullPrice":')[1].strip().split(',"')[0].strip().replace(',', '').replace("'",'')
                            return price_text
                        except:
                            if type(price_text)==list:
                                price_text = re.sub(r',', '', re.search(r'￥?(\d+(?:,\d{3})*|\d+)', price_text[0]).group(1))
                                return price_text
                            else:
                                return price_text
                else:
                    try:
                        price_text=str(price_text).split('fullPrice&quot;:')[1].strip().split(',&quot')[0].strip().replace(',','')
                        if price_text:
                            return price_text
                        else:
                            return None
                    except:
                        return None
            except Exception as e:
                return None
    except:

        return None

def extract_size_unit(size_list,size_units_flat):
    try:
        extracted_sizes = []
        unit_pattern = '|'.join(re.escape(u) for u in size_units_flat)

        unit_regex = re.compile(rf'\b(\d+(?:[\.,]\d+)?)\s*({unit_pattern})\b', re.IGNORECASE)
        number_only_regex = re.compile(r'\b\d+(?:[\.,]\d+)?\b')

        for text in size_list:
            text = text.strip()

            match_with_unit = unit_regex.search(text)
            if match_with_unit:
                extracted_sizes.append(match_with_unit.group().strip())
            else:
                match_number = number_only_regex.findall(text)
                if match_number:
                    if '-' not in text or text.startswith(match_number[0]):
                        extracted_sizes.append(match_number[0])

        return extracted_sizes
    except:
        return []

def remove_colors_from_keys(gemstone_lst, color_keywords):
    result = []
    color_pattern = re.compile(r'\b(?:' + '|'.join(map(re.escape, color_keywords)) + r')\b', flags=re.IGNORECASE)

    for d in gemstone_lst:
        new_dict = {}
        for key, value in d.items():
            if all(ord(c) < 128 or c.isspace() for c in key):
                new_key = color_pattern.sub('', key).strip()
                new_key = re.sub(r'\s+', ' ', new_key)
                if new_key:
                    new_dict[new_key] = value
            else:
                new_dict[key] = value
        result.append(new_dict)

    return result

def normalize_symbols1(text):
    return re.sub(r'[，。、：；]', ',', text)

def extract_all_diamond_carats1(description, diamond_words, gemstone_words=None):
    if gemstone_words is None:
        gemstone_words = []

    carat_words = ["克拉", "克", "卡"]
    total_words = ["总重", "合计", "总计", "計", "total", "총", "totale"]
    to_words = ["至", "到", "-", "~", "to", "から", "まで", "부터", "에서", "до", "الى", "または", "or", "à"]

    description = normalize_symbols1(description)
    results = []
    seen_ranges = set()

    carat_unit = r'(?:' + '|'.join(map(re.escape, carat_words)) + r')'
    to_sep = r'(?:' + '|'.join(map(re.escape, to_words)) + r')'
    total_marker = r'(?:' + '|'.join(map(re.escape, total_words)) + r')'
    diamond_pattern = r'(?:' + '|'.join(map(re.escape, diamond_words)) + r')'
    gemstone_pattern = r'(?:' + '|'.join(map(re.escape, gemstone_words)) + r')' if gemstone_words else None

    # Only match decimal numbers like 0.35, not integers like 35
    range_re = re.compile(rf'(\d{{1,3}}\.\d{{1,3}})\s*{to_sep}\s*(\d{{1,3}}\.\d{{1,3}})\s*{carat_unit}')
    single_re = re.compile(rf'(?<!\d)(\d{{1,3}}\.\d{{1,3}})\s*{carat_unit}(?![\w\d])')
    total_re = re.compile(rf'{total_marker}[:：]?\s*(\d{{1,3}}\.\d{{1,3}})\s*{carat_unit}')

    # Locate all diamond keyword windows
    matches = list(re.finditer(diamond_pattern, description, re.IGNORECASE))
    windows = []

    for match in matches:
        start, end = match.span()
        window_text = description[max(0, start - 80):min(len(description), end + 80)]
        if gemstone_pattern and re.search(gemstone_pattern, window_text):
            continue  # skip if gemstone mentioned nearby
        windows.append(window_text)

    windows = list(set(windows))  # deduplicate

    for window in windows:
        # Match 1.0 至 1.99 克拉
        for a, b in range_re.findall(window):
            val = f"{a} , {b}"
            if val not in seen_ranges:
                results.append(val)
                seen_ranges.add(val)

        # Match 总重 0.35 克拉
        for m in total_re.findall(window):
            results.append(m)

        # Match single values like 0.35克拉
        for m in single_re.findall(window):
            if any(m in r for r in seen_ranges):
                continue
            results.append(m)

    # Final deduplication (prevent 0.35 and 35 both)
    final = []
    seen = set()
    for val in results:
        try:
            norm = str(round(float(val), 3))
        except:
            norm = val
        if norm not in seen:
            seen.add(norm)
            final.append(norm)

    return sorted(final)

def extract_exact_metals(text, metal_list):
    text_lower = text.lower()
    found_metals = []

    for metal in metal_list:
        metal_clean = metal.strip().lower()
        if not metal_clean:
            continue

        # Escape all regex special characters
        pattern = re.escape(metal_clean)

        # Use a raw substring search instead of word boundaries
        if re.search(pattern, text_lower):
            if metal_clean == 'or':
                        continue
            found_metals.append(metal.strip())

            # Remove duplicates while preserving order
            found_metals = list(dict.fromkeys(found_metals))

            # Filter out metals that are substrings of others in the found list
    filtered_metals = []
    for metal in found_metals:
        if not any(
            other != metal and metal.lower() in other.lower()
            for other in found_metals
        ):
            filtered_metals.append(metal)

    return filtered_metals

def remove_substrings(lst):
    lst_sorted = sorted(lst, key=len, reverse=True)
    result = []

    for item in lst_sorted:
        if not any(item in existing for existing in result):
            result.append(item)
    return result

def extract_before_substring(text, word, stop_words):
    # Get text before the gemstone word, stopping at diamond keyword if found
    idx = text.find(word)
    if idx == -1:
        return ''
    before = text[:idx]
    for stop_word in stop_words:
        stop_idx = before.lower().rfind(stop_word.lower())
        if stop_idx != -1:
            before = before[stop_idx + len(stop_word):]
    return before

def extract_after_substring(text, word, stop_words, carat_words):
    idx = text.find(word)
    if idx == -1:
        return ''
    after = text[idx + len(word):]
    for stop_word in stop_words:
        stop_idx = after.lower().find(stop_word.lower())
        if stop_idx != -1:
            after = after[:stop_idx]
    return after

def extract_gemstone_carat(text, gemstones, carat_words, diamond_words):
    results = {}

    text_lower = text.lower()

    carat_unit = r'(?:' + '|'.join(map(re.escape, carat_words)) + r')'
    range_pattern = re.compile(rf'(\d+(?:\.\d+)?)\s*(?:至|-|~|to)\s*(\d+(?:\.\d+)?)\s*{carat_unit}', re.IGNORECASE)
    single_pattern = re.compile(rf'(\d+(?:\.\d+)?)\s*{carat_unit}', re.IGNORECASE)

    for gemstone in gemstones:
        if gemstone.lower() not in text_lower:
            continue

        before_sub = extract_before_substring(text, gemstone, diamond_words)
        after_sub = extract_after_substring(text, gemstone, diamond_words, carat_words)
        combined_sub = before_sub + " " + after_sub

        match = range_pattern.search(combined_sub)
        if match:
            results[gemstone] = f"{match.group(1)} , {match.group(2)}"
            continue

        match = single_pattern.search(combined_sub)
        if match:
            results[gemstone] = match.group(1)
        else:
            results[gemstone] = None

    return results

def clean_case_insensitive_and_substrings(d):
    seen = {}
    for key, value in d.items():
        lower_key = key.lower()
        if lower_key not in seen:
            seen[lower_key] = (key, value)
    deduped = {orig_key: val for orig_key, val in seen.values()}

    final_result = {}
    keys = list(deduped.keys())

    for i, key in enumerate(keys):
        is_substring = False
        for j, other_key in enumerate(keys):
            if i != j and key.lower() in other_key.lower():
                is_substring = True
                break
        if not is_substring:
            final_result[key] = deduped[key]

    return final_result


def parse_material_data(html_content, description, data, materials_data, region,res_url):
    """
    Parses the material-related information from HTML content and updates the provided data dictionary.
    """

    metal_lists = []
    gemstone=[]
    color_keywords=[]
    sub_categorys_list=[]

    stones=materials_data.get('stones',{})
    for stone in stones:
        for item in stones[stone]:
            gemstone.append(item)

    metals = materials_data.get('metals', {})
    for metal in metals:
        for item in metals[metal]:
            metal_lists.append(item)


    colors = materials_data.get('colors', {})
    for color in colors:
        for item in colors[color]:
            color_keywords.append(item.lower().strip('gold'))

    sub_categorys = materials_data.get('sub_category', {})
    for sub_category in sub_categorys:
        for item in sub_categorys[sub_category]:
            sub_categorys_list.append(item)

    try:
        matal_lists_lower = [m.strip().lower() for m in metal_lists]
        all_metal_string=''

        try:
            material_data = html_content.xpath("//meta[@property='og:description']/@content")[0]
            all_metal_string+=material_data
        except:
            material_data=''
        try:
            material_data = html_content.xpath("//title/text()")[0]
            all_metal_string+=material_data
        except:
            material_data=''
        try:
            all_metal_string+=description
        except:
            pass

        filtered=extract_exact_metals(description,matal_lists_lower)
        filtered=remove_substrings(filtered)


        material_data_list = [
            i for i in filtered
            if (i == '鉑金' or len(i) > 2)
               and (region in ('fr', 'ch') or not str(i).startswith('or'))
        ]
        # extract diamond data

        diamond_words = ["钻石"]

        diamond_words_normalized = set(m.strip().lower() for m in diamond_words)

        escaped_diamond_words = [re.escape(m) for m in diamond_words_normalized]

        patterns = r'(' + '|'.join(escaped_diamond_words) + r')'

        def extract_diamonds(text):
            return re.findall(patterns, text.lower(), flags=re.IGNORECASE)

        diamonds_found = list(set(extract_diamonds(all_metal_string)))
        diamond_flag = bool(diamonds_found)

        # extract diamond carat data

        daimond_carat_sizes = extract_all_diamond_carats1(description, diamond_words)
        daimond_carat_sizes1 = list(
            filter(
                lambda x: str(x).strip() not in ('0', '00', '0.0', '00.0'),
                daimond_carat_sizes
            )
        )
        daimond_carat_sizes=[]
        for i in daimond_carat_sizes1:
            if ',' in i:
                element=i.split(',')[0].strip()
                if element=='0' or element==0:
                    pass
                else:
                    daimond_carat_sizes.append(i)
            else:
                daimond_carat_sizes.append(i)

        # extract color

        color_keywords = sorted(set(color_keywords), key=lambda x: -len(x))

        def extract_base_colors_from_list(text_list, color_keywords):
            try:
                # Sort color keywords by descending length to prioritize longer matches
                color_keywords = sorted(set(color_keywords), key=lambda x: -len(x))
                color_keywords_lower = [c.strip().lower() for c in color_keywords]
                pattern = r'\b(' + '|'.join(re.escape(color) for color in color_keywords_lower) + r')\b'

                all_matches = []

                for text in text_list:
                    matches = re.findall(pattern, text.lower(), flags=re.IGNORECASE)
                    all_matches.extend(matches)

                # Return lowercase, unique, sorted base colors
                return sorted(set(all_matches))
            except Exception:
                return []

        def extract_base_colors_from_list1(text_list, color_keywords):
            try:
                # Sort by descending length (longer matches first)
                color_keywords = sorted(set(color_keywords), key=lambda x: -len(x))

                # Lowercase and strip keywords for matching
                color_keywords_norm = [c.strip().lower() for c in color_keywords]

                all_matches = set()

                for text in text_list:
                    text_norm = text.lower()
                    for kw in color_keywords_norm:
                        if kw and kw in text_norm:
                            all_matches.add(kw)

                # Return sorted unique matches
                return sorted(all_matches)
            except Exception:
                return []

        # color extract from the metal
        found_colors = extract_base_colors_from_list(material_data_list,color_keywords)
        if found_colors:
            found_colors=clean_and_deduplicate_strings(found_colors)
        if not found_colors:
            found_colors=extract_base_colors_from_list1(material_data_list,color_keywords)
        if found_colors:
            found_colors=clean_and_deduplicate_strings(found_colors)

        carat_units = ["克拉"]
        gemstone_lst1 = extract_gemstone_carat(description, gemstone,carat_units, diamond_words)
        gemstone_lst1=clean_case_insensitive_and_substrings(gemstone_lst1)
        gemstone_lst=[]
        for key_,val in gemstone_lst1.items():
            if val in daimond_carat_sizes:
                gemstone_lst.append({key_:None})
            else:
                gemstone_lst.append({key_: val})

        try:
            size_xpaths = [
                "//div[@class='pdp_size']//div[contains(@class, 'swiper-slide')]//span/text()"
            ]

            sizes = []
            for xpath in size_xpaths:
                texts = html_content.xpath(xpath)
                sizes = [re.sub(r'\s+', '', text) for text in texts if text.strip().replace("Notifywhenavailable",'')]

                if sizes:
                    break

            # if not size_list:
            if not sizes:
                size_list=[]
            else:
                size_list=sizes
        except:
            size_list=[]

        if size_list:
            size_units_flat = [
                "mm", "cm", "in","英寸","英吋","インチ","치",
            ]
            size_list=extract_size_unit(size_list,size_units_flat)

        if daimond_carat_sizes:
            diamond_flag=True


        gemston=remove_colors_from_keys(gemstone_lst,color_keywords)

        result = {
            "size": list(set(size_list)),
            "material": material_data_list,
            "diamonds": diamond_flag,
            "diamond_carats": daimond_carat_sizes,
            "gemstone": gemston,
            'color':found_colors
        }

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
        soup = BeautifulSoup(response.text, "lxml")
        html_content = etree.HTML(str(soup))

        try:
            description=extract_description(html_content).removesuffix(" Read Less")
        except:
            description=''


        try:
            description1=extract_description1(html_content)
        except:
            description1=''


        try:
            description2=extract_description2(html_content)
        except:
            description2=''

        try:
            structured_data_script = html_content.xpath('//script[contains(text(), "Product") and contains(text(), "@type")]/text()')
            structured_data = json.loads(structured_data_script[0]) if structured_data_script else {}
            if type(structured_data)==list:
                structured_data=structured_data[0]
        except Exception as e:
            logging.error(f"Failed to extract or parse structured product JSON: {e}")
            structured_data = {}

        # Extract price
        try:
            price=extract_price(html_content,structured_data)
            if type(price) == list:
                price = price[0].replace('\xa0', '').strip()
            elif ', ' not in price and price:
                price = str(int(float(price)))
            if not price:
                price = 'N/A'
        except Exception as e:
            price = 'N/A'


        if not price or price==0:
            price='N/A'
            logger.error(f"Price Not Found : ", exc_info=True)
        if price=='1' or price==1:
            price='N/A'


        # Extract currency
        try:
            # currency=extract_currency(html_content,structured_data)
            match = re.search(r'"currencyCode"\s*:\s*"([^"]+)"', response.text)
            if match:
                currency = match.group(1)
            else:
                currency=''
            if not currency:
                currency = 'N/A'
        except Exception as e:
            logging.error(f"Failed to extract currency: {e}")
            currency = "N/A"

        if currency=='N/A':
            if '.cn' in response.url:
                currency='CNY'

        try:
                product_name=html_content.xpath(
                    "//h1[@class='item-info__name heading-1']//text() | " 
                    "//div[@class='pdp_sticky sticky_ie']/div[1]/text()"
                )
                if product_name:
                    product_name=product_name[0]
                    product_name=clean_string(product_name)
                else:
                    product_name='N/A'
        except Exception as e:
                logger.error(f"Product Name (Title) Not Extract : {e}", exc_info=True)
                product_name='N/A'

        if not product_name:
            product_name = 'N/A'

        # Subcategory
        try:
            sub_category_script = html_content.xpath('//script[contains(text(), "sub_category")]/text()')
            if sub_category_script:
                match = re.search(r'"sub_category":"([^"]+)"', sub_category_script[0])
                sub_category_ = match.group(1) if match else "other"
            else:
                sub_category_ = "other"
                product_name_1 = " ".join(html_content.xpath('//div[@class="description-product"]/p[@class="u-blue has-fade-out"]/text()'))+product_name
                for sub_cat in materials_data['sub_category'][region]:
                    if sub_cat.lower() in product_name.lower():
                        sub_category_ = sub_cat
                        break
                    elif "戒指" in product_name_1:
                        sub_category_ = "戒指"
                        break
            if not sub_category_ or sub_category_=='other':
                    for sub_cat in materials_data['sub_category'][region]:
                        if sub_cat.lower() in description+description1+description2.lower():
                            sub_category_ = sub_cat
                            break

        except Exception as e:
            logging.error(f"Failed to extract subcategory: {e}")
            sub_category_ = "other"

        if sub_category_=='other' or sub_category_=="Other" or not sub_category_:
            sub_category_=extract_sub_category_backend(html_content,materials_data,region)

        # Product URL
        try:
            product_url = html_content.xpath('//link[@rel="canonical"]/@href')
            try:
                product_url = product_url[0].strip() if product_url else structured_data.get('offers',{}).get('url', '')
            except:
                product_url = product_url[0].strip() if product_url else structured_data.get('offers', {})[0].get('url','')
            if not product_url.startswith('https://www'):
                product_url = response.url.split('&url=')[-1].strip()
        except Exception as e:
            logging.error(f"Failed to extract product URL: {e}")
            product_url = structured_data.get('url', '')

        # Extract Product image

        product_image_url=''
        try:
                xpaths=[
                    "//div[@id='pdp_kv_img']/img/@src"
                ]
                for xpath in xpaths:
                    image = html_content.xpath(xpath)
                    if image:
                        if type(image)==str:
                            product_image_url=image
                            break
                        else:
                            product_image_url = image[0]
                            break
        except:
            product_image_url=''

        try:
            if not product_image_url or len(product_image_url) == 1:
                try:

                    product_image_url = structured_data.get('image', '')
                    if type(product_image_url)==list:
                        product_image_url=product_image_url[0]
                except:
                    product_image_url = ''
        except:
            product_image_url=''

        if product_image_url:
            if product_image_url.startswith('/content'):
                main_url = 'https://www' + response.url.split('www')[1].strip().split('/')[0]
                product_image_url=main_url+product_image_url
            product_image_url=product_image_url.split('.scale')[0]

        if not product_image_url:
            product_image_url='N/A'
            logger.error(f"Product Image Not Extract : ")
        if product_image_url.count('/')<=3:
            product_image_url = 'N/A'

        # extract the product code
        product_code=''
        try:
            product_code_xpath = [
                "//div[contains(text(),'编号：')]/span/text()",
                "//span[contains(text(),'Ref.') or contains(text(),'제품 번호') or contains(text(),'作品編號')]//following-sibling::span//text()",
                "//p[contains(text(),'REF.') or contains(text(),'品番')]//following-sibling::span//text()"
            ]
            for xpath in product_code_xpath:
                product_code = html_content.xpath(xpath)
                if product_code:
                    break
        except:
            product_code = ''

        if product_code:
            if type(product_code)==list:
                product_code=product_code[0]

        if product_code or type(product_code)!=list:
            product_code=clean_string(product_code)

        if not product_code:
                product_code='N/A'
                logger.error(f"Product Code not found")

        lng=html_content.xpath('//html/@lang')[0] if html_content.xpath('//html/@lang') else None
        if lng:
            lng=lng.split('-')[0]

        if not price or price=='N/A' or price==0 or price=="0":
            currency='N/A'
            price='N/A'
        else:
            try:
                price=str(int(float(price)))
            except:
                pass

        if price==0 or price=='0':
            price='N/A'

        if product_image_url.endswith("missing.jpg"):
            return ''

        if not product_name or product_name=='N/A':
            return ''

        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'CARTIER',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': lng,
            'product_url': product_url,
            'product_name': product_name.replace('#',''),
            'product_code': product_code,
            'price': price.split('.')[0],
            'currency': currency,
            'subcategory': sub_category_.replace('earrings', 'earring').replace('bracelets', 'bracelet'),
            'product_image_url': product_image_url,
            'product_description_1': description,
            'product_description_2': description1,
            'product_description_3': description2,
        }

        # Parse materials and queue the result
        try:
            temp_metal=' '.join(html_content.xpath("//div[@class='pdp_sticky sticky_ie']/div[2]/text()"))
        except:
            temp_metal=''
        try:
            parse_material_data(html_content, str(description+description1+description2+product_name+temp_metal), data, materials_data, region,response.url)
        except Exception as e:
            logger.warning(f"Material parsing failed: {e}", exc_info=True)

        # Push to output queue
        data_queue.put(data)
        logger.info("Product data parsed and added to queue.")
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
    api_url = f"https://api.scrape.do/?token={token}&url={link}"

    args = {
        "url": api_url,
        "headers": headers,
        "method": "GET",
        "data": None,
        "cookies": cookies,
        "use_impersonate": True,
        "proxies": None

            }

    response=''
    retring=0
    while retring<5:
        retring+=1
        response = crawl_obj.fetch_page(**args)
        if (response.url).endswith('errors/404.html'):
            continue
        if not response or  len(response.text)<20000:
            time.sleep(random.randint(0,3))
            continue
        break

    if response and len(response.text) >= 20000:
        product_code = parse_data(response, materials_data, region)
        page_hash = str(region) + "_" + str(product_code)
        crawl_obj.pagesave(response, platform, region, page_hash, "pdp")
        logger.info("Processing completed for URL:", api_url)
    else:
        logger.error(f"% retries failed for URL : {link}")
        response = ''
        retring = 0
        while retring < 5:
            time.sleep(random.randint(0, 2))
            retring += 1

            response = crawl_obj.fetch_page(**args)
            if (response.url).endswith('errors/404.html'):
                continue
            if not response or len(response.text) < 20000:
                time.sleep(random.randint(0, 3))
                continue
            break

        if response and len(response.text) >= 20000:
            product_code = parse_data(response, materials_data, region)
            page_hash = str(region) + "_" + str(product_code)
            crawl_obj.pagesave(response, platform, region, page_hash, "pdp")
            logger.info("Processing completed for URL:", api_url)
        else:
            missing_url.append(link)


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
