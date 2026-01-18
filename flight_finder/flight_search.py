"""Flight search orchestration, rate limiting, and combination generation."""

import time
import random
import itertools
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from models import FlightResult, Leg, Itinerary, SearchCombination
from adapters.base import FlightSearchAdapter
from cache import FlightCache
from search_logger import SearchLogger


class RateLimitedSearcher:
    """Wraps adapter with caching and rate limiting."""

    def __init__(
        self,
        adapter: FlightSearchAdapter,
        cache: FlightCache,
        min_delay: float = 2.0,
        max_delay: float = 4.0,
        logger: Optional[SearchLogger] = None
    ):
        """
        Initialize rate-limited searcher.
        
        Args:
            adapter: Flight search adapter
            cache: Flight cache instance
            min_delay: Minimum seconds between requests
            max_delay: Maximum seconds between requests
            logger: Optional SearchLogger for per-session logging
        """
        self.adapter = adapter
        self.cache = cache
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.last_request_time = 0
        self.request_count = 0
        self.cache_hits = 0
        self.logger = logger

    def search(
        self,
        origin: str,
        dest: str,
        date: str,
        passengers: int
    ) -> Optional[FlightResult]:
        """
        Search for flights with caching and rate limiting.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date (YYYY-MM-DD)
            passengers: Number of passengers
            
        Returns:
            FlightResult or None if no flights found
        """
        # Check cache first
        if self.cache.has(origin, dest, date):
            self.cache_hits += 1
            cached = self.cache.get(origin, dest, date)
            # Update total_price for passenger count if cached result exists
            if cached:
                cached.total_price = cached.price_per_person * passengers
            
            # Log cache hit
            if self.logger:
                self.logger.log_cache_hit(origin, dest, date, cached)
            
            return cached

        # Log outgoing request
        if self.logger:
            self.logger.log_search_request(origin, dest, date, passengers)

        # Rate limit: random delay between requests
        elapsed = time.time() - self.last_request_time
        if elapsed < self.max_delay:
            sleep_time = random.uniform(self.min_delay, self.max_delay) - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

        # Make request and track timing
        self.request_count += 1
        request_start = time.time()
        try:
            result = self.adapter.search_one_way(origin, dest, date, passengers)
        except Exception as e:
            # Log error and treat as no result
            if self.logger:
                self.logger.log_api_error(origin, dest, date, str(e))
            result = None
        response_time_ms = (time.time() - request_start) * 1000
        self.last_request_time = time.time()

        # Log API response
        if self.logger:
            self.logger.log_api_response(
                origin, dest, date, passengers, result, response_time_ms
            )

        # Cache result (even None results to avoid re-searching)
        self.cache.set(origin, dest, date, result)

        return result

    def get_stats(self) -> dict:
        """Get search statistics."""
        total = self.request_count + self.cache_hits
        return {
            "total_searches": total,
            "api_requests": self.request_count,
            "cache_hits": self.cache_hits,
            "cache_hit_rate": (self.cache_hits / total * 100) if total > 0 else 0,
        }


def generate_date_range(base_date: str, flexibility_days: int) -> List[str]:
    """
    Generate list of dates around a base date.
    
    Args:
        base_date: Center date (YYYY-MM-DD)
        flexibility_days: Days +/- from base date
        
    Returns:
        List of date strings in YYYY-MM-DD format
    """
    base = datetime.strptime(base_date, "%Y-%m-%d")
    dates = []
    
    for delta in range(-flexibility_days, flexibility_days + 1):
        date = base + timedelta(days=delta)
        # Don't include dates in the past
        if date >= datetime.now().replace(hour=0, minute=0, second=0, microsecond=0):
            dates.append(date.strftime("%Y-%m-%d"))
    
    return dates


def build_multi_leg_dates(
    origin: str,
    stopovers: Tuple[str, ...],
    dest: str,
    start_date: str,
    durations: Tuple[int, ...]
) -> List[Tuple[str, str, str]]:
    """
    Build leg sequence with calculated dates.
    
    Example:
        origin=SFO, stopovers=(KEF, LIS), dest=ATH, start=2025-04-10, durations=(3, 4)
        Returns: [(SFO, KEF, 2025-04-10), (KEF, LIS, 2025-04-13), (LIS, ATH, 2025-04-17)]
    
    Args:
        origin: Origin airport code
        stopovers: Tuple of stopover airport codes
        dest: Final destination airport code
        start_date: Departure date (YYYY-MM-DD)
        durations: Tuple of stopover durations in days
        
    Returns:
        List of (origin, dest, date) tuples for each leg
    """
    legs = []
    current_date = datetime.strptime(start_date, "%Y-%m-%d")
    
    points = [origin] + list(stopovers) + [dest]
    
    for i in range(len(points) - 1):
        legs.append((points[i], points[i + 1], current_date.strftime("%Y-%m-%d")))
        
        # Add stopover duration if not the last leg to destination
        if i < len(durations):
            current_date += timedelta(days=durations[i])
    
    return legs


