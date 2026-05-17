# Web Scraping Script for Boucheron Product Data

This Python script is designed to scrape product information from the Boucheron website for a specified region. It fetches product details such as name, code, price, materials, gemstones, and descriptions, and saves the extracted data into both Excel (.xlsx) and JSON (.json) files.

## Overview

The script performs the following main steps:

1.  **Configuration and Setup:**
    * Loads environment variables from a `.env` file (if present).
    * Configures logging to provide informative output during execution.
    * Initializes a thread-safe queue (`data_queue`) for storing parsed product data.
    * Defines a list of browser versions for user-agent rotation to help avoid bot detection.
    * Sets default HTTP headers to mimic a web browser.

2.  **Helper Functions:**
    * `extract_currency(value)`: Extracts the currency symbol from a string.
    * `clean_text(text)`: Removes HTML tags and normalizes whitespace in a given text.
    * `extract_subcategories(product_name, sub_category_list, region)`: Attempts to identify and extract subcategories from the product name based on a provided list of subcategories for the specific region.

3.  **Data Parsing Functions:**
    * `parse_material_data(html_content, description, data, materials_data, region, html_selector)`:
        * Extracts detailed material, gemstone, and diamond information from the HTML content and product description.
        * Uses XPath to locate relevant data within `<script>` tags and HTML elements.
        * Employs regular expressions to find and extract specific details like diamond carats.
        * Matches gemstones against a predefined list in the `materials_data`.
        * Updates the `data` dictionary with the extracted material, diamond, and gemstone information.
        * Handles potential errors during JSON parsing or data extraction.
    * `parse_data(response, materials_data, region)`:
        * Parses the main product data from the HTTP response.
        * Extracts product name, code, URL, and image URL using XPath.
        * Retrieves structured product data from `<script>` tags (if available).
        * Extracts price and currency information from meta tags.
        * Determines the product's subcategory using the `extract_subcategories` function.
        * Constructs a dictionary containing the extracted product details.
        * Calls `parse_material_data` to extract material-specific information and updates the dictionary.
        * Puts the parsed product data into the `data_queue`.

4.  **Data Fetching Function:**
    * `fetch_product_data(link, cookies, token, materials_data, region)`:
        * Fetches the HTML content of a product page using `curl_cffi.requests`.
        * Includes HTTP headers and cookies in the request.
        * Impersonates a random browser from the `browser_versions` list.
        * Implements exponential backoff with retry attempts to handle potential request failures.
        * Saves the fetched HTML content to a local file for debugging or archival purposes.
        * Calls the `parse_data` function to process the fetched data.

5.  **Input Validation and Loading Functions:**
    * `validate_input_files(region)`: Checks if the required input files (links file for the region and the materials data file) exist. Returns the file paths if they exist, otherwise returns `None`.
    * `load_cookies(region)`: Loads cookies for a specific region from a JSON file. Returns an empty dictionary if loading fails.

6.  **Main Execution Block (`if __name__ == '__main__':`)**
    * Sets up an argument parser to accept the target region as a command-line argument.
    * Validates the existence of input files using `validate_input_files`.
    * Loads the materials data from the specified JSON file.
    * Loads the cookies for the given region.
    * Loads the product links for the region from the specified JSON file.
    * Retrieves the scraping API token from environment variables.
    * Uses `concurrent.futures.ThreadPoolExecutor` to fetch and parse product data concurrently for all links.
    * Converts the data from the `data_queue` into a list.
    * Creates an output directory structure based on the region and current date.
    * Creates a Pandas DataFrame from the extracted data.
    * Selects and orders the desired columns in the DataFrame.
    * Saves the DataFrame to an Excel file.
    * Cleans and prepares the data for JSON output (handling empty strings and Pandas NA values).
    * Saves the data as a JSON file.
    * Logs success or error messages during the saving process.

## Libraries Used

* `string`: For string operations (though not explicitly used in the provided snippet, it's imported).
* `curl_cffi.requests`: For making efficient HTTP requests.
* `datetime`: For handling dates and timestamps.
* `pandas`: For data manipulation and saving to Excel.
* `json`: For working with JSON data (loading and saving).
* `concurrent.futures`: For running tasks concurrently using threads.
* `re`: For regular expression operations (used for text cleaning and data extraction).
* `queue.Queue`: For creating a thread-safe queue.
* `hashlib`: For creating hash values (used for generating filenames).
* `lxml.html`: For parsing HTML and using XPath.
* `os`: For interacting with the operating system (e.g., creating directories, checking file existence).
* `random`: For generating random choices (used for browser impersonation).
* `parsel.Selector`: Another library for HTML/XML parsing, offering CSS and XPath selectors.
* `time`: For introducing delays (used in the retry mechanism).
* `logging`: For logging information, warnings, and errors.
* `argparse`: For parsing command-line arguments.
* `dotenv.load_dotenv`: For loading environment variables from a `.env` file.

## Usage

1.  **Install Dependencies:** Make sure you have all the required libraries installed. You can typically install them using pip:
    ```bash
    pip install curl_cffi datetime pandas json futures re queue lxml parsel python-dotenv argparse
    ```

2.  **Set Up Input Files:**
    * Create a directory structure like `input_files/listing/` and place a JSON file named `boucheron_links_{region}.json` (e.g., `boucheron_links_cn.json`) containing a list of product URLs for the desired region.
    * Ensure you have a `configs/materials.json` file with data about materials, gemstones, and categories, structured appropriately for the script's logic.
    * Optionally, create a `configs/cookies/boucheron/boucheron.json` file containing cookies for different regions if needed.

3.  **Set API Token:** Set the `scrapedo_token` environment variable with your scraping API token.

4.  **Run the Script:** Execute the script from your terminal, providing the region code as a command-line argument:
    ```bash
    python your_script_name.py --region cn
    ```
    Replace `your_script_name.py` with the actual name of your Python file and `cn` with the desired region code (e.g., `us`, `fr`).

5.  **Output:** The script will create an output directory structure under `output_files/boucheron/{region}/{YYYY-MM-DD}/` and save the extracted product data into `boucheron_product_{region}_{YYYYMMDD}.xlsx` and `boucheron_product_{region}_{YYYYMMDD}.json` files.

## Notes

* The script uses a combination of XPath and regular expressions to extract data from the HTML. The accuracy of the extracted data depends on the consistency of the Boucheron website's structure.
* The use of browser impersonation and request headers aims to minimize the risk of being blocked by anti-bot mechanisms.
* Error handling and logging are implemented to provide insights into the script's execution and potential issues.
* Concurrency is used to speed up the data fetching process by processing multiple product links in parallel.
* The script assumes the existence and correct format of the input JSON files (`links` and `materials`).
* The output DataFrame includes a specific set of desired columns; you can modify this list in the `if __name__ == '__main__':` block.