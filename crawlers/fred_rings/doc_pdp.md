# Fred Rings Link and Product Data Scraper 

This Python script is a comprehensive tool designed to first scrape product links specifically for rings from the official Fred website for a given region and then extract detailed product information for each of those links. It intelligently navigates the website's pagination, fetches product pages, parses structured and unstructured data, and saves the information in both Excel and JSON formats.

## Key Features

-   **Dual Functionality:** Performs two key tasks:
    -   **Link Scraping:** Extracts all product links for rings within specified categories for a given region.
    -   **Product Data Scraping:** Fetches detailed information for each scraped ring product link.
-   **Targeted Regional Scraping:** Operates based on a region code provided as a command-line argument, ensuring data is specific to the desired geographical market.
-   **Dynamic Pagination Handling (Link Scraping):** Identifies and iterates through the website's AJAX-based pagination to retrieve all product links within the specified ring categories.
-   **Comprehensive Product Data Extraction:** Retrieves a wide array of product details, including:
    -   Date of scraping
    -   Brand
    -   Category (Jewelry)
    -   Country and Language
    -   Product URL and Name
    -   Product Code (SKU)
    -   Price and Currency
    -   Subcategory (determined from breadcrumbs, product name, and URL)
    -   Material(s)
    -   Color(s)
    -   Presence of Diamonds and Diamond Carat(s)
    -   Gemstone(s) and their Carat(s)
    -   Available Sizes
    -   Product Image URL
    -   Product Descriptions (up to three)
-   **Sophisticated Browser Impersonation:** Utilizes the `curl_cffi` library to mimic various modern web browsers for both link and product data scraping, reducing the likelihood of detection.
-   **Region-Specific Cookie Support:** Loads and includes cookies specific to the target region from a dedicated JSON configuration file (`rings.json`), which can be crucial for accessing region-specific content.
-   **Efficient Data Extraction:** Employs `parsel` (via `Selector`) with XPath for link scraping and `lxml` for product data parsing to accurately extract information from the HTML responses.
-   **Concurrent Execution:** Leverages `concurrent.futures.ThreadPoolExecutor` to process category URLs (for links) and product URLs concurrently, significantly speeding up the scraping process.
-   **Intelligent Material and Gemstone Parsing:** Analyzes product descriptions and structured data to identify and extract information about materials, diamonds (including carats), and gemstones (including carats), considering region-specific language and patterns.
-   **Data Cleaning and Normalization:** Cleans extracted text by removing HTML tags and normalizing whitespace. Replaces empty strings with `None` for better data representation.
-   **Structured Output:** Saves the scraped product data in both `.xlsx` (Excel) and `.json` formats, making it easy to analyze and integrate into other systems. The scraped links are saved in a `.json` file.
-   **Robust Error Handling and Logging:** Implements detailed logging to track the script's execution, report errors, and provide informative messages. Includes retry mechanisms with exponential backoff for handling temporary network issues.
-   **Configuration via JSON:** Relies on external JSON files (`fred_rings_categories.json`, `fred_rings_links_{region}.json`, and `materials.json`) for initial category URLs, product links, and material/gemstone reference data, making the script highly configurable.

## Prerequisites