def generate_all_combinations(
    origin_airports: List[str],
    dest_airports: List[str],
    stopover_codes: List[str],
    departure_dates: List[str],
    return_dates: List[str],
    num_stopovers: int,
    min_stopover_days: int,
    max_stopover_days: int,
    is_roundtrip: bool
) -> List[SearchCombination]:
    """
    Generate all search combinations, ordered by priority.
    
    Priority order:
    1. Direct flights (most likely to be cheapest/simplest)
    2. 1-stop itineraries
    3. 2-stop itineraries
    4. 3-stop itineraries
    
    Args:
        origin_airports: List of origin airport codes
        dest_airports: List of destination airport codes
        stopover_codes: List of potential stopover airport codes
        departure_dates: List of departure dates to search
        return_dates: List of return dates (empty for one-way)
        num_stopovers: Number of stopovers (0-3)
        min_stopover_days: Minimum days at each stopover
        max_stopover_days: Maximum days at each stopover
        is_roundtrip: Whether this is a roundtrip search
        
    Returns:
        List of SearchCombination objects
    """
    combinations = []

    # Priority 1: Direct flights
    for orig in origin_airports:
        for dest in dest_airports:
            for dep_date in departure_dates:
                if is_roundtrip and return_dates:
                    for ret_date in return_dates:
                        # Ensure return is after departure
                        if ret_date > dep_date:
                            combinations.append(SearchCombination(
                                type="direct_roundtrip",
                                legs=[(orig, dest, dep_date), (dest, orig, ret_date)],
                                description=f"{orig} → {dest} direct (RT)",
                                stopovers=[]
                            ))
                else:
                    combinations.append(SearchCombination(
                        type="direct_oneway",
                        legs=[(orig, dest, dep_date)],
                        description=f"{orig} → {dest} direct",
                        stopovers=[]
                    ))

    # Priority 2+: With stopovers
    if num_stopovers > 0 and stopover_codes:
        # Generate stopover permutations (order matters for route)
        # Limit permutations to avoid combinatorial explosion
        max_stopover_perms = min(len(stopover_codes), 10)
        stopover_list = stopover_codes[:max_stopover_perms]
        
        stopover_permutations = list(itertools.permutations(stopover_list, num_stopovers))
        
        # Generate duration combinations
        duration_range = range(min_stopover_days, max_stopover_days + 1)
        duration_combos = list(itertools.product(duration_range, repeat=num_stopovers))

        for orig in origin_airports:
            for dest in dest_airports:
                # Skip if stopover is same as origin or destination
                valid_stops = [s for s in stopover_permutations 
                              if orig not in s and dest not in s]
                
                for stops in valid_stops:
                    for durations in duration_combos:
                        for dep_date in departure_dates:
                            # Build outbound legs with stopover dates
                            outbound_legs = build_multi_leg_dates(
                                orig, stops, dest, dep_date, durations
                            )
                            
                            # Calculate total outbound duration
                            total_stopover_days = sum(durations)
                            
                            stops_str = " → ".join(stops)
                            durations_str = ", ".join(f"{d}d" for d in durations)
                            
                            if is_roundtrip and return_dates:
                                for ret_date in return_dates:
                                    # Ensure return is after outbound completes
                                    last_outbound_date = outbound_legs[-1][2]
                                    if ret_date > last_outbound_date:
                                        all_legs = outbound_legs + [(dest, orig, ret_date)]
                                        
                                        combinations.append(SearchCombination(
                                            type="multi_roundtrip",
                                            legs=all_legs,
                                            description=f"{orig} → {stops_str} → {dest} ({durations_str}) RT",
                                            stopovers=list(zip(stops, durations))
                                        ))
                            else:
                                combinations.append(SearchCombination(
                                    type="multi_oneway",
                                    legs=outbound_legs,
                                    description=f"{orig} → {stops_str} → {dest} ({durations_str})",
                                    stopovers=list(zip(stops, durations))
                                ))

    return combinations


def search_combination(
    combo: SearchCombination,
    searcher: RateLimitedSearcher,
    passengers: int
) -> Optional[Itinerary]:
    """
    Execute search for a single combination.
    
    Args:
        combo: SearchCombination to search
        searcher: RateLimitedSearcher instance
        passengers: Number of passengers
        
    Returns:
        Itinerary if all legs found, None otherwise
    """
    legs = []
    
    for i, (orig, dest, date) in enumerate(combo.legs):
        result = searcher.search(orig, dest, date, passengers)
        
        if result is None:
            return None  # Can't complete this itinerary
        
        # Determine stopover days for this leg
        stopover_days = 0
        if i < len(combo.stopovers):
            stopover_days = combo.stopovers[i][1]
        
        legs.append(Leg(flight=result, stopover_days=stopover_days))
    
    is_roundtrip = combo.type in ("direct_roundtrip", "multi_roundtrip")
    
    return Itinerary(
        legs=legs,
        passengers=passengers,
        is_roundtrip=is_roundtrip
    )


def estimate_search_time(num_combinations: int, cache_hit_rate: float = 0.3) -> str:
    """
    Estimate total search time.
    
    Args:
        num_combinations: Number of combinations to search
        cache_hit_rate: Expected cache hit rate (0-1)
        
    Returns:
        Human-readable time estimate
    """
    # Average 3 seconds per API request, instant for cache hits
    api_calls = num_combinations * (1 - cache_hit_rate)
    total_seconds = api_calls * 3
    
    if total_seconds < 60:
        return f"~{int(total_seconds)} seconds"
    elif total_seconds < 3600:
        return f"~{int(total_seconds / 60)} minutes"
    else:
        return f"~{total_seconds / 3600:.1f} hours"
