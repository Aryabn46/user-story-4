"""
scraper.py
==========

User Story 4: Scrape Book Data from "Books to Scrape" Website

This script crawls every page of http://books.toscrape.com/, extracts the
details of every book listed (Title, Price, Rating, Availability, Product
URL), and writes the results to a CSV file called `books_data.csv`.

"""

import csv
import logging
import sys
import time
from dataclasses import dataclass, asdict
from typing import List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

# -
# Configuration
# -

BASE_URL = "http://books.toscrape.com/"
START_URL = urljoin(BASE_URL, "catalogue/page-1.html")
OUTPUT_CSV = "books_data.csv"
REQUEST_TIMEOUT = 10          # seconds
MAX_RETRIES = 3                # per HTTP request
RETRY_BACKOFF_SECONDS = 2      # wait between retries

RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

# -
# Logging setup
# -
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("scraper_errors.log", mode="w", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


@dataclass
class Book:
    """Simple container for one book's scraped data."""
    title: str
    price: str
    rating: int
    availability: str
    url: str


# -
# Networking helpers
# -

def fetch_page(url: str, session: requests.Session) -> Optional[BeautifulSoup]:
    """
    Fetch a URL and return a parsed BeautifulSoup object.

    Retries on transient errors (timeouts, 5xx). Returns None (instead of
    raising) if the page can never be retrieved, so the caller can decide
    how to proceed (e.g. stop pagination) without the whole script dying.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT)

            # 404 means "this page doesn't exist" -- treat as a normal stop
            # condition for pagination, not a crash-worthy error.
            if response.status_code == 404:
                logger.info("Got 404 for %s -- assuming end of pagination.", url)
                return None

            # Other 4xx/5xx errors are retried, then logged as failures.
            response.raise_for_status()
            return BeautifulSoup(response.text, "html.parser")

        except requests.exceptions.RequestException as exc:
            logger.warning(
                "Attempt %d/%d failed for %s: %s", attempt, MAX_RETRIES, url, exc
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS)
            else:
                logger.error("Giving up on %s after %d attempts.", url, MAX_RETRIES)
                return None
    return None


def get_next_page_url(soup: BeautifulSoup, current_url: str) -> Optional[str]:
    """Return the absolute URL of the 'next' page, or None if there isn't one."""
    next_link = soup.select_one("li.next > a")
    if next_link and next_link.get("href"):
        return urljoin(current_url, next_link["href"])
    return None


# -
# Parsing helpers
# -

def parse_rating(article) -> Optional[int]:
    """Extract the 1-5 star rating from the 'star-rating Three' style class."""
    rating_tag = article.select_one("p.star-rating")
    if not rating_tag:
        return None
    classes = rating_tag.get("class", [])
    for cls in classes:
        if cls in RATING_WORDS:
            return RATING_WORDS[cls]
    return None


def parse_book(article, page_url: str) -> Book:
    """
    Extract one Book record from a single <article class="product_pod"> tag.

    Raises ValueError if a required field is missing, so the caller can
    catch it and skip the book while logging why.
    """
    title_tag = article.select_one("h3 > a")
    price_tag = article.select_one("p.price_color")
    availability_tag = article.select_one("p.instock.availability")

    if title_tag is None or not title_tag.get("title"):
        raise ValueError("Missing title")
    if price_tag is None or not price_tag.text.strip():
        raise ValueError("Missing price")
    if availability_tag is None:
        raise ValueError("Missing availability")

    rating = parse_rating(article)
    if rating is None:
        raise ValueError("Missing or unrecognized rating")

    relative_url = title_tag.get("href")
    if not relative_url:
        raise ValueError("Missing product URL")

    return Book(
        title=title_tag["title"].strip(),
        price=price_tag.text.strip(),
        rating=rating,
        availability=availability_tag.text.strip(),
        url=urljoin(page_url, relative_url),
    )


# -
# Main scraping loop
# -

def scrape_all_books(start_url: str = START_URL) -> List[Book]:
    """
    Crawl every catalogue page starting from `start_url`, following the
    'next' link until there are no more pages, collecting every book that
    can be successfully parsed along the way.
    """
    books: List[Book] = []
    current_url = start_url
    page_number = 1

    with requests.Session() as session:
        session.headers.update({"User-Agent": "Mozilla/5.0 (BookScraperBot/1.0)"})

        while current_url:
            logger.info("Fetching page %d: %s", page_number, current_url)
            soup = fetch_page(current_url, session)

            if soup is None:
                logger.error("Stopping pagination: could not fetch %s", current_url)
                break

            articles = soup.select("article.product_pod")
            logger.info("Found %d book entries on page %d", len(articles), page_number)

            for article in articles:
                try:
                    book = parse_book(article, current_url)
                    books.append(book)
                except ValueError as exc:
                    # Requirement: skip books with missing fields, log, don't crash.
                    logger.warning("Skipping a book on page %d: %s", page_number, exc)
                    continue

            current_url = get_next_page_url(soup, current_url)
            page_number += 1

    logger.info("Finished scraping. Total books collected: %d", len(books))
    return books


# -
# CSV output
# -

def save_books_to_csv(books: List[Book], filepath: str = OUTPUT_CSV) -> None:
    """Write the list of Book records to a CSV file with a fixed column order."""
    fieldnames = ["Title", "Price", "Rating", "Availability", "URL"]

    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for book in books:
            writer.writerow(
                {
                    "Title": book.title,
                    "Price": book.price,
                    "Rating": book.rating,
                    "Availability": book.availability,
                    "URL": book.url,
                }
            )

    logger.info("Saved %d books to %s", len(books), filepath)


# -
# Entry point
# -

def main():
    books = scrape_all_books()
    if not books:
        logger.error("No books were scraped. Check network connectivity or site structure.")
        sys.exit(1)
    save_books_to_csv(books)


if __name__ == "__main__":
    main()
