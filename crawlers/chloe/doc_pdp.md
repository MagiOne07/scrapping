# 💎 Chloé Jewellery Product Link Scraper

This project scrapes jewellery product links from Chloé’s official website across different country-specific storefronts.

---

## 🚀 Features

- ✅ Supports regional storefronts via CLI argument  
- ✅ Uses `curl_cffi.requests` with browser impersonation to bypass bot detection  
- ✅ Implements robust retry logic with `tenacity`  
- ✅ Concurrent pagination scraping with `ThreadPoolExecutor`  
- ✅ Saves output as deduplicated, sorted `.json`  

## 🧩 1. Imports and Setup

| Module | Purpose |
|--------|---------|
| `argparse` | For parsing CLI arguments (future use) |
| `json` | Read/write `.json` files, cookies |
| `logging` | For logging info/errors |
| `random` | Select random browser version |
| `os` | For env/file path utilities |
| `urllib.parse` | URL encoding/decoding |
| `concurrent.futures.ThreadPoolExecutor` | For parallel pagination scraping |
| `curl_cffi.requests` | Fast HTTP client with browser-like headers |
| `parsel` | For HTML parsing with XPath/CSS |
| `tenacity` | For retrying failed requests |

## ⚙️ 2. Constants and Headers

### `BROWSER_VERSIONS`  
- List of user-agent strings for browsers like Chrome, Edge, Safari  
- Used for random browser impersonation

### `HEADERS`  
- Simulated HTTP headers that mimic real browser requests  
- Helps bypass basic bot protections

---

## 🔧 3. Functions

### `fetch_page(url, params=None)`

#### ✅ Purpose:
- Fetches a single page from the site using `curl_cffi.requests`

#### 🛠️ Process:
- Randomly selects a browser version
- Sends a `GET` request with custom headers
- Parses the response using `parsel.Selector`

#### 🔄 Retry Logic:
- Retries up to 5 times on failure
- Uses exponential backoff (1s → 10s)

#### ✅ Returns:
- `Selector` object for HTML parsing

---

### `fetch_product_links(url)`

#### ✅ Purpose:
- Extracts all product links from category + paginated results

#### 🛠️ Process:
1. Calls `fetch_page()` for the main category page  
2. Parses:
   - Country code (e.g., `eu`, `us`)  
   - Total product count  
   - Site code (`siteCode` param for pagination)  
3. Calculates total number of pages  
4. Extracts product links from:
   - Initial page  
   - Remaining pages (using `ThreadPoolExecutor`)  
5. Combines all links into a `set()`  
6. Saves result to JSON

#### 🧩 Pagination `params`:
| Key | Description |
|-----|-------------|
| `page` | From 2 to total pages |
| `department` | `"jwllr"` (jewellery) |
| `gender` | `"D"` (likely "Donna" → Women) |
| `siteCode` | Regional code, dynamically extracted |

#### ✅ Returns:
- A **set** of product URLs

#### ⚠️ Error Handling:
- If product count or site code missing, defaults are used or errors are gracefully handled

---
### `parse_data(response, materials_data, region)`
#### ✅ Purpose:
Extracts structured product details from the raw HTML response and queues the data for later use.

#### Parameters:

response (requests.Response): The HTTP response object containing HTML content.

materials_data (dict): Dictionary containing reference data for materials, metals, and stones.

region (str): The region code used to customize parsing logic for different languages.

#### ✅ Description:
This function performs the core parsing logic:

Parses JSON-LD data from <script> tags to extract price, image, and URL.

Extracts and cleans product name, descriptions, and other attributes using XPath.

Identifies subcategory from a predefined list based on product name.

Extracts color, size, stones, materials, and item codes from description blocks.

Normalizes extracted values into a dictionary structure and places it in a global queue (data_queue).

### `clean_text(text)`
#### ✅ Purpose:
Cleans a given text by removing HTML tags and extra whitespace.

#### Parameters:

text (str): The raw text to clean.


#### Returns:

str: The cleaned and normalized text.

#### Description:
This utility function is used to sanitize HTML content by:

Removing all HTML tags using regular expressions.

Replacing multiple spaces with a single space and trimming leading/trailing whitespace.

### `validate_input_files(region)`
#### ✅ Purpose:
Validates the existence of required input files based on the provided region.

####  Parameters:

region (str): A region code (e.g., "cn", "jp", "gb"), used to determine the correct file path.

#### Returns:
tuple: A tuple of two strings: (links_file_path, materials_file_path). Returns (None, None) if any file is missing.

#### Description:
This function checks whether the necessary input files for a specific region exist. These include:

A region-specific JSON file containing product listing links.

A shared JSON file containing material metadata.

It logs an error and returns None for both if any file is missing.

📝 Output Handling: Excel + JSON Export
Once all product data is scraped and organized, the script performs the following:

✅ Creates Output Folder (if not exists)
Saves all files to:

../../output_files/chole/

✅ Dynamic Filename Based on Region & Date
Example:

chole_product_us_20250404.xlsx
chole_product_us_20250404.json

✅ Columns in the Output File
The final output includes only selected fields:

✅ Saves to Excel

df.to_excel(f'{output_filename}.xlsx', index=False)

✅ Saves to JSON

Converts DataFrame to dictionary

Fills missing values with empty strings

Dumps into formatted .json

with open(f'{output_filename}.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=4)

✅ Log Message on Success

Data saved to chole_product_<region>_<date>.xlsx and .json