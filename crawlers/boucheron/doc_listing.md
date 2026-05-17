# Boucheron Product Link Scraper

This Python script is designed to scrape product links from the Boucheron website for a specified region. It reads category URLs from a configuration file, navigates through paginated product listings (assuming an AJAX-based pagination), and saves all the discovered product links into a JSON file.

## Overview

The script performs the following main steps:

1.  **Configuration and Setup:**
    * Loads environment variables from a `.env` file (if present).
    * Configures logging to provide informative output during execution.
    * Defines a list of browser versions for user-agent rotation to help avoid bot detection.
    * Sets default HTTP headers to mimic a web browser.

2.  **Helper Functions:**
    * `load_cookies(region)`: Loads cookies for a specific region from a JSON configuration file.
    * `get_base_url(url)`: Parses a given URL and constructs the base URL (scheme and netloc).
    * `parse_links(response, data_list, b_url)`: Extracts product links from an HTTP response (assumed to be JSON containing HTML snippets for products) and appends them to a provided list. It also attempts to determine if there are more pages to process based on the presence of links on the current page.
    * `fetch_page(url, cookies, headers, impersonate_version)`: Fetches a web page with retries, cookies, headers, and optional browser impersonation, using exponential backoff for failed attempts.
    * `process_url(base_url, token, cookies, headers, region)`: Processes a category URL, scrapes product links from all paginated pages (by making AJAX requests), and aggregates them into a list.

3.  **Main Execution Block (`if __name__ == '__main__':`)**
    * Sets up an argument parser to accept the target region as a command-line argument.
    * Loads the scraping API token from environment variables.
    * Loads cookies for the specified region.
    * Reads input category URLs for the region from a JSON file (`../../input_files/boucheron_categories.json`).
    * Uses `concurrent.futures.ThreadPoolExecutor` to process category URLs concurrently, fetching product links from all pages.
    * Aggregates all discovered product links into a single list.
    * Saves the collected product links to a JSON file (`../../input_files/listing/boucheron_links_{region}.json`).
    * Logs the number of saved links and any errors encountered.

## Libraries Used

* `argparse`: For parsing command-line arguments.
* `json`: For working with JSON data (loading and saving configuration and results).
* `logging`: For logging information, warnings, and errors.
* `os`: For interacting with the operating system (e.g., checking environment variables).
* `random`: For generating random choices (used for browser impersonation).
* `parsel.Selector`: For parsing HTML and XML data using CSS and XPath selectors.
* `urllib.parse`: For parsing and manipulating URLs.
* `concurrent.futures.ThreadPoolExecutor`: For running tasks concurrently using threads.
* `curl_cffi.requests`: For making efficient HTTP requests.
* `lxml.html`: For parsing HTML and using XPath.
* `dotenv.load_dotenv`: For loading environment variables from a `.env` file.
* `time`: For introducing delays (used in the retry mechanism).

## Configuration

1.  **`.env` (Optional):** You can store your `scrapedo_token` in a `.env` file in the project root.

2.  **`../../configs/cookies/boucheron/boucheron.json`:** This file should contain a JSON object where keys are region codes (e.g., "us", "fr") and values are dictionaries of cookies for that region.

3.  **`../../input_files/boucheron_categories.json`:** This file should contain a JSON object where keys are region codes and values are lists of category URLs to start scraping for product links. For example:
    ```json
    {
      "us": [
        "[https://www.boucheron.com/us_en/jewelry.html](https://www.boucheron.com/us_en/jewelry.html)",
        "[https://www.boucheron.com/us_en/watches.html](https://www.boucheron.com/us_en/watches.html)"
      ],
      "fr": [
        "[https://www.boucheron.com/fr_fr/joaillerie.html](https://www.boucheron.com/fr_fr/joaillerie.html)",
        "[https://www.boucheron.com/fr_fr/horlogerie.html](https://www.boucheron.com/fr_fr/horlogerie.html)"
      ]
    }
    ```

## Usage

1.  **Install Dependencies:** Make sure you have all the required libraries installed. You can typically install them using pip:
    ```bash
    pip install argparse json logging os random parsel curl_cffi lxml python-dotenv urllib3
    ```
    Note: `urllib3` is a dependency of `requests` and `curl_cffi`.

2.  **Set API Token:** Ensure your `scrapedo_token` environment variable is set. You can do this in your `.env` file or directly in your shell.

3.  **Prepare Configuration Files:** Make sure the `boucheron.json` (cookies) and `boucheron_categories.json` (start URLs) files are set up correctly in the specified paths.

4.  **Run the Script:** Execute the script from your terminal, providing the region code as a command-line argument:
    ```bash
    python your_script_name.py --region us
    ```
    Replace `your_script_name.py` with the actual name of your Python file and `us` with the desired region code.

5.  **Output:** The script will save the scraped product links to a JSON file named `boucheron_links_{region}.json` in the `../../input_files/listing/` directory.

## Notes

* The script is specifically designed to handle AJAX-based pagination where product listings are loaded dynamically. The URL structure and the way the script requests subsequent pages (`?p={page}&isAjax=true`) are tailored to this assumption. If the website's pagination method changes, the `process_url` function will need to be adjusted accordingly.
* The `parse_links` function relies on the JSON response containing an HTML snippet under the `'products'` key, from which product links are extracted using an XPath expression (`//a[@class="product-item-info"]/@href`). This XPath might need to be updated if the website's HTML structure changes.
* The script uses browser impersonation and request headers to attempt to avoid bot detection.
* Error handling is implemented to log issues during cookie loading, URL processing, and file saving.
* Multithreading is used to speed up the scraping process by processing multiple category URLs concurrently.