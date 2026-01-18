"""Tests for flight search adapters."""

import pytest
import json
import os
import sys
import tempfile

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import FlightResult
from adapters.mock_adapter import MockAdapter
from adapters.fast_flights_adapter import FastFlightsAdapter


class TestMockAdapter:
    """Test mock adapter functionality."""
    
    def test_empty_adapter(self):
        """Test adapter with no fixtures."""
        adapter = MockAdapter(fixtures_path="nonexistent/")
        result = adapter.search_one_way("SFO", "LIS", "2025-04-10", 2)
        assert result is None
    
    def test_add_fixture_programmatically(self):
        """Test adding fixtures programmatically."""
        adapter = MockAdapter(fixtures_path="nonexistent/")
        
        adapter.add_fixture({
            "origin": "SFO",
            "destination": "LIS",
            "date": "2025-04-10",
            "price_per_person": 500.0,
            "airline": "Test Air",
            "departure_time": "10:00 AM",
            "arrival_time": "6:00 PM",
            "duration_minutes": 480,
            "stops": 1,
        })
        
        result = adapter.search_one_way("SFO", "LIS", "2025-04-10", 2)
        
        assert result is not None
        assert result.origin == "SFO"
        assert result.destination == "LIS"
        assert result.price_per_person == 500.0
        assert result.total_price == 1000.0  # 500 * 2 passengers
    
    def test_load_from_json_file(self):
        """Test loading fixtures from JSON files."""
        # Create a temporary fixture file
        with tempfile.TemporaryDirectory() as tmpdir:
            fixture_data = {
                "origin": "JFK",
                "destination": "CDG",
                "date": "2025-05-01",
                "price_per_person": 350.0,
                "airline": "Air France",
                "departure_time": "7:00 PM",
                "arrival_time": "8:00 AM+1",
                "duration_minutes": 420,
                "stops": 0,
                "flight_number": "AF123"
            }
            
            filepath = os.path.join(tmpdir, "jfk_cdg_20250501.json")
            with open(filepath, 'w') as f:
                json.dump(fixture_data, f)
            
            adapter = MockAdapter(fixtures_path=tmpdir)
            result = adapter.search_one_way("JFK", "CDG", "2025-05-01", 1)
            
            assert result is not None
            assert result.airline == "Air France"
            assert result.flight_number == "AF123"
    
    def test_passenger_scaling(self):
        """Test that total price scales with passengers."""
        adapter = MockAdapter(fixtures_path="nonexistent/")
        
        adapter.add_fixture({
            "origin": "LAX",
            "destination": "NRT",
            "date": "2025-06-15",
            "price_per_person": 800.0,
            "airline": "ANA",
            "departure_time": "11:00 AM",
            "arrival_time": "3:00 PM+1",
            "duration_minutes": 720,
            "stops": 0,
        })
        
        result_1pax = adapter.search_one_way("LAX", "NRT", "2025-06-15", 1)
        result_3pax = adapter.search_one_way("LAX", "NRT", "2025-06-15", 3)
        
        assert result_1pax.total_price == 800.0
        assert result_3pax.total_price == 2400.0
        assert result_1pax.price_per_person == result_3pax.price_per_person


class TestFastFlightsAdapter:
    """Test fast-flights adapter functionality."""
    
    def test_price_parsing(self):
        """Test price string parsing."""
        adapter = FastFlightsAdapter()
        
        assert adapter._parse_price("$450") == 450.0
        assert adapter._parse_price("$1,234") == 1234.0
        assert adapter._parse_price("1500") == 1500.0
        assert adapter._parse_price(500) == 500.0
        assert adapter._parse_price(None) == float('inf')
    
    def test_duration_parsing(self):
        """Test duration string parsing."""
        adapter = FastFlightsAdapter()
        
        assert adapter._parse_duration("14h 45m") == 885
        assert adapter._parse_duration("2h 30m") == 150
        assert adapter._parse_duration("1h") == 60
        assert adapter._parse_duration("45m") == 45
        assert adapter._parse_duration("3H 15M") == 195  # Case insensitive
        assert adapter._parse_duration(None) == 0
        assert adapter._parse_duration(120) == 120
    
    def test_stops_parsing(self):
        """Test stops string parsing."""
        adapter = FastFlightsAdapter()
        
        assert adapter._parse_stops("Nonstop") == 0
        assert adapter._parse_stops("Direct") == 0
        assert adapter._parse_stops("1 stop") == 1
        assert adapter._parse_stops("2 stops") == 2
        assert adapter._parse_stops(0) == 0
        assert adapter._parse_stops(1) == 1
        assert adapter._parse_stops(None) == 0


class TestFlightResult:
    """Test FlightResult model."""
    
    def test_duration_formatted(self):
        """Test duration formatting."""
        result = FlightResult(
            origin="SFO",
            destination="LIS",
            date="2025-04-10",
            price_per_person=450.0,
            total_price=900.0,
            airline="Test",
            departure_time="6:00 PM",
            arrival_time="12:00 PM+1",
            duration_minutes=885,
            stops=1
        )
        
        assert result.duration_formatted == "14h 45m"
    
    def test_serialization(self):
        """Test to_dict and from_dict."""
        original = FlightResult(
            origin="SFO",
            destination="LIS",
            date="2025-04-10",
            price_per_person=450.0,
            total_price=900.0,
            airline="TAP Portugal",
            departure_time="6:00 PM",
            arrival_time="12:00 PM+1",
            duration_minutes=885,
            stops=1,
            flight_number="TP237"
        )
        
        data = original.to_dict()
        restored = FlightResult.from_dict(data)
        
        assert restored.origin == original.origin
        assert restored.destination == original.destination
        assert restored.price_per_person == original.price_per_person
        assert restored.flight_number == original.flight_number


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
