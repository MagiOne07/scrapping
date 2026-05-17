# Fred Necklaces Link Scraper 

This Python script is designed to efficiently scrape product links specifically for necklaces from the official Fred website for a given region. It intelligently navigates the website's pagination using AJAX requests to ensure all relevant links are captured. The script prioritizes stealth and robustness by employing browser impersonation and error handling.

## Key Features

-   **Targeted Regional Scraping:** Extracts necklace product links based on the region code provided as a command-line argument.
-   **Dynamic Pagination Handling:** Identifies and iterates through the website's AJAX-based pagination to retrieve all product links within the specified necklace categories.
-   **Browser Impersonation:** Utilizes the `curl_cffi` library to mimic a random modern web browser for each request, reducing the likelihood of detection.
-   **Region-Specific Cookie Support:** Loads and includes cookies specific to the target region from a dedicated JSON configuration file (`necklaces.json`), which can be crucial for accessing region-specific content.
-   **Efficient Link Extraction:** Employs `parsel` (via `Selector`) with XPath to accurately extract product URLs from the HTML responses.
-   **Concurrent Execution:** Leverages `concurrent.futures.ThreadPoolExecutor` to process category URLs concurrently, significantly speeding up the scraping process.
-   **Robust Error Handling:** Includes logging to track the script's progress and any errors encountered. Implements retry mechanisms with exponential backoff for handling temporary network issues.
-   **Structured JSON Output:** Saves the scraped necklace product links in a well-formatted JSON file (`fred_necklaces_links_{region}.json`).
-   **Clear Configuration:** Relies on a JSON file (`fred_necklaces_categories.json`) for the initial list of necklace category URLs for each region.

## Prerequisites

-   **Python 3.8+:** Recommended for optimal performance and compatibility with the libraries used. Download from [https://www.python.org/downloads/](https://www.python.org/downloads/).
-   **Essential Python Libraries:** Install the following libraries using `pip`:
    ```bash
    pip install argparse json logging os random urllib.parse concurrent.futures curl_cffi lxml python-dotenv parsel
    ```
-   **Input Category URLs File (`fred_necklaces_categories.json`):**
    -   Create a directory `input_files` in the same directory as the script.
    -   Inside `input_files`, create a JSON file named `fred_necklaces_categories.json`.
    -   This file should contain a JSON object where keys are region codes (e.g., `"au"`, `"cn"`) and values are **lists of the initial category URLs** for necklaces on the Fred website for that region.
    ```json
    {
      "au": [
        "[https://www.fred.com/au/categories/categories/necklaces/](https://www.fred.com/au/categories/categories/necklaces/)"
      ],
      "cn": [
        "[https://www.fred.com/cn/categories/categories/necklaces/](https://www.fred.com/cn/categories/categories/necklaces/)"
      ]
    }
    ```
-   **Region-Specific Cookies File (`necklaces.json`):**
    -   Create a directory `configs` in the same directory as the script.
    -   Inside `configs`, create a directory `cookies`.
    -   Inside `cookies`, create a JSON file named `necklaces.json`.
    -   This file should contain a JSON object where keys are region codes, and the values are dictionaries of **valid and up-to-date cookies** obtained from your web browser while browsing the Fred website for the corresponding region. These cookies are used to maintain session and potentially bypass basic bot detection.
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

## Setup Instructions

1.  **Download or Clone:** Obtain the script (`your_script_name.py`).
2.  **Create Directory Structure:** If they don't exist, create the `input_files` and `configs/cookies` directories in the same location as your script.
3.  **Populate `fred_necklaces_categories.json`:** Add the initial necklace category URLs for the regions you intend to scrape into this file, following the JSON format described in the Prerequisites.
4.  **Populate `necklaces.json`:** Obtain the necessary cookies for each target region from your web browser and add them to the `necklaces.json` file in the correct JSON format.
5.  **Install Libraries:** Open your terminal or command prompt, navigate to the directory containing your script, and run:
    ```bash
    pip install -r requirements.txt
    ```
    *(Note: It's best practice to create a `requirements.txt` file containing the list of dependencies and install from it. Create this file with the following content:)*
    ```
    argparse
    json
    logging
    os
    random
    urllib.parse
    concurrent.futures
    curl_cffi
    lxml
    python-dotenv
    parsel
    ```
    *If you don't create `requirements.txt`, you can install them individually as mentioned in the Prerequisites.*

## Usage Instructions

1.  **Open your terminal or command prompt.**
2.  **Navigate to the directory where you saved the script (`your_script_name.py`).**
3.  **Run the script using the `--region` argument**, replacing `[region_code]` with the specific region you want to scrape (e.g., `au`, `cn`).
    ```bash
    python your_script_name.py --region [region_code]
    ```
    Example for scraping the Australian website:
    ```bash
    python your_script_name.py --region au
    ```
4.  **Monitor the Logs:** The script will output detailed logs to your console, showing the URLs being processed and any errors encountered.
5.  **Locate the Output:** Once the script has finished, a JSON file named `fred_necklaces_links_[region_code].json` will be created in the `input_files/listing/` directory. This file contains a JSON array of all the scraped necklace product URLs for the specified region.

## Important Considerations and Best Practices

-   **Website Structure Sensitivity:** This script relies on the current HTML structure and pagination logic of the Fred website. Changes to the website's layout or pagination mechanisms may require adjustments to the script.
-   **Adherence to Terms of Service and `robots.txt`:** Always review the Fred website's Terms of Service and the `robots.txt` file (`https://www.fred.com/robots.txt`) before running the script. Ensure your scraping activities comply with their guidelines.
-   **Ethical Scraping Practices:** Scrape responsibly and avoid making excessive requests in a short period. Implement delays between requests if necessary (though the current script relies on concurrent execution with a limited number of workers).
-   **Cookie Validity:** The effectiveness of this script can depend on the validity of the cookies provided. Ensure they are up-to-date.
-   **User-Agent Rotation:** The script uses a randomized selection of browser user agents. For more sophisticated scraping, consider expanding the `BROWSER_VERSIONS` list.
-   **Error Handling and Resilience:** The script includes a retry mechanism for failed HTTP requests. For production-level scraping, you might want to implement more granular error handling.
-   **API Preference:** If the Fred website offers a public API for accessing product data, using that API is always the preferred and most ethical method.

## Disclaimer

