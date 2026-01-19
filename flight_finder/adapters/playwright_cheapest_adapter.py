"""Playwright adapter for scraping Google Flights 'Cheapest' tab."""

import re
import time
from typing import Optional
from urllib.parse import quote

from .base import FlightSearchAdapter
from models import FlightResult


class PlaywrightCheapestAdapter(FlightSearchAdapter):
    """
    Adapter using Playwright to scrape Google Flights' "Cheapest" tab.
    Waits 10 seconds for all flights to load for maximum accuracy.

    This adapter prioritizes accuracy over speed by:
    1. Launching a real browser to render JavaScript
    2. Waiting for all flight prices to populate
    3. Extracting the price from the "Cheapest" tab

    Trade-offs:
    - Slower: ~10-15 seconds per search (vs 2-3 seconds for FastFlightsAdapter)
    - More accurate: Gets the true cheapest price from Google
    - More resource-intensive: Requires Chromium browser
    """

    def __init__(self, wait_time: float = 10.0, headless: bool = True):
        """
        Initialize the Playwright adapter.

        Args:
            wait_time: Seconds to wait for flights to load (default 10.0)
            headless: Run browser in headless mode (default True)
        """
        self.wait_time = wait_time
        self.headless = headless

    def search_one_way(
        self,
        origin: str,
        dest: str,
        date: str,
        passengers: int
    ) -> Optional[FlightResult]:
        """
        Search for one-way flights using Playwright to scrape Google Flights.

        Args:
            origin: Origin airport IATA code
            dest: Destination airport IATA code
            date: Departure date (YYYY-MM-DD)
            passengers: Number of passengers

        Returns:
            FlightResult with cheapest flight price, or None if no flights found
        """
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            print("  ⚠ Playwright not installed. Run: pip install playwright && playwright install chromium")
            return None

        url = self._construct_url(origin, dest, date, passengers)

        try:
            with sync_playwright() as p:
                # Launch browser
                browser = p.chromium.launch(headless=self.headless)
                page = browser.new_page()

                # Navigate to Google Flights
                page.goto(url, timeout=30000)

                # Wait for page to load and flights to populate
                # First wait for any flight results to appear
                try:
                    page.wait_for_selector('div[role="tab"]', timeout=15000)
                except Exception:
                    # If tabs don't appear, page might have loaded differently
                    pass

                # Wait the configured time for all flights to load
                time.sleep(self.wait_time)

                # Extract cheapest price
                price = self._extract_cheapest_price(page)

                browser.close()

                if price is None:
                    return None

                return FlightResult(
                    origin=origin,
                    destination=dest,
                    date=date,
                    price_per_person=price,
                    total_price=price * passengers,
                    airline="Unknown",  # Cheapest tab only shows price
                    departure_time="",
                    arrival_time="",
                    duration_minutes=0,
                    stops=0,
                    flight_number=None,
                )

        except Exception as e:
            # Log minimal error info (avoid verbose output)
            error_type = type(e).__name__
            error_msg = str(e)[:100] if str(e) else "Unknown error"
            if '<' not in error_msg and '>' not in error_msg:
                print(f"  ⚠ Playwright error {origin}→{dest} on {date}: {error_type}")
            return None

    def _construct_url(self, origin: str, dest: str, date: str, passengers: int) -> str:
        """
        Construct Google Flights search URL.

        Uses simple direct URL construction for maintainability.

        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Date in YYYY-MM-DD format
            passengers: Number of passengers

        Returns:
            Full Google Flights URL
        """
        # IMPORTANT: Google Flights expects "Flights to [dest] from [origin]" format
        # Using "Flights from [origin] to [dest]" does NOT work and just loads the homepage
        query = f"Flights to {dest} from {origin} on {date}"
        encoded_query = quote(query)

        # Start with basic search URL
        url = f"https://www.google.com/travel/flights?q={encoded_query}"

        # Add passenger count if not default (1 adult)
        if passengers > 1:
            url += f"&passengers={passengers}"

        return url

    def _extract_cheapest_price(self, page) -> Optional[float]:
        """
        Extract price from the "Cheapest" tab.

        Searches all tabs for one containing "cheapest" text and extracts the price.

        Args:
            page: Playwright Page object

        Returns:
            Price as float, or None if not found
        """
        try:
            # Strategy 1: Find tab with "Cheapest" text
            all_tabs = page.query_selector_all('div[role="tab"]')
            for tab in all_tabs:
                tab_text = tab.inner_text().lower()
                if 'cheapest' in tab_text:
                    # Found the cheapest tab, extract price from it
                    # Look for price with class hXU5Ud (with or without aA5Mwe)
                    price_elem = tab.query_selector('span.hXU5Ud')
                    if price_elem:
                        price_text = price_elem.inner_text()
                        return self._parse_price(price_text)

            # Strategy 2: If no "Cheapest" tab found, try any visible price
            # This is a fallback in case Google's UI changed
            price_elems = page.query_selector_all('span.hXU5Ud')
            if price_elems:
                # Take the first price found
                price_text = price_elems[0].inner_text()
                return self._parse_price(price_text)

            # No price found
            return None

        except Exception:
            return None

    def _parse_price(self, price_str: str) -> Optional[float]:
        """
        Parse price string like '$450' or '450 US dollars' to float.

        Args:
            price_str: Price string from webpage

        Returns:
            Price as float, or None if parsing fails
        """
        if not price_str:
            return None

        # Remove currency symbols, commas, and text
        # Extract just the numeric part
        cleaned = re.sub(r'[^\d.]', '', str(price_str))

        try:
            return float(cleaned) if cleaned else None
        except ValueError:
            return None
