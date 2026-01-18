"""Search logging for flight search validation and debugging."""

import logging
import os
from datetime import datetime
from typing import Optional

from models import FlightResult


class SearchLogger:
    """
    Creates per-search-session log files for validating flight search calls.
    
    Each user search session gets its own log file with timestamps, routes searched,
    API responses, cache hits, and generated booking links for manual validation.
    """

    LOG_DIR = "logs"

    def __init__(self, session_id: Optional[str] = None):
        """
        Initialize search logger with a unique session.
        
        Args:
            session_id: Optional custom session ID. If not provided, 
                       generates one from current timestamp.
        """
        self.session_id = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = None
        self.logger = None
        self._setup_logger()

    def _setup_logger(self):
        """Set up file logger for this search session."""
        # Ensure logs directory exists
        os.makedirs(self.LOG_DIR, exist_ok=True)
        
        self.log_file = os.path.join(self.LOG_DIR, f"search_{self.session_id}.log")
        
        # Create a unique logger for this session
        self.logger = logging.getLogger(f"flight_search_{self.session_id}")
        self.logger.setLevel(logging.DEBUG)
        
        # Avoid duplicate handlers if logger already exists
        if not self.logger.handlers:
            # File handler - detailed logging
            file_handler = logging.FileHandler(self.log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            
            # Format with timestamp
            formatter = logging.Formatter(
                '%(asctime)s | %(levelname)-8s | %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
        
        # Log session start
        self.logger.info("=" * 70)
        self.logger.info(f"FLIGHT SEARCH SESSION STARTED: {self.session_id}")
        self.logger.info("=" * 70)

    def log_search_params(self, params: dict):
        """
        Log the search parameters at session start.
        
        Args:
            params: Dictionary of search parameters
        """
        self.logger.info("SEARCH PARAMETERS:")
        self.logger.info(f"  Origins: {params.get('origin_airports', [])}")
        self.logger.info(f"  Destinations: {params.get('dest_airports', [])}")
        self.logger.info(f"  Passengers: {params.get('passengers', 'N/A')}")
        self.logger.info(f"  Departure: {params.get('departure_date', 'N/A')} (±{params.get('departure_flexibility', 0)} days)")
        if params.get('is_roundtrip'):
            self.logger.info(f"  Return: {params.get('return_date', 'N/A')} (±{params.get('return_flexibility', 0)} days)")
        self.logger.info(f"  Trip type: {'Roundtrip' if params.get('is_roundtrip') else 'One-way'}")
        self.logger.info(f"  Budget: ${params.get('budget', 'N/A')}")
        if params.get('stopover_codes'):
            self.logger.info(f"  Stopovers: {params.get('stopover_codes', [])}")
            self.logger.info(f"  Stopover days: {params.get('min_stopover_days', 0)}-{params.get('max_stopover_days', 0)}")
        self.logger.info("-" * 70)

    def log_search_request(
        self,
        origin: str,
        dest: str,
        date: str,
        passengers: int
    ):
        """
        Log an outgoing search request.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date
            passengers: Number of passengers
        """
        google_flights_url = self._build_google_flights_url(origin, dest, date, passengers)
        
        self.logger.info(f"SEARCH REQUEST: {origin} -> {dest} on {date} ({passengers} pax)")
        self.logger.debug(f"  Validation URL: {google_flights_url}")

    def log_cache_hit(
        self,
        origin: str,
        dest: str,
        date: str,
        result: Optional[FlightResult]
    ):
        """
        Log a cache hit.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date
            result: Cached FlightResult or None
        """
        if result:
            self.logger.info(
                f"CACHE HIT: {origin} -> {dest} on {date} | "
                f"${result.price_per_person}/person | {result.airline or 'Unknown'}"
            )
        else:
            self.logger.info(f"CACHE HIT: {origin} -> {dest} on {date} | No flights (cached)")

    def log_api_response(
        self,
        origin: str,
        dest: str,
        date: str,
        passengers: int,
        result: Optional[FlightResult],
        response_time_ms: Optional[float] = None
    ):
        """
        Log an API response.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date
            passengers: Number of passengers
            result: FlightResult or None if no flights found
            response_time_ms: Response time in milliseconds
        """
        timing = f" ({response_time_ms:.0f}ms)" if response_time_ms else ""
        
        if result:
            self.logger.info(
                f"API RESPONSE{timing}: {origin} -> {dest} on {date} | "
                f"${result.price_per_person}/person (${result.total_price} total) | "
                f"{result.airline or 'Unknown'} | "
                f"{result.departure_time or '?'}-{result.arrival_time or '?'} | "
                f"{result.stops} stop(s) | {result.duration_formatted}"
            )
            if result.flight_number:
                self.logger.debug(f"  Flight: {result.flight_number}")
            
            # Log booking validation URL
            google_url = self._build_google_flights_url(origin, dest, date, passengers)
            self.logger.debug(f"  Verify at: {google_url}")
        else:
            self.logger.info(f"API RESPONSE{timing}: {origin} -> {dest} on {date} | NO FLIGHTS FOUND")

    def log_api_error(
        self,
        origin: str,
        dest: str,
        date: str,
        error: str
    ):
        """
        Log an API error.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date
            error: Error message
        """
        self.logger.error(f"API ERROR: {origin} -> {dest} on {date} | {error}")

    def log_deal_found(
        self,
        itinerary,
        is_best: bool = False
    ):
        """
        Log when a deal within budget is found.
        
        Args:
            itinerary: The Itinerary object
            is_best: Whether this is the best deal so far
        """
        marker = "*** BEST DEAL ***" if is_best else "DEAL FOUND"
        route = itinerary.route_summary
        
        self.logger.info(
            f"{marker}: {route} | "
            f"${itinerary.total_price:.0f} total (${itinerary.price_per_person:.0f}/person)"
        )

    def log_search_complete(self, stats: dict, results_count: int, best_price: Optional[float]):
        """
        Log search completion summary.
        
        Args:
            stats: Search statistics dictionary
            results_count: Number of results found within budget
            best_price: Best price found, or None
        """
        self.logger.info("-" * 70)
        self.logger.info("SEARCH COMPLETE")
        self.logger.info(f"  Total searches: {stats.get('total_searches', 0)}")
        self.logger.info(f"  API requests: {stats.get('api_requests', 0)}")
        self.logger.info(f"  Cache hits: {stats.get('cache_hits', 0)} ({stats.get('cache_hit_rate', 0):.1f}%)")
        self.logger.info(f"  Results within budget: {results_count}")
        if best_price and best_price < float('inf'):
            self.logger.info(f"  Best price: ${best_price:.0f}")
        self.logger.info("=" * 70)

    def _build_google_flights_url(
        self,
        origin: str,
        dest: str,
        date: str,
        passengers: int
    ) -> str:
        """
        Build a Google Flights URL for manual validation.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date (YYYY-MM-DD)
            passengers: Number of passengers
            
        Returns:
            Google Flights search URL
        """
        # Google Flights URL format
        # https://www.google.com/travel/flights?q=flights%20from%20SFO%20to%20LIS%20on%202025-04-10
        # Or the newer format with encoded params
        base_url = "https://www.google.com/travel/flights"
        
        # Format: /flights/SFO/LIS/2025-04-10
        # With passengers: add adults parameter
        query = f"?q=Flights+from+{origin}+to+{dest}+on+{date}"
        if passengers > 1:
            query += f"+{passengers}+passengers"
        
        return f"{base_url}{query}"

    def get_log_filepath(self) -> str:
        """Return the path to the current log file."""
        return self.log_file
