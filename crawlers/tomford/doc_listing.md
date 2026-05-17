# `doc_listing.py` Documentation

## Overview

The `doc_listing.py` script is designed to scrape product links from the **tomford** platform using the Scrape.do API, and supports regional configurations and multithreaded processing. It integrates with a custom `Crawler` utility and logging module for scraping and monitoring.

---

## Features

- Argument parsing for customizable execution
- Logging with `ScrapperLogger`
- Multithreaded URL scraping with `ThreadPoolExecutor`
- Paginated product scraping and link aggregation
- Proxy request routing using Scrape.do
- HTML parsing using XPath (`parsel`)
- JSON export of scraped product links

---

## Usage

```bash
python doc_listing.py --platform tomford --region us --con_threads 5
```

**Arguments:**
- `--platform`: Brand name (e.g., "tomford")
- `--region`: Region code (e.g., "us")
- `--con_threads`: Number of concurrent threads (e.g., 5)
---

## Functions

### `parse_links(response, data_list, b_url)`

**Description:** Extracts product links from an HTTP response and appends them to a list.

**Args:**
- `response`: HTTP response object
- `data_list`: List to collect links
- `b_url`: Base URL for constructing full links

**Returns:** `bool` — Whether a "next page" exists

---

### `process_url(base_url, token, cookies, headers, region, platform)`

**Description:** Handles scraping of paginated product listings for a single category.

**Args:**
- `base_url`: The base category URL
- `token`: Scrape.do API token
- `cookies`: Cookie dictionary
- `headers`: HTTP headers
- `region`: Target region
- `platform`: Brand/platform name

**Returns:** `list` — Unique product URLs scraped

---

### `main()`

**Description:** Driver function for loading configurations, scraping product listings, and saving results.

**Workflow:**
1. Load API token
2. Load cookies/headers
3. Read category URLs from file
4. Process each URL in parallel
5. Export all collected product links

---

## Integration

- `Crawler` class methods used:
  - `get_base_url()`
  - `fetch_page()`
  - `pagesave()`
  - `load_cookies_headers()`
  - `read_input_file()`
  - `export_listing_file()`

- Logging through:
  - `ScrapperLogger`

---

## Output

Saves product links in JSON format using `export_listing_file()`.

---

## Error Handling

- Logs exceptions for failed HTTP requests, page saves, link parsing, and I/O errors.
- Catches exceptions in threaded tasks to avoid thread pool failure.

---

## Environment Variables

- `scrapedo_token`: Required Scrape.do API token

---

## Dependencies

```bash
pip install python-dotenv parsel
```

---