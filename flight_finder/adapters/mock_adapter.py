"""Mock adapter for testing and offline development."""

import json
import os
from typing import Optional, Dict

from .base import FlightSearchAdapter
from models import FlightResult


class MockAdapter(FlightSearchAdapter):
    """Mock adapter that returns fixture data for testing."""

    def __init__(self, fixtures_path: str = "tests/fixtures/"):
        """
        Initialize mock adapter with fixtures path.
        
        Args:
            fixtures_path: Directory containing JSON fixture files
        """
        self.fixtures_path = fixtures_path
        self.fixtures: Dict[str, dict] = {}
        self._load_fixtures()

    def _load_fixtures(self):
        """Load all fixture files from the fixtures directory."""
        if not os.path.exists(self.fixtures_path):
            return
        
        for filename in os.listdir(self.fixtures_path):
            if filename.endswith('.json'):
                filepath = os.path.join(self.fixtures_path, filename)
                try:
                    with open(filepath, 'r') as f:
                        data = json.load(f)
                        # Key format: ORIGIN_DEST_DATE (e.g., SFO_LIS_2025-04-10)
                        key = self._make_key(
                            data.get('origin', ''),
                            data.get('destination', ''),
                            data.get('date', '')
                        )
                        self.fixtures[key] = data
                except (json.JSONDecodeError, IOError) as e:
                    print(f"  ⚠ Failed to load fixture {filename}: {e}")

    def _make_key(self, origin: str, dest: str, date: str) -> str:
        """Create lookup key from route parameters."""
        return f"{origin}_{dest}_{date}"

    def add_fixture(self, data: dict):
        """
        Programmatically add a fixture for testing.
        
        Args:
            data: Flight data dictionary with origin, destination, date, etc.
        """
        key = self._make_key(
            data.get('origin', ''),
            data.get('destination', ''),
            data.get('date', '')
        )
        self.fixtures[key] = data

    def search_one_way(
        self,
        origin: str,
        dest: str,
        date: str,
        passengers: int
    ) -> Optional[FlightResult]:
        """
        Search for flights using fixture data.
        
        Args:
            origin: Origin airport IATA code
            dest: Destination airport IATA code
            date: Departure date (YYYY-MM-DD)
            passengers: Number of passengers
            
        Returns:
            FlightResult from fixtures, or None if not found
        """
        key = self._make_key(origin, dest, date)
        
        if key not in self.fixtures:
            return None
        
        data = self.fixtures[key]
        
        # Calculate total price based on passengers
        price_per_person = data.get('price_per_person', 0)
        
        return FlightResult(
            origin=data.get('origin', origin),
            destination=data.get('destination', dest),
            date=data.get('date', date),
            price_per_person=price_per_person,
            total_price=price_per_person * passengers,
            airline=data.get('airline', 'Mock Airlines'),
            departure_time=data.get('departure_time', '12:00 PM'),
            arrival_time=data.get('arrival_time', '6:00 PM'),
            duration_minutes=data.get('duration_minutes', 360),
            stops=data.get('stops', 0),
            flight_number=data.get('flight_number'),
        )
