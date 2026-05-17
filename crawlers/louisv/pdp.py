import urllib
from pathlib import Path
import datetime
import json
import concurrent.futures
from queue import Queue
import os
import logging
import argparse
from dotenv import load_dotenv
from parsel import Selector
import sys
# Add the project root directory to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from helper_crawler.scrap_logger import ScrapperLogger
from helper_crawler.utils import Crawler, cwd
import re

load_dotenv()

#Parsing the arguments
parser = argparse.ArgumentParser(description="Scrape product links from Louis Vuitton.")
parser.add_argument("--platform", required=True, help="Brand Name (e.g., 'Louis Vuitton')")
parser.add_argument("--region", required=True, help="Region code (e.g., 'cn')")
parser.add_argument("--con_threads", required=True, help="Concurrent Threads (e.g., 5)")
args = parser.parse_args()

# Configure logging
logger = ScrapperLogger(script_name=args.platform, region=args.region)
crawl_obj=Crawler(platform=args.platform, region=args.region)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

data_queue = Queue()

def parse_material_data(html_content, description, data, materials_data, region,product_code,read_flag,language,link,product_name):
    result = {
        "color":[],
        "size": [],
        "material": [],
        "diamonds": False,
        "diamond_carats": [],
        "gemstone": [],
    }
    if region=='cn':
        try:
            html_content = html_content
            size = html_content.xpath(
                "//span[contains(@class,'lv-product-variation-badges__item-name')]/text()").getall()
            result["size"]=size
            main_content = html_content.xpath("//div[@class='lv-product-seo-details']//ul/li/text()").getall()

            try:
                result["material"] = []
                my_material = materials_data["metals"]
                Material_text = main_content
                materials=[]
                for my in my_material:
                    my = str(my).split()
                    for my1 in my:
                        my1 = str(my1).strip().lower()
                        for md in Material_text:
                            md = ''.join(md).strip()
                            mdl = md.lower()
                            if my1 in mdl:
                                materials.append(str(md).strip())
                                break
                        if materials:
                            break
                    if materials:
                        break
                result["material"] = materials
            except:
                logger.warning("Material not found")
            try:
                diamond_keywords = [
                    "diamond", "diamonds",
                    "diamant", "diamants",
                    "diamante", "diamantes",
                    "бриллиант", "бриллианты",
                    "ダイヤモンド",
                    "钻石", "鑽石",'颗钻石',
                    "diamantti",
                    "diamantul",
                ]
                d_text = main_content

                for dd in d_text:
                    try:
                        normalized_dd = dd

                        if any(word in normalized_dd for word in diamond_keywords):
                            result["diamonds"] = True
                        else:
                            continue
                        carat_patterns = [
                            r'~([\d,.]+)\s*?ct',
                            r'(\d+\.\d+)\s*ct',
                            r'(\d+,\d+)\s*ct',

                            r'~([\d,.]+)\s*?carat',
                            r'(\d+\.\d+)\s*carat',
                            r'(\d+,\d+)\s*carat',

                            r'~([\d,.]+)\s*?克拉',
                            r'(\d+\.\d+)\s*克拉',
                            r'(\d+,\d+)\s*克拉',

                            r'约\s*(\d+\.\d+)\s*克拉',
                            r'约(\d+,\d+)\s*克拉',
                            r'约(\d+)\s*克拉',

                        ]

                        carats=[]
                        for pattern in carat_patterns:
                            for dd in d_text:
                                match = re.findall(pattern, dd)
                                if match:
                                    carats.append(''.join(match).strip())

                        carats = list(set(carats))
                        result["diamond_carats"] = carats
                        if not result["diamond_carats"]:
                            result["diamond_carats"] = []

                        break

                    except Exception as e:
                        result["diamond_carats"] = []

            except Exception as e:
                result["diamonds"] = False
                result["diamond_carats"] = []
            try:
                gemstone_content=main_content
                for mat in materials_data["stones"]:
                    for Gems in gemstone_content:
                        gemstone=Gems.strip()
                        if mat in gemstone:
                            Gemstone_data = []
                            gdata = {str(mat).strip().capitalize(): None}
                            if gdata:
                                Gemstone_data.append(gdata)
                            result['gemstone'] = Gemstone_data

                            break
                        else:
                            result['gemstone'] = []
            except:
                logger.warning("gemstone is not available")
            try:
                desc_json = html_content.xpath("//script[@type='application/ld+json']/text()").get()
                desc_json = json.loads(desc_json)
                try:
                    result["color"]=desc_json["color"]
                except:
                    result["color"]=[]

            except:
                logger.error("Material not found")
            data.update(result)
        except Exception as e:
            logger.error(str(e))

    else:
        try:
            try:
                if read_flag ==True:
                    html_content = html_content
                try:
                    Rows = html_content[0]['detailedDescription']
                    if '<ul>' in Rows and '</ul>' not in Rows:
                        Rows = Rows + '</ul>'
                        Rows = str(str(Rows).split('</ul>')[0]).strip() + '</ul>'
                        Description_Text = Selector(Rows)
                    elif '</ul>' not in Rows:
                        Description_Text = str(re.sub(r'<.*?>', ' ', str(Rows).strip())).strip()
                    else:
                        Rows = str(str(Rows).split('</ul>')[0]).strip() + '</ul>'
                        Description_Text = Selector(Rows)
                except Exception as e:
                    Description_Text = ''

                try:
                    my_gemstones = [g.lower().strip() for g in materials_data["stones"][region]]
                    minmaterial = html_content[0].get('mainMaterial', '').strip()

                    gemstone_set = set()
                    if minmaterial:
                        minmaterial_clean = minmaterial.lower().replace('-', ' ')
                        for gem in my_gemstones:
                            if gem in minmaterial_clean:
                                gemstone_set.add(gem)

                    for gem in my_gemstones:
                        if gem in product_name.lower():
                            gemstone_set.add(gem)

                    description_gems = html_content[0].get('detailedDescription', '')

                    for gem in my_gemstones:
                        if gem in description_gems.lower():
                            gemstone_set.add(gem)

                    Gemstone_data = []

                    # Pattern to extract (gemstone + X克拉)
                    matches = re.findall(r'([\u4e00-\u9fffA-Za-z\-]+)[：:，, ]+.*?(\d+(?:\.\d+)?)\s*克拉',
                                         description_gems)
                    carat_map = {name.strip(): weight.strip() for name, weight in matches}

                    for gem in gemstone_set:
                        title_gem = gem.title()
                        matched_carat = None
                        for name, carat in carat_map.items():
                            if gem in name.lower():
                                matched_carat = f"{carat} 克拉"
                                break
                        Gemstone_data.append({title_gem: matched_carat})

                    if len(Gemstone_data) > 1:
                        Gemstone_data = [
                            g for g in Gemstone_data
                            if list(g.keys())[0].strip().lower() not in ['mother of pearl', 'mother-of-pearl']
                        ]

                    gem_keys = [list(g.keys())[0] for g in Gemstone_data]
                    to_remove = set()

                    for i in range(len(gem_keys)):
                        for j in range(len(gem_keys)):
                            if i != j:
                                key_i = gem_keys[i].lower()
                                key_j = gem_keys[j].lower()
                                if key_i in key_j and len(key_i) < len(key_j):
                                    to_remove.add(i)
                                elif key_j in key_i and len(key_j) < len(key_i):
                                    to_remove.add(j)

                    Gemstone_data = [
                        Gemstone_data[i] for i in range(len(Gemstone_data)) if i not in to_remove
                    ]

                    result['gemstone'] = Gemstone_data


                except Exception as e:
                    logger.error(f"Error processing gemstone extraction: {e}")
                    result['gemstone'] = []

                result["material"] = []
                first = None
                matched=None
                try:
                    my_material = [m.lower().strip() for m in materials_data["metals"][region]]
                    try:
                        Row_Description = Description_Text.xpath('//ul//li//text()').getall()

                    except:
                        Row_Description=Description_Text
                        if not Row_Description or Row_Description in ["", [], None]:
                            try:
                                my_materials = [m.lower().strip() for m in materials_data["metals"][region]]
                                matched_materials = []

                                for metal in my_materials:
                                    if metal in product_name.lower():
                                        matched_materials.append(metal)

                                result["material"] = list(set(matched_materials)) if matched_materials else []
                            except Exception as e:
                                logger.error("Error while extracting from name due to missing Row_Description:", e)
                                result["material"] = []


                    if '</ul>' not in str(Row_Description):
                        if '-' not in Row_Description[0]:
                            if "Idylle Blossom Twist Bracelet," in str(Row_Description[0]):
                                Material_text = str(Row_Description[1]).split(' ')
                            elif "Dentelle Medallion" in product_name:
                                Material_text = str(Row_Description[1]).split(' ')
                            elif "Length:" in str(Row_Description[0]):
                                Material_text = str(Row_Description[2]).split(' ')

                            elif '3-gold' in link or '3-ors' in link:

                                first_three = [desc.lower().strip() for desc in Row_Description[:3]]

                                matched = []

                                for desc in first_three:

                                    found = None
                                    metal=''

                                    for metal in my_material:

                                        if desc.startswith(metal) or f" {metal} " in f" {desc} ":
                                            found = desc

                                            break

                                    if found:
                                        matched.append(found.strip())

                                if len(matched) == 3:

                                    Material_text = matched

                                else:

                                    first = Row_Description[0].lower().strip().replace('素材：','')
                                    Material_text = first.split(' ')

                            else:
                                Material_text = str(Row_Description[0]).split(' ')
                        else:
                            Material_text=''
                            if "Standard sizes" in str(Row_Description[0]):
                                Material_text = str(Row_Description[1]).split(' ')
                            elif "Length:" in str(Row_Description[0]):
                                Material_text = str(Row_Description[2]).split(' ')
                            elif '3-gold' in link or '3-ors' in link:
                                first_three = [desc.lower().strip() for desc in Row_Description[:3]]
                                matched = []
                                for desc in first_three:
                                    found = None
                                    for metal in my_material:
                                        if desc.startswith(metal) or f" {metal} " in f" {desc} ":
                                            found = desc
                                            break

                                    if found:
                                        matched.append(found.strip())

                                if len(matched) == 3:
                                    Material_text = matched
                                else:
                                    first = Description_Text.lower().strip().replace('素材：', '')
                                    Material_text = first.split('-')
                    else:
                        try:
                            Material_text = Description_Text.xpath('//ul//li//text()').getall()
                        except:
                            Material_text=Description_Text
                    materials=[]
                    if isinstance(Row_Description,str):
                        Material_text=Row_Description.split()
                    else:
                        Material_text=Material_text
                    if region == 'fr':
                        for my in my_material:
                            for md in Material_text:
                                md = ' '.join(Material_text).strip()
                                if my in md.lower():
                                    materials.append(my)

                        unique_materials = materials[:]
                        to_remove = set()

                        for uniq in range(len(unique_materials)):
                            for uni in range(len(unique_materials)):
                                if uniq != uni and unique_materials[uniq] in unique_materials[uni]:
                                    if len(unique_materials[uniq]) < len(unique_materials[uni]):
                                        to_remove.add(unique_materials[uniq])

                        final_materials = [m for m in unique_materials if m not in to_remove]
                        if 'lockit' in link:
                            result["material"] = ['Silver']
                        else:
                            result['material'] = list(set(final_materials)) if final_materials else []

                    else:
                        for my in my_material:
                            my = str(my).split()
                            for my1 in my:
                                my1 = str(my1).strip().lower()
                                for md in Material_text:
                                    md = ''.join(md).strip()
                                    mdl = md.lower()
                                    if mdl in my1 or my1 in mdl:
                                        full_materials=(str(" ".join(Material_text)).strip())
                                        if "<html>" in full_materials or "and" in full_materials or "(Ag925)" in full_materials:
                                            pattern = [r"<li>(.*?)</li>", r"<html><body><ul>([^,]*?)(?:,| and |</li>)",r'((?:Yellow|Pink|White)(?:\s+and\s+(?:Yellow|Pink|White))?\s+Gold\s*\(\s*\d+\s*kt\s*\))',r'([A-Za-z]+ [Gg]old\s*\(\s*\d+\s*kt\s*\))', r'([A-Za-z]+ [Ss]ilver\s*\(Ag925\))',r"<html><body><ul><li>([^,]*?)(?:,| and |</li>)"]
                                            material_from_full=""
                                            for ptn in pattern:
                                                material_from_full= re.search(ptn, full_materials)
                                                if material_from_full:
                                                    try:
                                                        material_from_full= material_from_full.group(1).strip().replace("<li>","")
                                                        materials.append(material_from_full.replace('\xa0'," "))
                                                        break
                                                    except:
                                                        material_from_full=material_from_full.group(0).strip()
                                                if materials:
                                                    break
                                            if not material_from_full:
                                                materials.append(full_materials.replace('\xa0'," "))
                                            else:
                                                try:
                                                    if len(str(material_from_full))>len(Material_text[1]):
                                                        materials.append(Material_text[1])
                                                    else:
                                                        materials.append(material_from_full.replace('\xa0', " "))
                                                except:
                                                    materials.append(material_from_full.replace('\xa0'," "))
                                        else:
                                            pattern = r'(Or\s+\w+\s*\(\s*18\s*kt\s*\))|([^\s、,()]+?\s*ゴールド\s*\(\s*18\s*[kK][tT]\s*\))'

                                            pattern_material=re.search(pattern,full_materials)
                                            if pattern_material:
                                                full_materials = pattern_material.group(0).strip()
                                                materials.append(full_materials.replace('\xa0'," "))
                                            else:
                                                materials.append(full_materials.replace('\xa0'," "))

                                if materials:
                                    break
                            if materials:
                                break
                        cleaned_materials=[]
                        material_translation = {
                            'en': 'Silver',
                            'fr': 'Silver',
                            'ko': '실버',
                            'zh': '银',
                            'jp': 'シルバー',
                            'de': 'Silber',
                            'es': 'Plata'
                        }

                        if len(materials) > 1:
                            if len(str(materials[0])) > len(str(materials[1])):
                                materials.remove(materials[1])
                            else:
                                materials.remove(materials[0])
                        for mat in materials:
                            if '<html>' in str(mat):
                                materials.remove(mat)
                                continue
                            if '素材' in str(mat):
                                mat = mat.replace("素材", "")
                            if '：' in str(mat):
                                mat=mat.replace('：','')
                            if '、ピンク マザー･オブ･パール、ダイヤモンド' in str(mat):
                                mat=mat.replace('、ピンク マザー･オブ･パール、ダイヤモンド','')
                            if ' 및 다이아몬드' in str(mat):
                                mat = mat.replace(' 및 다이아몬드', "")
                            if '寶石細節' in str(mat):
                                mat=mat.replace('、金綠柱石和鑽石   寶石細節： 一顆金綠柱石重16.99克拉，階梯形切割冠部和底部；178顆DEF VVS級鑽石共重5.1克拉   K金重量： 30克','')
                            if '可刻上個人化的日期' in str(mat):
                                mat=mat.replace('1顆FG VVS級鑽石重0.05克拉   可刻上個人化的日期   可當手鏈吊飾或項鏈吊墜佩戴','')
                                mat=mat.strip()
                            if 'FG VVS' in str(mat) or '長度' in str(mat):
                                mat=mat.split(' ')
                                mat=mat[0].strip('及鑽石')
                            if '鑽石' in str(mat):
                                mat = re.split(r'[、,，]', mat)
                                mat=mat[0]
                            if '、ダイヤモンド' in str(mat):
                                mat=mat.replace('、ダイヤモンド','')
                            if '、アマゾナイト' in str(mat):
                                mat=mat.replace('、アマゾナイト','')
                            if region == 'kr':
                                kr_pattern = r'([\uac00-\ud7af\sA-Za-z]+?\(\s*\d+\s*[kK][tT]\))'
                                match2 = re.search(kr_pattern, mat)
                                if match2:
                                    mat = match2.group(1).strip()

                            pttn = [
                                r'([A-Za-z]+ gold\s*750\/1000)',
                                r'([A-Za-z]+ [Gg]old\s*\(\s*\d+\s*kt\s*\))',
                                r'(Yellow|Pink|White|Rose)\s+gold'
                            ]
                            for pt in pttn:
                                mtrl = re.search(pt, str(mat))
                                if mtrl:
                                    if '750/1000' == mtrl.group(1).strip():
                                        mat= mtrl.group(0).strip()+" "+mtrl.group(1).strip()
                                        cleaned_materials.append(mat)
                                    else:
                                        mat = mtrl.group(0).strip()
                                        cleaned_materials.append(mat)
                                    break

                            cleaned_materials.append(
                                mat.replace(', 오닉스 및 다이아몬드', '')
                                .replace('길이: 70 cm', '')
                                .replace(', 말라카이트 및 다이아몬드', '')
                            )

                        try:
                            if not cleaned_materials:
                                try:
                                    my_materials = [m.lower().strip() for m in materials_data["metals"][region]]
                                    matched_materials = []
                                    for metal in my_materials:
                                        if metal in product_name.lower():
                                            if metal=='pink gold':
                                                matched_materials.append('Pink gold (18kt)')
                                            else:
                                                matched_materials.append(metal)

                                    if 'lockit' in link:
                                        material_value = material_translation.get(language, 'Silver')
                                        result["material"] = [material_value]
                                    else:
                                        result["material"] = list(set(matched_materials)) if matched_materials else []
                                except Exception as e:
                                    logger.error("Error while extracting from name:", e)
                                    result["material"] = []

                            else:
                                list_first_material = []
                                if '3-gold' in link and first is not None:
                                    match = re.search(r"([a-z,\s]+gold\s*\(.*?\))", first.lower(), re.IGNORECASE)
                                    if match:
                                        cleaned_first = match.group(1).strip()
                                        list_first_material.append(cleaned_first)
                                        result['material'] = list(set(list_first_material))
                                    else:
                                        list_first_material.append(first)
                                        result['material']=list_first_material

                                elif '3-gold' in link and matched is not None:
                                    result['material']=matched
                                else:
                                    if len(cleaned_materials) == 1 and '750/1000' in cleaned_materials[0].lower():
                                        combined = cleaned_materials[0].lower()
                                        extracted_materials = [match.strip() for match in re.findall(r'\b[\w\s]+?750/1000', combined)]
                                        if cleaned_materials[0].startswith("750/1000") or '(750/1000)' in cleaned_materials[0]:
                                            result["material"] = cleaned_materials
                                        else:
                                             result["material"] = list(set(extracted_materials))
                                    else:
                                        if 'lockit' in link:
                                            material_value = material_translation.get(language,'Silver')
                                            result["material"] = [material_value]

                                        else:
                                            cleaned_materials = list(
                                                set(cleaned_materials))  # Remove exact duplicates first
                                            to_remove = set()

                                            for i in range(len(cleaned_materials)):
                                                for j in range(len(cleaned_materials)):
                                                    if i != j:
                                                        mat1 = cleaned_materials[i]
                                                        mat2 = cleaned_materials[j]
                                                        if mat1 in mat2:
                                                            # If mat1 is a substring of mat2, mark the shorter one for removal
                                                            if len(mat1) < len(mat2):
                                                                to_remove.add(mat1)
                                                            elif len(mat2) < len(mat1):
                                                                to_remove.add(mat2)

                                            # Remove marked items
                                            final_materials = [m for m in cleaned_materials if m not in to_remove]
                                            result["material"] = final_materials

                        except Exception as e:
                            logger.error("Unhandled error while processing material:", e)
                            result["material"] = []
                except Exception as e:
                    logger.error(str(e))

                try:
                    diamond_keywords = [
                        "diamond", "diamonds",
                        "Diamonds","Diamonds,","Diamond",
                        "diamant", "diamants","Diamants",
                        "diamante", "diamantes",
                        "бриллиант", "бриллианты",
                        "ダイヤモンド",
                        "钻石", "鑽石",
                        "diamantti",
                        "diamantul",'다이아몬드',
                    ]
                    if isinstance(Description_Text, str) and Description_Text.strip():
                        d_text = Description_Text.split('-')
                    elif Description_Text:
                        d_text = Description_Text.xpath('//ul//li//text()').getall()
                    else:
                        d_text = []
                    if len(d_text)==0:
                        prod_name = product_name.split(' ')

                        if any(word in prod_name for word in diamond_keywords):
                            result["diamonds"] = True
                        else:
                            result["diamonds"] = False
                    for dd in d_text:
                        try:
                            normalized_dd = dd
                            prod_name=product_name.split(' ')

                            if any(word in normalized_dd for word in diamond_keywords):
                                result["diamonds"] = True
                            elif any(word in prod_name for word in diamond_keywords):
                                result["diamonds"] = True
                            else:
                                continue


                            carats=[]
                            carat_patterns = [
                                r',\s*(\d.\d+)\s*?ct',
                                r'~(\d.\d+)\s*ct',
                                r'(\d.\d+)-ct',
                                r'for\s*(\d)\s*ct',
                                r'(\d.\d+)\s*克',
                                r'約重(\d.\d+)\s*克'
                                r':\s*(\d.\d+)\s*ct',
                                r'~([\d,.]+)\s*?ct',
                                r'~\s*([\d,.]+)\s*?ct',
                                r'~\s*([\d,.\d+]+)\s*?ct',
                                r'~\s*([\d,.]+)\s*?ct',
                                r'~\s*(\d+\.\d+)\s*ct',
                                r'(\d+,\d+)\s*ct',
                                r'(\d+\.\d+)\s*ct',
                                r'~\s*(\d\.\d+)\s*?ct',
                                r'~([\d,.]+)\s*?carat',
                                r'(\d+\.\d+)\s*carat',
                                r'(\d+,\d+)\s*carat',
                                r'~\s*([\d,.]+)\s*?cts',
                                r'~\s*([\d,.\d+]+)\s*?cts',
                                r'~\s*([\d,.]+)\s*?cts',
                                r'~\s*(\d+\.\d+)\s*cts',
                                r'(\d+\.\d+)\s*cts',
                                r'(\d+,\d+)\s*cts',
                                r'개,(\d+)\s*ct',
                                r'개,\s*(\d)ct',
                                r'(\d+\.\d+)\s*carat',
                                r"(\d+,\d)\s*carats?",
                                r"(\d+,\d{1,2})\s*carats?",
                                r'(\d+,\d+)\s*carat',
                                r'(\d+\.\d+)\s*ct',
                                r'(\d+,\d+)\s*ct',
                                r"(\d+,\d{2})(?=ct)"
                                r'(\d+\.\d+)\s*cts',
                                r'(\d+,\d+)\s*cts',
                                r'de\s*(\d+,\d+)\s*carat',
                                r"d'environ\s*(\d+,\d+)\s*carat",
                                r'totalisant\s*(?:environ\s*)?([\d,\.]+)\s*carats?',
                                r'FG-VVS,\s*(\d+)\s*carat',
                                r'計約(\d+\.\d+)\s*ct',
                                r'計約(\d)\s*ct',
                                r'計約(\d+\.\d+)\s*cts'
                            ]
                            for pattern in carat_patterns:
                                for dc in d_text:

                                    normalized_dc=dc
                                    if any(word in normalized_dc for word in diamond_keywords):
                                        match = re.findall(pattern, normalized_dc)
                                        if match:
                                            for m in match:
                                                clean_m = m.strip()


                                                if clean_m.count('.') <= 1:
                                                    carats.append(clean_m)

                            carats = list(set(carats))
                            result["diamond_carats"] =carats
                            if not result["diamond_carats"]:
                                result["diamond_carats"] = []

                            break

                        except Exception as e:
                            result["diamond_carats"] =[]

                except Exception as e:
                    result["diamonds"] = False
                    result["diamond_carats"] = []



                try:
                    size = []
                    sizes = html_content[0]['skus']
                    for s in range(0,len(sizes)):
                        siz = sizes[s]['size']
                        if siz!="NSA" and siz!="SA" and siz!="0M":
                            size.append(siz)

                    if size ==[]:
                        result["size"] = []
                    result["size"] = size
                except Exception as e:
                    logger.error(str(e))
                    result["size"] = []

                try:
                    color = []
                    colors = html_content[0].get('color')

                    if not colors or colors.upper() in ["EARRINGS", "WITHOUT STONE"]:
                        result["color"] = []
                    else:
                        color.append(colors)
                        result["color"] = color

                except Exception as e:
                    result["color"] = []

                data.update(result)

            except Exception as e:

                result["color"] = []
                result["size"] = []
                result["diamonds"] = False
                result["diamond_carats"] = []
        except Exception as e:
            logging.error(f"Error parsing material data: {e}")

