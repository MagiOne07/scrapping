---------------------

# Overview

This module is responsible for parsing product detail pages (PDP) from the **tomford** website. It extracts and processes key attributes such as product name, price, materials, gemstones, diamonds, size, and images. The scraped data is stored in a queue for downstream processing.

# Usage

```bash
python doc_pdp.py --platform tomford --region cn --con_threads 5
```

# Arguments

| Argument        | Description                         |
| --------------- | ----------------------------------- |
| `--platform`    | Brand name (e.g., `tomford`)        |
| `--region`      | Region code (e.g., `cn`)            |
| `--con_threads` | Number of concurrent threads to use |

# Environment Setup

* Loads environment variables using `python-dotenv`
* Logging configured via `ScrapperLogger`
* Utility functions and session setup provided via custom `Crawler` class

# Main Functions

## `parse_material_data()`

Parses material, diamond, gemstone, and size information from HTML.

**Parameters:**

* `html_content`: parsed HTML content from lxml
* `description`: primary product description
* `data`: dictionary to store extracted data
* `materials_data`: reference data for materials
* `region`: region string

## `parse_data()`

Orchestrates parsing of all product details and stores structured data in a queue.

**Extracted Data:**

* Product name
* Price & currency
* Descriptions (1, 2, and optional 3)
* Product URL and image URL
* Material, gemstones, diamonds, sizes, and color

## `fetch_product_data()`

Fetches HTML content using the Scrape.do API and passes it to the parser.

**Parameters:**

* `link`: URL of the product page
* `token`: API token for scrape.do
* `cookies`: cookies for HTTP request
* `headers`: headers for HTTP request
* `materials_data`: material reference data
* `platform`: brand/platform
* `region`: regional domain

# Script Entry Point

In the `__main__` block:

* Validates input files
* Loads cookies, headers, material and product link data
* Manages thread execution for fetching product pages

# Dependencies

* `argparse`, `os`, `re`, `json`, `datetime`
* `concurrent.futures`, `queue`, `sys`, `logging`
* `lxml.html` for HTML parsing
* `.env` management via `dotenv`

# Data Flow

1. CLI Args ➜ Validate input files
2. Load cookies, headers ➜ Loop through product URLs
3. Scrape each product page ➜ Parse with `parse_data`
4. Extracted data pushed to `data_queue`

# Logging

Logs key parsing errors and warnings using `ScrapperLogger`.

# Output

* HTML responses saved per product using a hashed filename
* Data stored in `data_queue` for later use

# Notes

* Includes robust multilingual support for materials, diamonds, and gemstones.
* Multiple fallback mechanisms implemented for data extraction

---

**End of Documentation**
