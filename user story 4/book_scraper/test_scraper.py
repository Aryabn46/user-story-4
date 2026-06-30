"""
test_scraper.py
================

Test suite for scraper.py, covering the 5 required test cases, in order:

1. Verify CSV File Download   -> test_csv_file_is_created
2. Verify CSV File Extraction -> test_csv_contains_expected_rows
3. Validate File Type/Format  -> test_csv_file_type_and_format
4. Validate Data Structure    -> test_csv_column_structure
5. Handle Missing/Invalid Data-> test_skips_books_with_missing_fields

Network calls are mocked using saved HTML fixtures (tests/sample_page_1.html,
tests/sample_page_2.html) so the suite runs fully offline and deterministically,
without depending on books.toscrape.com being reachable.

Run with:  pytest test_scraper.py -v -s
(the -s flag shows the print statements inside each test, so you can see
exactly what data was checked at each step)
"""

import csv
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import scraper

FIXTURES_DIR = Path(__file__).parent / "tests"


def load_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


class FakeResponse:
    """Minimal stand-in for requests.Response, only what scraper.py touches."""

    def __init__(self, text: str, status_code: int = 200):
        self.text = text
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise scraper.requests.exceptions.HTTPError(f"{self.status_code} error")


@pytest.fixture
def mock_session_two_pages():
    """
    A fake requests.Session whose .get() returns page 1, then page 2,
    simulating pagination across two catalogue pages.
    """
    page1_html = load_fixture("sample_page_1.html")
    page2_html = load_fixture("sample_page_2.html")

    session = MagicMock()
    session.get.side_effect = [
        FakeResponse(page1_html),
        FakeResponse(page2_html),
    ]
    return session


# -
# Test Case 1: Verify CSV File Download (i.e. the file actually gets created)
# -

def test_csv_file_is_created(tmp_path, mock_session_two_pages):
    output_file = tmp_path / "books_data.csv"

    with patch("scraper.requests.Session") as session_cls:
        session_cls.return_value.__enter__.return_value = mock_session_two_pages
        books = scraper.scrape_all_books(start_url="http://fake/page-1.html")

    scraper.save_books_to_csv(books, filepath=str(output_file))

    print(f"\n[Test Case 1] Expected CSV path: {output_file}")
    print(f"[Test Case 1] File exists on disk: {output_file.exists()}")
    print(f"[Test Case 1] File size: {output_file.stat().st_size if output_file.exists() else 0} bytes")

    assert output_file.exists(), "CSV file was not created on disk"
    assert output_file.stat().st_size > 0, "CSV file is empty"


# -
# Test Case 2: Verify CSV File Extraction (correct number/content of rows)
# -

def test_csv_contains_expected_rows(tmp_path, mock_session_two_pages):
    output_file = tmp_path / "books_data.csv"

    with patch("scraper.requests.Session") as session_cls:
        session_cls.return_value.__enter__.return_value = mock_session_two_pages
        books = scraper.scrape_all_books(start_url="http://fake/page-1.html")
    scraper.save_books_to_csv(books, filepath=str(output_file))

    with open(output_file, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    print(f"\n[Test Case 2] Rows extracted from CSV: {len(rows)}")
    print(f"[Test Case 2] First row: {rows[0]}")

    assert len(rows) == 3
    assert rows[0]["Title"] == "A Light in the Attic"
    assert rows[0]["Price"] == "£51.77"
    assert rows[0]["Rating"] == "3"
    assert rows[0]["Availability"] == "In stock"
    assert rows[0]["URL"].endswith("a-light-in-the-attic_1000/index.html")


# -
# Test Case 3: Validate File Type and Format
# -

def test_csv_file_type_and_format(tmp_path, mock_session_two_pages):
    output_file = tmp_path / "books_data.csv"

    with patch("scraper.requests.Session") as session_cls:
        session_cls.return_value.__enter__.return_value = mock_session_two_pages
        books = scraper.scrape_all_books(start_url="http://fake/page-1.html")
    scraper.save_books_to_csv(books, filepath=str(output_file))

    # Correct extension
    assert output_file.suffix == ".csv"

    # Must be parseable as valid CSV (well-formed, consistent column count)
    with open(output_file, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)

    header = rows[0]
    print(f"\n[Test Case 3] File extension: {output_file.suffix}")
    print(f"[Test Case 3] Header row: {header}")
    print(f"[Test Case 3] Total rows incl. header: {len(rows)}")

    assert header == ["Title", "Price", "Rating", "Availability", "URL"]
    for data_row in rows[1:]:
        assert len(data_row) == len(header), "Row has wrong number of columns"


# -
# Test Case 4: Validate Data Structure (column names/order, data types)
# -

def test_csv_column_structure(tmp_path, mock_session_two_pages):
    output_file = tmp_path / "books_data.csv"

    with patch("scraper.requests.Session") as session_cls:
        session_cls.return_value.__enter__.return_value = mock_session_two_pages
        books = scraper.scrape_all_books(start_url="http://fake/page-1.html")
    scraper.save_books_to_csv(books, filepath=str(output_file))

    with open(output_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["Title", "Price", "Rating", "Availability", "URL"]
        print(f"\n[Test Case 4] Column order verified: {reader.fieldnames}")

        for row in reader:
            print(f"[Test Case 4] Checking row: {row}")
            assert row["Title"], "Title should never be empty in saved rows"
            assert row["Price"].startswith("£ "), "Price should retain currency symbol"
            assert row["Rating"] in {"1", "2", "3", "4", "5"}, "Rating must be 1-5"
            assert row["Availability"] in {"In stock", "Out of stock"}
            assert row["URL"].startswith("http"), "URL should be absolute"


# -
# Test Case 5: Handle Missing or Invalid Data
# -

def test_skips_books_with_missing_fields(mock_session_two_pages):
    """
    sample_page_1.html intentionally contains one book with a blank price.
    The scraper must skip that single book (logging a warning) while still
    successfully collecting the other valid books, rather than crashing.
    """
    with patch("scraper.requests.Session") as session_cls:
        session_cls.return_value.__enter__.return_value = mock_session_two_pages
        books = scraper.scrape_all_books(start_url="http://fake/page-1.html")

    titles = [b.title for b in books]

    print(f"\n[Test Case 5] Books collected: {len(books)} -> {titles}")
    print("[Test Case 5] 'Missing Price Book' was correctly excluded "
          "because its price field was blank.")

    # 2 valid books on page 1 + 1 valid book on page 2 = 3 total.
    # "Missing Price Book" must NOT be present.
    assert "Missing Price Book" not in titles
    assert len(books) == 3
    assert "A Light in the Attic" in titles
    assert "Soumission" in titles


# -
# Supporting unit tests (not part of the 5 required cases, but back them up)
# -

def test_parse_book_raises_on_missing_price():
    """Directly unit-test that parse_book flags a missing price as invalid."""
    from bs4 import BeautifulSoup

    html = """
    <article class="product_pod">
      <p class="star-rating Two"></p>
      <h3><a href="book.html" title="No Price Here">No Price Here</a></h3>
      <p class="price_color"></p>
      <p class="instock availability">In stock</p>
    </article>
    """
    article = BeautifulSoup(html, "html.parser").select_one("article.product_pod")
    with pytest.raises(ValueError, match="Missing price"):
        scraper.parse_book(article, "http://fake/page-1.html")


def test_fetch_page_returns_none_on_404():
    """A 404 response should be treated as 'no more pages', not a crash."""
    session = MagicMock()
    session.get.return_value = FakeResponse("", status_code=404)
    result = scraper.fetch_page("http://fake/page-99.html", session)
    assert result is None


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v", "-s"]))
