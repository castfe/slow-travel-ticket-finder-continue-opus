"""Fast-flights adapter for real Google Flights searches."""

import re
from typing import Optional

from .base import FlightSearchAdapter
from models import FlightResult


class FastFlightsAdapter(FlightSearchAdapter):
    """Adapter for the fast-flights library."""

    def search_one_way(
        self,
        origin: str,
        dest: str,
        date: str,
        passengers: int
    ) -> Optional[FlightResult]:
        """
        Search for one-way flights using fast-flights library.
        
        Args:
            origin: Origin airport IATA code
            dest: Destination airport IATA code
            date: Departure date (YYYY-MM-DD)
            passengers: Number of passengers
            
        Returns:
            FlightResult with best (cheapest) flight, or None if no flights found
        """
        try:
            from fast_flights import FlightData, Passengers, get_flights
        except ImportError:
            print("  ⚠ fast-flights library not installed. Run: pip install fast-flights")
            return None

        try:
            flight_data = FlightData(
                date=date,
                from_airport=origin,
                to_airport=dest
            )
            pax = Passengers(
                adults=passengers,
                children=0,
                infants_in_seat=0,
                infants_on_lap=0
            )
            
            result = get_flights(
                flight_data=[flight_data],
                trip="one-way",
                seat="economy",
                passengers=pax,
            )
            
            if result and result.flights:
                return self._normalize(result, origin, dest, date, passengers)
            return None
            
        except Exception as e:
            # Only print a short error message, not the full exception
            # (which may contain raw HTML from Google)
            error_type = type(e).__name__
            error_msg = str(e)[:100] if str(e) else "Unknown error"
            # Skip printing if it looks like HTML content
            if '<' not in error_msg and '>' not in error_msg:
                print(f"  ⚠ Error {origin}→{dest} on {date}: {error_type}")
            return None

    def _normalize(
        self,
        raw_result,
        origin: str,
        dest: str,
        date: str,
        passengers: int
    ) -> FlightResult:
        """
        Convert fast-flights result to internal FlightResult model.
        
        Selects the cheapest flight from results.
        """
        # Find cheapest flight
        best_flight = None
        best_price = float('inf')
        
        for flight in raw_result.flights:
            price = self._parse_price(flight.price)
            if price < best_price:
                best_price = price
                best_flight = flight
        
        if best_flight is None:
            return None
        
        # Extract flight details
        # fast-flights uses 'name' for airline, 'departure'/'arrival' for times
        airline = getattr(best_flight, 'name', None) or "Unknown"
        departure_time = getattr(best_flight, 'departure', None) or ""
        arrival_time = getattr(best_flight, 'arrival', None) or ""
        duration = self._parse_duration(getattr(best_flight, 'duration', None) or "0h 0m")
        stops = getattr(best_flight, 'stops', 0)
        if isinstance(stops, str):
            stops = self._parse_stops(stops)
        flight_number = getattr(best_flight, 'flight_number', None)
        
        return FlightResult(
            origin=origin,
            destination=dest,
            date=date,
            price_per_person=best_price,
            total_price=best_price * passengers,
            airline=airline,
            departure_time=departure_time,
            arrival_time=arrival_time,
            duration_minutes=duration,
            stops=stops,
            flight_number=flight_number,
        )

    def _parse_price(self, price_str) -> float:
        """Parse price string like '$450' or '450' to float."""
        if price_str is None:
            return float('inf')
        if isinstance(price_str, (int, float)):
            return float(price_str)
        # Remove currency symbols and commas
        cleaned = re.sub(r'[^\d.]', '', str(price_str))
        try:
            return float(cleaned) if cleaned else float('inf')
        except ValueError:
            return float('inf')

    def _parse_duration(self, duration_str) -> int:
        """Parse duration string like '14h 45m' or '13 hr 5 min' to minutes."""
        if duration_str is None:
            return 0
        if isinstance(duration_str, (int, float)):
            return int(duration_str)

        total_minutes = 0

        # Match hours (handles both "14h" and "13 hr")
        hours_match = re.search(r'(\d+)\s*h(?:r|ours?)?', str(duration_str), re.IGNORECASE)
        if hours_match:
            total_minutes += int(hours_match.group(1)) * 60

        # Match minutes (handles both "45m" and "5 min")
        mins_match = re.search(r'(\d+)\s*m(?:in|inutes?)?', str(duration_str), re.IGNORECASE)
        if mins_match:
            total_minutes += int(mins_match.group(1))

        return total_minutes

    def _parse_stops(self, stops_str) -> int:
        """Parse stops string like '1 stop' or 'Nonstop' to int."""
        if stops_str is None:
            return 0
        if isinstance(stops_str, int):
            return stops_str
        
        stops_lower = str(stops_str).lower()
        if 'nonstop' in stops_lower or 'direct' in stops_lower:
            return 0
        
        # Extract number
        match = re.search(r'(\d+)', stops_lower)
        if match:
            return int(match.group(1))
        
        return 0
