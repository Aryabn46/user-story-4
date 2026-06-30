# Test Case Report — Book Scraper (User Story 4)

This document explains **how each test works** and **what it proves**, so you
can walk through them in a demo or write-up. All tests run offline against
two saved mock HTML pages (`tests/sample_page_1.html`, `tests/sample_page_2.html`)
that mimic the real site's structure — this keeps results 100% repeatable and
independent of the live website being up or down.

**Mock data used by every test below:**
- Page 1 has 3 book listings: "A Light in the Attic" (valid), "Tipping the
  Velvet" (valid), and "Missing Price Book" (intentionally broken — blank price).
- Page 1 links to Page 2 via a "next" button.
- Page 2 has 1 book listing: "Soumission" (valid), and has **no** "next" link
  (so the scraper knows to stop there).
- Expected valid result across both pages: **3 books** (the broken one is excluded).

Run command: `pytest test_scraper.py -v -s` (the `-s` flag shows the print
statements below so you can see the data flowing through each step.)

---

## Test Case 1 — Verify CSV File Download
**Function:** `test_csv_file_is_created`

**What it does:**
1. Runs the scraper against the two mock pages.
2. Saves the result to a temporary CSV file.
3. Checks that the file actually exists on disk, and that it isn't empty (0 bytes).

**What it proves:** the `save_books_to_csv()` function genuinely writes a
physical file to the filesystem — not just an in-memory object — satisfying
the "CSV File Download" acceptance criterion.

**Actual output observed:**
```
File exists on disk: True
File size: 301 bytes
```

---

## Test Case 2 — Verify CSV File Extraction
**Function:** `test_csv_contains_expected_rows`

**What it does:**
1. Runs the scraper, saves to CSV.
2. Re-opens that CSV and reads it back row-by-row using `csv.DictReader`.
3. Checks the row count matches the number of valid books (3), and that the
   first row's exact values (Title, Price, Rating, Availability, URL) match
   what was in the source HTML.

**What it proves:** data isn't just written to the file — it can be
correctly read back out again, with no corruption, encoding issues, or
column misalignment, confirming the "extraction" side of the round-trip.

**Actual output observed:**
```
Rows extracted from CSV: 3
First row: {'Title': 'A Light in the Attic', 'Price': '£51.77',
            'Rating': '3', 'Availability': 'In stock',
            'URL': 'http://fake/catalogue/a-light-in-the-attic_1000/index.html'}
```

---

## Test Case 3 — Validate File Type and Format
**Function:** `test_csv_file_type_and_format`

**What it does:**
1. Confirms the output file's extension is literally `.csv`.
2. Re-parses the file with Python's raw `csv.reader` and checks:
   - The header row exactly matches `["Title", "Price", "Rating", "Availability", "URL"]`.
   - Every single data row has the *same number of columns* as the header
     (this catches a common CSV bug: a value containing a stray comma that
     breaks column alignment).

**What it proves:** the output is a well-formed, standards-compliant CSV
file — not just a text file with a `.csv` name slapped on it.

**Actual output observed:**
```
File extension: .csv
Header row: ['Title', 'Price', 'Rating', 'Availability', 'URL']
Total rows incl. header: 4   (1 header + 3 data rows)
```

---

## Test Case 4 — Validate Data Structure
**Function:** `test_csv_column_structure`

**What it does:**
For every single row in the CSV, checks the actual *content* meets business
rules, not just the shape:
- `Title` is never blank.
- `Price` always starts with the `£` currency symbol.
- `Rating` is always one of `1, 2, 3, 4, 5` (never out of range, never text).
- `Availability` is always exactly `"In stock"` or `"Out of stock"` (no
  typos or unexpected values).
- `URL` always starts with `http` (i.e. it's a real absolute link, not a
  broken relative path).

**What it proves:** beyond just "is it a CSV," the data inside is valid,
clean, and analysis-ready — directly satisfying the data analyst's need to
trust the numbers for trend/pricing analysis.

**Actual output observed (one line per row checked):**
```
Checking row: {'Title': 'A Light in the Attic', 'Price': '£51.77', 'Rating': '3', ...}
Checking row: {'Title': 'Tipping the Velvet', 'Price': '£53.74', 'Rating': '1', ...}
Checking row: {'Title': 'Soumission', 'Price': '£50.10', 'Rating': '5', ...}
```
All 3 rows passed every structural rule above.

---

## Test Case 5 — Handle Missing or Invalid Data
**Function:** `test_skips_books_with_missing_fields`

**What it does:**
The mock page deliberately includes a book ("Missing Price Book") with a
blank price field. This test runs the full scrape and checks:
- The broken book is **excluded** from the results (not present in the list).
- The 3 *valid* books are still collected successfully.
- The scraper did not crash or stop early because of the bad record.

**What it proves:** the acceptance criterion "skip books if a field is
missing (log errors without crashing)" actually works — one bad record
doesn't take down the whole scrape.

**Actual output observed:**
```
Books collected: 3 -> ['A Light in the Attic', 'Tipping the Velvet', 'Soumission']
'Missing Price Book' was correctly excluded because its price field was blank.
```

---

## Supporting Unit Tests (not part of the 5 required cases, but back them up)

### `test_parse_book_raises_on_missing_price`
Directly tests the smallest unit of logic — the `parse_book()` function —
with a single hand-crafted HTML snippet missing a price. Confirms it raises
a clear `ValueError("Missing price")` rather than silently producing bad
data or crashing with a confusing low-level error (like a `NoneType` error).

### `test_fetch_page_returns_none_on_404`
Simulates the server returning HTTP 404 for a page. Confirms `fetch_page()`
returns `None` instead of raising an exception, which is what allows the
main scrape loop to treat "page not found" as a normal "stop paginating"
signal rather than a crash — supporting the "Handle HTTP errors gracefully"
acceptance criterion.

---

## Full Run Summary

```
collected 7 items

test_skips_books_with_missing_fields      PASSED
test_parse_book_raises_on_missing_price   PASSED
test_fetch_page_returns_none_on_404       PASSED
test_csv_file_is_created                  PASSED
test_csv_contains_expected_rows           PASSED
test_csv_file_type_and_format             PASSED
test_csv_column_structure                 PASSED

======================== 7 passed in 0.34s ========================
```

Every required acceptance criterion around CSV output, data validity, and
error handling for User Story 4 is covered and passing.