def parse_data(response, materials_data, region,read_flag,link_id,target_url,link):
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
        if read_flag == True:
            lang_code = ""

            try:
                split_parts = target_url.split("/products/")[1].split("/")[0]  # e.g., 'eng-us', 'fra-fr'
                lang_code = split_parts.split("-")[0].strip()
                language = lang_code[:2]
            except Exception as e:
                logger.error(f"Could not parse language from URL: {e}")
    except Exception as e:
        language = 'Null'
    if "cn" in region or "louisvuitton.cn" in region:
        try:
            Response_2 = Selector(response.text)
            desc_json=Response_2.xpath("//script[@type='application/ld+json']/text()").get()
            desc_json=json.loads(desc_json)
        except:
            logger.error("json not found",link_id )
        try:
            product_url = desc_json["offers"]["url"]
        except Exception as e:
            product_url = 'Null'
    
        try:
            subc = Response_2.xpath('//*[@class="lv-footer-breadcrumb__item"]//a/text()').getall()
            subc = str(subc[-1]).strip().capitalize()
        except Exception as e:
            subc = Response_2.xpath("//*[@class='lv-footer-breadcrumb__item']/text()").getall()
            subc = str(subc[-2]).strip().capitalize()
            subc = subc if subc else 'NULL'
        try:
            product_name =desc_json["name"]
        except Exception as e:
            product_name = 'Null'
        try:
            product_code = desc_json["sku"]
        except Exception as e:
            product_code = 'Null'

        try:
            price = Response_2.xpath('//span[@class="notranslate"]/text()').get().strip().replace(",","").replace("¥","")
        except Exception as e:
            price = 'Null'

        currency = "CNY"
        if price=="Null":
            currency="Null"

        try:
            product_image_url = []
            media = desc_json["image"]
            for m in range(0, len(media)):
                if media[m]['name'] == 'Worn view':
                    pi_url = media[m]['contentUrl']
                    product_image_url.append(pi_url)
                    break
            if not product_image_url:
                for m in range(0, len(media)):
                    if media[m]['name'] == "Front view":
                        pi_url = media[m]['contentUrl']
                        product_image_url.append(pi_url)
                        break
            if not product_image_url:
                for m in range(0, len(media)):
                    if media[m]['name'] == "Closeup view":
                        pi_url = media[m]['contentUrl']
                        product_image_url.append(pi_url)
                        break
            product_image_url = ''.join(product_image_url).strip()
        except Exception as e:
            product_image_url = 'Null'

        try:
            product_description_1 = desc_json["description"]
        except Exception as e:
            product_description_1 = 'Null'
        data = {
            'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
            'brand': 'LOUIS VUITTON',
            'category': 'JEWELRY',
            'country': region.upper(),
            'language': language,
            'product_url': product_url,
            'product_name': product_name,
            'product_code': product_code,
            'price': price,
            'currency': currency,
            'subcategory': subc,
            'product_image_url': product_image_url,
            'product_description_1': product_description_1,
            'product_description_2': '',
            'product_description_3': ''
        }
        parse_material_data(Response_2, data['product_description_1'], data, materials_data, region, product_code,
                            read_flag,link)
        data_queue.put(data)
    else:
        if read_flag == True:
            lang_code = ""
            try:
                split_parts = target_url.split("/products/")[1].split("/")[0]  # e.g., 'eng-us', 'fra-fr'
                lang_code = split_parts.split("-")[0].strip()
                language = lang_code[:2]
            except Exception as e:
                logger.error(f"Could not parse language from URL: {e}")
                language='NULL'

        try:
            if read_flag is True:
                if isinstance(response, (dict, list)):
                    html_content = response
                else:
                    html_content = json.loads(response)
            else:
                if isinstance(response, (dict, list)):
                    html_content = response
                else:
                    html_content = json.loads(response.text)
            try:
                purl = html_content[0]['url']
                if 'zhs-cn' in purl:
                    product_url = 'https://www.louisvuitton.cn'+ purl
                product_url = 'https://'+str(region)+'.louisvuitton.com'+purl
            except Exception as e:
                product_url = 'N/A'

            try:
                product_name = html_content[0]['name']
            except Exception as e:
                product_name = 'N/A'

            try:
                product_code = html_content[0]['skuId']
            except Exception as e:
                product_code = 'N/A'

            try:
                price = int(html_content[0]['priceRaw'])
            except Exception as e:
                price = 'N/A'


            try:
                currency = html_content[0]['currency']
                if price=="N/A":
                    currency = 'N/A'
            except Exception as e:
                currency = 'N/A'

            try:
                description_subcategory = html_content[0]['detailedDescription']
                sub_cat=materials_data['sub_category'][region]
                subcategory=""

                for sub in sub_cat:
                    if sub.lower() in product_name.lower():
                        subcategory = sub
                        break

                if subcategory == "":
                    for sub in sub_cat:
                        if sub.lower() in description_subcategory.lower():
                            subcategory=sub
                            break
                if subcategory=="Earriings":
                    subcategory="Earrings"
                if subcategory=="":
                    subcategory='other'

            except Exception as e:

                subcategory = 'other'
            try:
                product_image_url = []
                media = html_content[0]['medias']
                for m in range(0,len(media)):
                    if media[m]['name'] == 'Worn view':
                        pi_url = media[m]['url']
                        product_image_url.append(pi_url)

                        break
                if not product_image_url:
                    for m in range(0, len(media)):
                        if media[m]['name'] == "Front view" or media[m]['name'] == link_id:
                            pi_url = media[m]['url']
                            product_image_url.append(pi_url)
                            break
                if not product_image_url:
                    for m in range(0, len(media)):
                        if media[m]['name'] == "Closeup view":
                            pi_url = media[m]['url']
                            product_image_url.append(pi_url)
                            break
                product_image_url = ''.join(product_image_url).strip() if product_image_url else 'N/A'
            except Exception as e:
                logger.error(str(e))
                product_image_url = 'N/A'

            try:
                try:
                    product_description_10 = str(html_content[0]['shortDescription']).strip()
                    product_description_100 = re.sub(r'<.*?>', ' ', str(product_description_10).strip())
                    product_description_100 = ' '.join(product_description_100.split())
                except Exception as e:
                    product_description_100 = ''

                try:

                    product_description_11 = str(html_content[0]['detailedDescription']).strip()
                    product_description_11 = re.sub(r'<.*?>', ' ', str(product_description_11).strip())
                    product_description_11 = ' '.join(product_description_11.split())
                except Exception as e:
                    product_description_11 = ''

                product_description_1 = str(product_description_100) + ' ' + product_description_11
                product_description_1 = str(product_description_1).strip()

                if  not product_description_1:
                    product_description_1 = ''
            except Exception as e:
                product_description_1 = ''

            data = {
                'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
                'brand': 'LOUIS VUITTON',
                'category': 'JEWELRY',
                'country': region.upper(),
                'language': language,
                'product_url': product_url,
                'product_name': product_name,
                'product_code': product_code,
                'price': price,
                'currency': currency,
                'subcategory': subcategory,
                'product_image_url': product_image_url,
                'product_description_1': product_description_1,
                'product_description_2': '',
                'product_description_3': ''
            }
            parse_material_data(html_content, data['product_description_1'], data, materials_data, region,product_code,read_flag,language,link,product_name)
            data_queue.put(data)
            logger.info("Product data parsed and added to queue.")
            return product_code
        except Exception as e:
            logging.error(f"Error parsing data: {e}")

