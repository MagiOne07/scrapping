# Fred Bracelets Link Scraper 

This Python script is meticulously designed to scrape product links specifically for bracelets from the official Fred website for a given region. It employs advanced techniques to navigate the website, handle pagination, and mimic human browser behavior to minimize the chances of detection. The script is engineered for efficiency, robustness, and ease of use.

## Key Features (Accurate and Complete)

-   **Targeted Regional Scraping:** Extracts bracelet product links based on the region code provided as a command-line argument.
-   **Sophisticated Browser Impersonation:** Utilizes the `curl_cffi` library, allowing for precise control over HTTP requests and the ability to impersonate a wide range of modern web browsers (Chrome, Edge, Safari, including mobile versions). A random browser version from a predefined, up-to-date list is used for each request.
-   **Region-Specific Cookie Management:** Loads and applies cookies specific to the target region from a dedicated JSON configuration file (`bracelets.json`), ensuring proper session handling and access.
-   **Intelligent Pagination Handling:** Dynamically identifies and navigates through the website's AJAX-based pagination system to capture all product links within the specified categories. It extracts necessary parameters (Site ID, Region code, Category ID) directly from the initial category page to construct subsequent pagination requests.
-   **Efficient HTML Parsing:** Leverages the `parsel` library with XPath selectors to accurately and efficiently extract product URLs from the HTML responses.
-   **Concurrent Execution for Speed:** Employs `concurrent.futures.ThreadPoolExecutor` to process multiple category URLs concurrently, significantly reducing the overall scraping time.
-   **Robust Error Handling and Logging:** Implements comprehensive logging using the `logging` module to provide detailed information about the script's execution, including timestamps, log levels, and informative messages. It also features a sophisticated retry mechanism with exponential backoff for handling transient network issues, ensuring the scraping process is resilient.
-   **Structured JSON Output:** Saves the scraped bracelet product links in a clean and organized JSON format (`fred_bracelets_links_{region}.json`), making the data easy to parse and utilize for further analysis or processing.
-   **Clear Configuration:** Relies on well-structured JSON files for input category URLs and region-specific cookies, making the script highly configurable without requiring code modifications.

## Prerequisites (Precise and Necessary)

-   **Python 3.8+:** While the original code might run on slightly older versions, Python 3.8 or higher is recommended for optimal performance and compatibility with the libraries used. Download from the official Python website: [https://www.python.org/downloads/](https://www.python.org/downloads/)
-   **Essential Python Libraries:** Install the following libraries using `pip`. Ensure you have the latest versions for optimal functionality and security:
    ```bash
    pip install argparse json logging os random urllib3 concurrent.futures curl_cffi lxml python-dotenv parsel
    ```
    *(Note: `urllib3` is a dependency of `requests` and `curl_cffi` but explicitly listing it ensures it's installed if needed. `python-dotenv` is the actual package name for `dotenv`.)*
-   **Input Category URLs File (`fred_bracelets_categories.json`):**
    -   Create a directory `input_files` in the same directory as the script.
    -   Inside `input_files`, create a JSON file named `fred_bracelets_categories.json`.
    -   This file should contain a JSON object where keys are region codes (e.g., `"au"`, `"cn"`) and values are **lists of the initial category URLs** for bracelets on the Fred website for that region.
    ```json
    {
      "au": [
        "[https://www.fred.com/au/categories/categories/bracelets/](https://www.fred.com/au/categories/categories/bracelets/)"
      ],
      "cn": [
        "[https://www.fred.com/cn/categories/categories/bracelets/](https://www.fred.com/cn/categories/categories/bracelets/)"
      ]
    }
    ```
-   **Region-Specific Cookies File (`bracelets.json`):**
    -   Create a directory `configs` in the same directory as the script.
    -   Inside `configs`, create a directory `cookies`.
    -   Inside `cookies`, create a JSON file named `bracelets.json`.
    -   This file should contain a JSON object where keys are region codes, and the values are dictionaries of **valid and up-to-date cookies** obtained from your web browser while browsing the Fred website for the corresponding region. These cookies are crucial for maintaining session and potentially bypassing basic bot detection.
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

## Setup Instructions (Precise and Step-by-Step)

1.  **Download or Clone:** Obtain the script (`your_script_name.py`).
2.  **Create Directory Structure:** If they don't exist, create the `input_files`, `input_files/listing`, and `configs/cookies` directories in the same location as your script.
3.  **Populate `fred_bracelets_categories.json`:** Add the initial bracelet category URLs for the regions you intend to scrape into this file, following the JSON format described in the Prerequisites.
4.  **Populate `bracelets.json`:** Obtain the necessary cookies for each target region from your web browser (usually found in the browser's developer tools under the "Network" or "Application" tab when inspecting requests to the Fred website). Add these cookies to the `bracelets.json` file in the correct JSON format.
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
    urllib3
    concurrent.futures
    curl_cffi
    lxml
    python-dotenv
    parsel
    ```
    *If you don't create `requirements.txt`, you can install them individually as mentioned in the Prerequisites.*

## Usage Instructions (Clear and Direct)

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

4.  **Monitor the Logs:** The script will output detailed logs to your console, showing the URLs being processed, the HTTP status codes, and any errors encountered.
5.  **Locate the Output:** Once the script has finished, a JSON file named `fred_bracelets_links_[region_code].json` will be created in the `input_files/listing/` directory. This file contains a JSON array of all the scraped bracelet product URLs for the specified region.

## Important Considerations and Best Practices (Accurate and Essential)

-   **Website Structure Sensitivity:** This script relies on the current HTML structure and pagination logic of the Fred website. Any changes to the website's layout, class names, or pagination mechanisms will likely break the script. Regular maintenance and updates to the XPath selectors in the `parse_links` function and the pagination URL construction in the `process_url` function will be necessary.
-   **Adherence to Terms of Service and `robots.txt`:** Always review the Fred website's Terms of Service and the `robots.txt` file (`https://www.fred.com/robots.txt`) before running the script. Ensure your scraping activities comply with their guidelines. Respect the rules outlined in `robots.txt` to avoid overwhelming their servers.
-   **Ethical Scraping Practices:** Scrape responsibly and ethically. Avoid making excessive requests in a short period, which can be interpreted as malicious activity. Implement delays between requests if necessary (though the current script relies on the `curl_cffi` library's efficiency and the website's response times). Do not scrape sensitive or personal information.
-   **Cookie Validity:** The effectiveness of this script heavily depends on the validity and correctness of the cookies provided in `bracelets.json`. These cookies can expire or become invalid. You will need to update them periodically to ensure the script continues to function correctly. Consider implementing a more dynamic cookie management solution for long-term use.
-   **User-Agent Rotation:** While the script uses a randomized selection of browser user agents, for more sophisticated scraping and to further minimize detection risks, consider expanding the `BROWSER_VERSIONS` list and potentially implementing a more robust user-agent rotation strategy.
-   **Error Handling and Resilience:** The script includes a retry mechanism for failed HTTP requests. For production-level scraping, you might want to implement more granular error handling for specific HTTP status codes or parsing errors to improve the script's resilience.
-   **API Preference:** If the Fred website offers a public API for accessing product data, using that API is always the preferred and most ethical method. Check the Fred developer documentation or contact them directly to inquire about API availability. Scraping should be considered a fallback when an official API is not available or doesn't provide the necessary data.
-   **Legal Compliance:** Be aware of and comply with all applicable laws and regulations regarding web scraping and data usage in your jurisdiction.

## Disclaimer (Clear and Responsible)

