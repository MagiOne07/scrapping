- **Purpose:** This imports various libraries and modules used for web scraping, data processing, and system-level operations:
    - `curl_cffi.requests`: Used for making HTTP requests.
    - `datetime`: Used for working with dates and timestamps.
    - `pandas`: Used to structure and analyze data in tabular form (currently unused but often useful for saving data).
    - `json`: Used to handle JSON-formatted data (parsing and serialization).
    - `lxml.html`: For parsing HTML and navigating its DOM tree using XPath.
    - `re`: For working with regular expressions during text manipulation or pattern matching.
    - `queue.Queue`: Provides a thread-safe queue for passing data between threads.
    - `dotenv.load_dotenv`: Loads environment variables from a `.env` file.
    - `concurrent.futures`: This code uses ThreadPoolExecutor to run the do_work function concurrently for multiple sleep durations, allowing tasks to complete faster by executing in parallel.
    - `hashlib`: Used to generate secure hash values (like MD5, SHA256) for data encryption or verification.
    - `os`: Provides functions to interact with the operating system, such as file handling and environment variables.
    - `random`: Offers functions to generate pseudo-random numbers for simulations, shuffling, and selections
    - `logging`: Enables tracking and recording of program events for debugging and monitoring.
    - `argparse`: Helps build command-line interfaces by parsing arguments passed to Python scripts.
    - `parsel`: A web scraping library used to extract data from HTML or XML using XPath and CSS selectors
``` python
# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
```
- Loads environment variables (e.g., API keys, configurations) using `.env` files.
- Configures logging to display detailed messages with timestamps and log levels.
``` python
# Thread-safe queue for storing data
data_queue = Queue()

# Define browser versions for impersonation
browser_versions = [
    "chrome99", "chrome100", "chrome101", "chrome104", "chrome107", "chrome110",
    "chrome116", "chrome119", "chrome120", "chrome123",
    "chrome99_android", "edge99", "edge101", "safari15_3", "safari15_5",
    "safari17_0", "safari17_2_ios"
]
```
- A thread-safe queue `data_queue` lets multiple threads safely enqueue and dequeue data.
- The `browser_versions` list contains various browser profiles for impersonation when sending requests. This helps simulate human behavior and avoid bot detection.
``` python
headers = {
    ...
'sec-ch-ua-platform': '"Windows"',
...
'user-agent': 'Mozilla/5.0 ...',
}
```
- The `headers` dictionary defines fake HTTP request headers such as `User-Agent`, `Accept`, and other fields. These imitate requests coming from a real browser, which is critical for avoiding detection by anti-bot systems.

### **Helper Function: clean_text**
``` python
def clean_text(text):
    """Remove HTML tags and extra spaces from text."""
    text = re.sub(r'<[^>]+>', '', text)  # Remove HTML tags
    text = re.sub(r'\s+', ' ', text).strip()  # Normalize whitespace
    return text
```
- Cleans and formats text:
    - Removes all HTML tags using regex: `<[^>]+>` matches and removes anything enclosed in angle brackets, `< >`.
    - Collapses multiple spaces into a single space and strips leading or trailing spaces.

### **Material Parsing Function: parse_material_data**
``` python
def parse_material_data(html_content, description1,description2, data, materials_data):
```
- **Purpose:** Extracts detailed material, gemstone, and diamond information from the HTML and description. Adds these details into a `data` dictionary.

#### **Step-by-Step Explanation:**
1. **Setup and Extraction:**
``` python
result = {
    "size": "",
    "material": "",
    "diamonds": "",
    "diamond_carats": "",
    "gemstone_1": ""
}
```
Initializes a `result` dictionary to hold parsed attributes (`material`, `diamonds`, etc.).
1. **Find Material Information:**
``` python
material_data = html_content.xpath('//span[@class="color-material-name"]/text()')
```
Determines the material using `XPath`. Example logic:
- The material is extracted using XPath; if the corresponding node is not found, an empty list is returned to represent the absence of material data..

  **Find the color information:**
```pyhton
color_list=[]
for col in materials_data["colors"]:
    if col.lower() in material_t.lower():
        material_t=material_t.lower().replace(col.lower(),'')
        color_list.append(col)
result['color']=color_list
```
logic:
-Iterates through a predefined color set to identify and extract color substrings from the material text by performing case-insensitive matching and replacement,
then stores the matched colors in the result dictionary for downstream processing.

1. **Find Diamond Information:**
``` python
diamond_data = html_content.xpath('//script[contains(text(), "Diamond") and contains(text(), "ImageObject")]/text()')
```
Similarly, searches for diamond data using `XPath` with keywords like `"Diamond"` and `"ImageObject"`.
``` python
any(word in (description2_temp or "").lower() for word in diamond_list):
```
Checks if diamonds (e.g., `"diamond"`, `"钻石"`) are mentioned in the text.
``` python
carats_match = re.search(pattern, diamond_description)
```
Extracts carat values (e.g., `1.5 carats`) using regex patterns.
1. **Parse Gemstones:**
``` python
gemstones_found = [
    stone for stone in materials_data["stones"]
    if stone.lower().replace("-", ' ') in (description).lower()
]
```
Matches gemstones by comparing each stone and their carats in `materials_data["stones"]` to the description text.
1. **Finalize Data:**
``` python
data.update(result)
```
Updates the passed `data` dictionary with the parsed results.
#### Handling Errors:
- If parsing fails (e.g., invalid JSON), logs warnings using `logging`.

### **Main Parsing Function: parse_data**
``` python
def parse_data(response, materials_data, region):
```
- **Purpose:** Generalized function for parsing product or page content. Combines the material parsing function with additional data like price, currency, and structured data.

#### **Key Steps:**
1. **Extract HTML Content:**
``` python
html_content = html.fromstring(response.text)
```
Parses the response content into an HTML tree using `lxml.html`.
1. **Extract Metadata:**
``` python
j_son1 = html_content.xpath('(//script[@type="application/ld+json"]/text())[1]').get()
j_son2 = html_content.xpath('(//script[@type="application/ld+json"]/text())[2]').get()
```
Retrieves json1 and json2 from the html content .
1. **Extract Price and Currency:**
``` python
product_name=j_data1.get("name",'')
price = int(float(j_data1['offers'][0]['price']))
Currency=j_data1['offers'][0]["priceCurrency"]
```
Captures meta tags for price and currency.
1. **Parse Additional Fields:**
``` python
subcategory="Other"
for sub_cat in materials_data["subcategory"]:
    if sub_cat.lower() in product_name.lower() :
        subcategory=sub_cat
        break
    if "ピアス".lower() in product_name.lower():
        subcategory="イヤリング"
        break
```
Uses logic to find the subcategory of the particular product. Example logic:
-Performs a case-insensitive keyword match between the product name and a predefined subcategory list to classify
the product, with a fallback for Japanese 'ピアス' terms mapped to 'イヤリング', and defaults to 'Other' if no match is found.
1. **Add Metadata:**
Combines parsed attributes with static/additional fields (e.g., brand, date).
``` python
data = {
    'date': datetime.datetime.now().replace(microsecond=0).isoformat(),
    'brand': 'GUCCI',
```
### **Final Notes**
This code snippet focuses on parsing structured and unstructured data about materials, diamonds, and gemstones from a webpage. It captures data using:
1. **HTML Parsing:** Extracts relevant fields with XPath or regex.
2. **Error Handling:** Gracefully handles failures and logs debug/warning messages.
3. **Thread Safety:** Uses `Queue` for thread-safe operations but does not include threading logic here.
