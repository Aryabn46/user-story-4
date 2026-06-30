# Book Scraper — Project Documentation

**User Story 4:** Scrape Book Data from "Books to Scrape" Website

## 1. Business Context

A data analyst needs structured pricing, rating, and stock-availability data
for ~1,000 books listed on the public demo site
[books.toscrape.com](http://books.toscrape.com/). This script automates that
collection so the analyst can run trend, pricing, and stock-availability
analysis in a spreadsheet or BI tool, instead of manually copying data from
the website.

## 2. Business Flow

```
 ┌────────────────────┐
 │ Start at page 1     │
 │ (catalogue/page-1)  │
 └─────────┬──────────┘
           │
           ▼
 ┌────────────────────┐
 │ Fetch page (HTTP)   │◄────────────────────┐
 │  - retry on error   │                     │
 │  - stop on 404      │                     │
 └─────────┬──────────┘                     │
           │                                 │
           ▼                                 │
 ┌────────────────────┐                      │
 │ Parse each book     │                     │
 │  - title, price      │                     │
 │  - rating            │                     │
 │  - availability      │                     │
 │  - product URL        │                     │
 │  - skip + log if any  │                     │
 │    field is missing  │                     │
 └─────────┬──────────┘                     │
           │                                 │
           ▼                                 │
 ┌────────────────────┐                      │
 │ Look for "next" link│──── yes ─────────────┘
 └─────────┬──────────┘
           │ no
           ▼
 ┌────────────────────┐
 │ Write all collected │
 │ books to CSV file   │
 │ (books_data.csv)    │
 └────────────────────┘
```

**Step-by-step:**

1. **Start** at the first catalogue page.
2. **Fetch** the page over HTTP, with automatic retries on transient
   failures (timeouts, 5xx errors). A 404 is treated as "no such page,"
   which naturally ends pagination if reached unexpectedly.
3. **Parse** every book listing (`article.product_pod`) on the page,
   extracting Title, Price, Rating, Availability, and the Product URL.
   - If any required field is missing or malformed for a given book, that
     single book is skipped and a warning is logged — the run continues.
4. **Paginate**: look for the "next" link at the bottom of the page. If
   found, repeat from step 2 with the new URL. If not found, this was the
   last page.
5. **Save**: once all pages have been processed, write every successfully
   parsed book to `books_data.csv`.

## 3. Output

`books_data.csv` with columns, in order:

| Column        | Description                                   |
|---------------|------------------------------------------------|
| Title         | Book title                                     |
| Price         | Price including currency symbol (e.g. `£51.77`)|
| Rating        | Integer 1–5 (parsed from star rating)          |
| Availability  | `In stock` / `Out of stock`                    |
| URL           | Absolute URL to the book's product page        |

## 4. Error Handling Strategy

| Scenario                          | Behavior                                              |
|------------------------------------|--------------------------------------------------------|
| A book is missing title/price/etc. | Skip that book, log a warning, continue scraping       |
| HTTP request times out / fails     | Retry up to 3 times with a short backoff                |
| HTTP 404                            | Treated as "page doesn't exist" — stop pagination       |
| HTTP 5xx after retries exhausted   | Logged as an error; that page is skipped                |
| No books scraped at all            | Script exits with a non-zero status and logs an error  |

All warnings/errors are written to both the console and `scraper_errors.log`
so a permanent record exists after the run finishes.

## 5. How to Run

```bash
pip install -r requirements.txt
python scraper.py
```

This produces `books_data.csv` in the current directory and `scraper_errors.log`
alongside it.

## 6. How to Test

The test suite runs fully offline using saved HTML fixtures (no live network
access to books.toscrape.com is required), so it's safe to run in CI:

```bash
pip install -r requirements.txt
pytest test_scraper.py -v
```

### Test Cases Implemented

| # | Test Case                          | Test Function                          |
|---|--------------------------------------|------------------------------------------|
| 1 | Verify CSV File Download             | `test_csv_file_is_created`               |
| 2 | Verify CSV File Extraction           | `test_csv_contains_expected_rows`        |
| 3 | Validate File Type and Format        | `test_csv_file_type_and_format`          |
| 4 | Validate Data Structure              | `test_csv_column_structure`              |
| 5 | Handle Missing or Invalid Data       | `test_skips_books_with_missing_fields`   |

Three supporting unit tests (`test_parse_book_raises_on_missing_price`,
`test_fetch_page_returns_none_on_404`) verify the lower-level building
blocks behind test cases 5 and the retry/404 logic.

## 7. Project Files

```
book_scraper/
├── scraper.py            # Main scraping script (heavily commented)
├── test_scraper.py       # Test suite (pytest), runs offline via fixtures
├── requirements.txt      # Python dependencies
├── tests/
│   ├── sample_page_1.html   # Mock catalogue page (includes a bad record)
│   └── sample_page_2.html   # Mock catalogue page (last page, no "next")
└── docs/
    └── PROJECT_DOCUMENTATION.md   # This file
```

## 8. Known Limitation in This Environment

This script was developed and unit-tested in a sandboxed environment whose
network access is restricted to a small allow-list of domains (PyPI, GitHub,
npm, etc.) and does **not** include `books.toscrape.com`. As a result, the
script could not be run live against the real site from inside that sandbox.
It has been validated against realistic offline fixtures that mirror the
site's exact HTML structure, and is ready to run as-is on any machine with
normal internet access — simply run `python scraper.py`.