def fetch_product_data(link, token,cookies, headers, materials_data, platform, region):
    regionapi = {
        "us": "https://api.louisvuitton.com/eco-us/lvcom-prodct-dtl-eapi/v2/products/eng-us/product-ids/",
        "uk": "https://api.louisvuitton.com/eco-eu/lvcom-prodct-dtl-eapi/v2/products/eng-gb/product-ids/",
        "au": "https://api.louisvuitton.com/eco-as/lvcom-prodct-dtl-eapi/v2/products/eng-au/product-ids/",
        "sg": "https://api.louisvuitton.com/eco-as/lvcom-prodct-dtl-eapi/v2/products/eng-sg/product-ids/",
        "hk": "https://api.louisvuitton.com/eco-as/lvcom-prodct-dtl-eapi/v2/products/eng-hk/product-ids/",
        "ae": "https://api.louisvuitton.com/eco-eu/lvcom-prodct-dtl-eapi/v2/products/eng-ae/product-ids/",
        "fr": "https://api.louisvuitton.com/eco-eu/lvcom-prodct-dtl-eapi/v2/products/fra-fr/product-ids/",
        "tw": "https://api.louisvuitton.com/eco-as/lvcom-prodct-dtl-eapi/v2/products/zht-tw/product-ids/",
        "jp": "https://api.louisvuitton.com/eco-as/lvcom-prodct-dtl-eapi/v2/products/jpn-jp/product-ids/",
        "kr": "https://api.louisvuitton.com/eco-as/lvcom-prodct-dtl-eapi/v2/products/kor-kr/product-ids/",
    }

    region_url = regionapi.get(region, "")
    linkID = link.split('/')[-1].strip()
    target_url = f"{region_url}({linkID})"
    page_hash = f"{region}_{linkID}"
    date_str = datetime.datetime.today().strftime("%Y%m%d")
    base_path = Path(f'{cwd}/pages/{date_str}/{platform}_pdp/{region}')

    scrape_headers = {
        "sd-client_id": "607e3016889f431fb8020693311016c9",
        "sd-client_secret": "60bbcdcD722D411B88cBb72C8246a22F"
    }

    api_url = f"http://api.scrape.do?token={token}&super=true&extraHeaders=true&url={urllib.parse.quote(target_url)}"
    args = {
        "method": "GET",
        "use_impersonate": True,
        "url": api_url,
        "headers": scrape_headers
    }

    try:
        fetched = crawl_obj.fetch_page(**args)
        response = fetched.json()
        if response:
            base_path.mkdir(parents=True, exist_ok=True)
            crawl_obj.pagesave_json(response, platform, region, page_hash, "pdp")
        read_flag = True
    except Exception as e:
        logger.error(f"Failed to fetch {linkID}: {e}")
        return

    parse_data(response, materials_data, region, read_flag, linkID, target_url,link)


if __name__ == '__main__':
    # Load configuration
    token = os.environ.get("scrapedo_token")
    if not token:
        logging.error("API token not found in environment variables.")
        exit(1)

    # Validate input files
    links_file, materials_file = crawl_obj.validate_input_files(args.platform, args.region)
    if not links_file or not materials_file:
        exit(1)

    # Load materials data and links
    materials_data, links = crawl_obj.read_material_links_file(materials_file, links_file)

    # Load cookies
    cookies, headers = crawl_obj.load_cookies_headers(args.platform, args.region)


    # Fetch product data concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(args.con_threads)) as executor:
        executor.map(lambda link: fetch_product_data(link,token, cookies,headers, materials_data,args.platform,args.region), links)

    # Convert the queue to a list
    data_list = list(data_queue.queue)

    # Save the data to Excel and JSON files
    crawl_obj.file_export(args.platform,args.region, data_list)