-   **Python 3.8+:** Required for optimal performance and compatibility with the libraries used. Download from [https://www.python.org/downloads/](https://www.python.org/downloads/).
-   **Essential Python Libraries:** Install the necessary libraries using `pip`:
    ```bash
    pip install argparse pandas json concurrent.futures curl_cffi lxml os random time logging dotenv deep-translator difflib parsel
    ```
-   **Input Category URLs File (`fred_rings_categories.json`):**
    -   Place this file in the `input_files/` directory.
    -   This JSON file should contain a JSON object where keys are region codes (e.g., `"au"`, `"cn"`) and values are **lists of the initial category URLs** for rings on the Fred website for that region.
    ```json
    {
      "au": [
        "[https://www.fred.com/au/categories/categories/rings/](https://www.fred.com/au/categories/categories/rings/)"
      ],
      "cn": [
        "[https://www.fred.com/cn/categories/categories/rings/](https://www.fred.com/cn/categories/categories/rings/)"
      ]
    }
    ```
-   **Materials Data File (`materials.json`):**
    -   Place this file in the `configs/` directory.
    -   This JSON file contains lists of known metals and gemstones used for parsing product information.
    ```json
    {
      "metals": ["Gold", "White Gold", "Yellow Gold", "Pink Gold", "Platinum", "Silver", "..."],
      "stones": ["Diamond", "Ruby", "Sapphire", "Emerald", "Topaz", "..."],
      "colors": ["White", "Yellow", "Pink", "Blue", "Green", "..."]
    }
    ```
-   **Region-Specific Cookies File (`rings.json`):**
    -   Place this file in the `configs/cookies/` directory.
    -   This JSON file should contain a JSON object where keys are region codes, and the values are dictionaries of valid cookies for that region.
    ```json
    {
      "au": {
        "dwanonymous_...": "...",
        "__cq_uuid": "..."
      },
      "cn": {
        "dwanonymous_...": "...",
        "__cq_uuid": "..."
      }
    }
    ```
    **Important:** Ensure the cookies you provide are current and valid. Expired or incorrect cookies will likely lead to scraping failures.
-   **Scrapedo API Token:**
    -   Set the `scrapedo_token` environment variable with your Scrapedo API token. While the current implementation makes direct requests, this variable is included for potential future integration with scraping APIs.

## Setup Instructions

1.  **Install Dependencies:** Run `pip install -r requirements.txt` in your terminal.
2.  **Create Directories:** Ensure the `input_files/`, `input_files/listing/`, `configs/`, `configs/cookies/`, `output_files/rings/`, and `pages/rings/` directories exist in the same location as the script.
3.  **Populate Input Files:**
    -   Place the `fred_rings_categories.json` file in the `input_files/` directory.
    -   Place the `materials.json` file in the `configs/` directory.
    -   Place the `rings.json` file in the `configs/cookies/` directory.
4.  **Set Environment Variable:** Set the `scrapedo_token` environment variable.

## Usage Instructions

1.  **Open your terminal or command prompt.**
2.  **Navigate to the directory where you saved the script.**
3.  **Run the script with the `--region` argument**, specifying the target region code (e.g., `au`, `cn`). This will first scrape the links and then the product data.
    ```bash
    python your_script_name.py --region au
    ```
4.  **Monitor the Logs:** The script will output detailed logging information to your console, showing the progress of both link and product data scraping, as well as any errors encountered.
5.  **Locate Output Files:** Once the script completes, the following files will be created:
    -   `input_files/listing/fred_rings_links_[region_code].json`: A JSON file containing the scraped ring product URLs for the specified region.
    -   `output_files/rings/{YYYYMMDD}/rings_product_[region_code]_[YYYYMMDD].xlsx`: An Excel file containing the scraped product data.
    -   `output_files/rings/{YYYYMMDD}/rings_product_[region_code]_[YYYYMMDD].json`: A JSON file containing the scraped product data.
    -   Raw HTML pages of the scraped products will be saved in the `pages/{YYYYMMDD}/rings/{region}/` directory.

## Important Considerations and Best Practices

-   **Website Structure Sensitivity:** This script relies on the current HTML structure and pagination logic of the Fred website. Changes to the website's layout or functionality may require adjustments to the script.
-   **Adherence to Terms of Service and `robots.txt`:** Always review the Fred website's Terms of Service and the `robots.txt` file (`https://www.fred.com/robots.txt`) before running the script. Ensure your scraping activities comply with their guidelines.
-   **Ethical Scraping Practices:** Scrape responsibly and avoid making excessive requests in a short period. The script includes concurrent execution, but be mindful of the load you are placing on the website.
-   **Cookie Validity:** The effectiveness of this script can depend on the validity of the cookies provided. Ensure they are up-to-date.
-   **User-Agent Rotation:** The script uses a randomized selection of browser user agents. For more sophisticated scraping, consider expanding the `browser_versions` list.
-   **Error Handling and Resilience:** The script includes retry mechanisms for failed HTTP requests. For production-level scraping, you might want to implement more granular error handling and monitoring.
-   **API Preference:** If the Fred website offers a public API for accessing product data, using that API is always the preferred and most ethical method.

## Disclaimer

