
# 💎 Chloé Jewellery Product Link Scraper
This project scrapes **jewellery product links** from [Chloé’s official website](https://www.chloe.com) across different country-specific storefronts.

## 🚀 Features

- ✅ Supports regional storefronts via CLI argument
- ✅ Uses `curl_cffi.requests` with **browser impersonation** to bypass bot detection
- ✅ Implements **robust retry logic** with `tenacity`
- ✅ Concurrent pagination scraping with `ThreadPoolExecutor`
- ✅ Saves output as deduplicated, sorted JSON

### 1. **Imports and Setup**
- `argparse`: For parsing command-line arguments (though not actively used in the snippet provided).
- `json`: For working with data (e.g., reading and parsing cookies stored in JSON format).
- `logging`: For debugging and tracking the flow of execution. It allows configurable log levels, and here, INFO and ERROR messages are logged.
- `random`: Used to randomly select a browser version for impersonation.
- `os`: Provides utilities for working with environment variables or file paths.
- `urllib.parse`: For URL encoding/decoding and constructing normalized URLs.
- `ThreadPoolExecutor` (from `concurrent.futures`)**: Enables concurrent execution of multiple threads (not yet used in the code).
- `curl_cffi.requests`**: A library for sending HTTP requests with advanced performance capabilities.
- `parsel`:  For parsing and extracting data using XPath/CSS
- `tenacity`: For auto-retry logic with backoff

### 2. **Constants and Headers**
- `BROWSER_VERSIONS`: An array of browser versions (e.g., Chrome, Edge, and Safari), used for browser impersonation during HTTP requests.
- `HEADERS`: A simulated set of HTTP headers for requests. These help bypass simple bot protection mechanisms by making requests appear as if they come from a real browser.

### 3. **Functions**
### fetch_page(url, params=None)
- `Purpose`:
Fetches a webpage using curl_cffi.requests with retry logic built in via tenacity.

- `Process`:
Randomly selects a browser version for user-agent impersonation.
Sends a GET request using curl_cffi.requests.
Parses the HTML response using parsel.Selector.

- `Returns`:
A Selector object from parsel for parsing the HTML.

- `Error Handling`:
Retries up to 5 times with exponential backoff (1s to 10s) on failure.

-🔄 `Retry Logic`:
Retries on any exception or failure up to 5 times using tenacity.

### fetch_product_links(url)
- `Purpose`:
- Extracts all product links from a category page and its paginated results on the Chloe website.

- `Process`:
Fetches the main page using fetch_page().
Extracts the country code from the URL.
Parses total product count and calculates the total number of pages.
Extracts product links from the initial page.
Builds query parameters for all remaining paginated pages.
Uses ThreadPoolExecutor to fetch and parse paginated results in parallel.
Merges all product links into a set to avoid duplicates.
Saves the final list of links to a JSON file.

-`params in Pagination`:
The params dict in fetch_product_links is a search query sent to Chloé’s backend.

A few important keys:

page: Dynamic value from 2 → total_pages
department: "jwllr" (jewelry section)
gender: "D" (likely stands for "Donna" → Women in Italian)
siteCode: extracted dynamically, represents the regional site (like EU/US)

- `Returns`:
A set of product URLs.

- `Error Handling`:
If product count or site code parsing fails, defaults to 0 or handles missing values safely.

### save_links(file_path, links)
- `Purpose`:
Stores the unique set of scraped product links into a .json file.

- `Process`:
Loads existing links from the given file (if it exists).
Merges new links with existing ones.
Writes sorted links back to the file in JSON format.

- `Returns`:
None

- `Error Handling`:
Gracefully handles invalid or empty JSON while loading existing links.

### main()
- `Purpose`:
The main driver function to read input URLs and trigger scraping based on the region.

- `Process`:
Parses the --region argument from the command line.
Loads input category URLs from chole_categories.json.
Validates the region.
Uses a thread pool to concurrently fetch product links for each category.
Logs the total number of unique products scraped.

- `Returns`:
None

- `Error Handling`:
Logs and exits on:
JSON file read errors
Invalid region not found in the input file