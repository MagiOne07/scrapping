
doc_content = """
# Crawler Class - Main Parts Documentation

## Overview

The `Crawler` class is designed to help automate web scraping tasks for different platforms and regions. It handles loading cookies/headers, fetching pages (optionally impersonating browsers), saving HTML snapshots, cleaning HTML text, validating input files, reading JSON data, and exporting results.

## Key Methods

### 1. `__init__(self, platform: str, region: str, crawler_path: str = None)`

- Initializes crawler with platform and region.
- Sets up a logger.

### 2. `load_cookies_headers(self, platform, region) -> tuple`

- Loads cookies JSON for the platform-region from `configs/cookies/<platform>.json`.
- Returns cookies and headers dictionaries.
- Logs errors if file missing or invalid.

### 3. `read_input_file(self, platform: str) -> dict or list or None`

- Reads input URLs/categories from `input_files/<platform>_categories.json`.
- Returns parsed JSON or None if missing/error.

### 4. `fetch_page(self, **kwargs) -> requests.Response`

- Fetches a webpage with retries.
- Supports both Python `requests` and optional `curl_cffi` for browser impersonation.
- Parameters include `url`, `headers`, `cookies`, `method`, and `use_impersonate`.

### 5. `pagesave(self, response, platform, region, page_hash, crawler_type)`

- Saves the raw HTML response to disk in a date- and platform-specific folder.
- Path example: `pages/YYYYMMDD/prada_pl/us/<page_hash>.html`.

### 6. `clean_text(self, text: str) -> str`

- Strips HTML tags and normalizes whitespace.
- Returns clean text string.

### 7. `validate_input_files(self, platform, region) -> tuple`

- Checks existence of required input files: listing links and materials JSON.
- Returns file paths or `(None, None)` if missing.

### 8. `read_material_links_file(self, materials_file, links_file) -> tuple`

- Loads materials and listing JSON data.
- Exits program if errors occur.

### 9. `file_export(self, platform, region, data_list)`

- Exports scraped data to Excel and JSON.
- Uses a fixed schema for product attributes.
- Saves to `output_files/<platform>/<region>/YYYYMMDD/`.

---

## Usage Example

```python
crawler = Crawler("prada", "us")

cookies, headers = crawler.load_cookies_headers("prada", "us")

input_data = crawler.read_input_file("prada")

response = crawler.fetch_page(
    url="https://www.prada.com/us/en/men/products/shoes.html",
    headers=headers,
    cookies=cookies,
    use_impersonate=True
)

crawler.pagesave(response, "prada", "us", "abcd1234", "pl")

clean_description = crawler.clean_text("<p>Nice shoe</p>")

links_file, materials_file = crawler.validate_input_files("prada", "us")

if links_file and materials_file:
    materials, links = crawler.read_material_links_file(materials_file, links_file)

crawler.file_export("prada", "us", data_list=[{...}])
