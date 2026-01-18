"""Tests for flight search functionality."""

import pytest
import os
import sys
from datetime import datetime, timedelta

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import FlightResult, Leg, Itinerary, SearchCombination
from flight_search import (
    generate_all_combinations,
    generate_date_range,
    build_multi_leg_dates,
    search_combination,
    RateLimitedSearcher,
)
from adapters.mock_adapter import MockAdapter
from cache import FlightCache


@pytest.fixture
def mock_adapter():
    """Create mock adapter with test fixtures."""
    adapter = MockAdapter(fixtures_path="tests/fixtures/")
    
    # Add some test fixtures programmatically
    adapter.add_fixture({
        "origin": "SFO",
        "destination": "LIS",
        "date": "2025-04-10",
        "price_per_person": 450.0,
        "airline": "TAP Portugal",
        "departure_time": "6:45 PM",
        "arrival_time": "12:30 PM+1",
        "duration_minutes": 885,
        "stops": 1,
        "flight_number": "TP237"
    })
    
    adapter.add_fixture({
        "origin": "LIS",
        "destination": "SFO",
        "date": "2025-04-20",
        "price_per_person": 420.0,
        "airline": "TAP Portugal",
        "departure_time": "10:15 AM",
        "arrival_time": "2:30 PM",
        "duration_minutes": 915,
        "stops": 1,
        "flight_number": "TP236"
    })
    
    adapter.add_fixture({
        "origin": "SFO",
        "destination": "KEF",
        "date": "2025-04-10",
        "price_per_person": 189.0,
        "airline": "Icelandair",
        "departure_time": "4:30 PM",
        "arrival_time": "6:15 AM+1",
        "duration_minutes": 465,
        "stops": 0,
        "flight_number": "FI681"
    })
    
    adapter.add_fixture({
        "origin": "KEF",
        "destination": "LIS",
        "date": "2025-04-13",
        "price_per_person": 142.0,
        "airline": "Icelandair",
        "departure_time": "8:00 AM",
        "arrival_time": "1:30 PM",
        "duration_minutes": 210,
        "stops": 0,
        "flight_number": "FI502"
    })
    
    return adapter


@pytest.fixture
def cache():
    """Create test cache (in-memory, no persistence)."""
    cache = FlightCache(cache_file="test_cache.json", ttl_hours=1)
    cache.cache = {}  # Start fresh
    return cache


@pytest.fixture
def searcher(mock_adapter, cache):
    """Create rate-limited searcher with mock adapter."""
    return RateLimitedSearcher(mock_adapter, cache, min_delay=0, max_delay=0)


class TestFlightSearch:
    """Test flight search functionality."""
    
    def test_direct_flight_search(self, searcher):
        """Test searching for a direct flight."""
        result = searcher.search("SFO", "LIS", "2025-04-10", 2)
        
        assert result is not None
        assert result.origin == "SFO"
        assert result.destination == "LIS"
        assert result.price_per_person == 450.0
        assert result.total_price == 900.0  # 450 * 2 passengers
        assert result.airline == "TAP Portugal"
    
    def test_flight_not_found(self, searcher):
        """Test that missing routes return None."""
        result = searcher.search("SFO", "XYZ", "2025-04-10", 2)
        assert result is None
    
    def test_cache_hit(self, searcher):
        """Test that cached results are returned without additional API calls."""
        # First search
        result1 = searcher.search("SFO", "LIS", "2025-04-10", 2)
        initial_requests = searcher.request_count
        
        # Second search should hit cache
        result2 = searcher.search("SFO", "LIS", "2025-04-10", 2)
        
        assert result1.price_per_person == result2.price_per_person
        assert searcher.request_count == initial_requests  # No new requests
        assert searcher.cache_hits > 0


class TestCombinationGeneration:
    """Test search combination generation."""
    
    def test_direct_roundtrip_combinations(self):
        """Test generating direct roundtrip combinations."""
        combos = generate_all_combinations(
            origin_airports=["SFO"],
            dest_airports=["LIS"],
            stopover_codes=[],
            departure_dates=["2025-04-10"],
            return_dates=["2025-04-20"],
            num_stopovers=0,
            min_stopover_days=0,
            max_stopover_days=0,
            is_roundtrip=True
        )
        
        assert len(combos) == 1
        assert combos[0].type == "direct_roundtrip"
        assert combos[0].legs == [("SFO", "LIS", "2025-04-10"), ("LIS", "SFO", "2025-04-20")]
    
    def test_direct_oneway_combinations(self):
        """Test generating direct one-way combinations."""
        combos = generate_all_combinations(
            origin_airports=["SFO", "OAK"],
            dest_airports=["LIS"],
            stopover_codes=[],
            departure_dates=["2025-04-10", "2025-04-11"],
            return_dates=[],
            num_stopovers=0,
            min_stopover_days=0,
            max_stopover_days=0,
            is_roundtrip=False
        )
        
        assert len(combos) == 4  # 2 origins * 1 dest * 2 dates
        assert all(c.type == "direct_oneway" for c in combos)
    
    def test_combinations_with_stopovers(self):
        """Test generating combinations with stopovers."""
        combos = generate_all_combinations(
            origin_airports=["SFO"],
            dest_airports=["LIS"],
            stopover_codes=["KEF"],
            departure_dates=["2025-04-10"],
            return_dates=["2025-04-20"],
            num_stopovers=1,
            min_stopover_days=2,
            max_stopover_days=3,
            is_roundtrip=True
        )
        
        # Should have direct + multi-stop combinations
        direct = [c for c in combos if c.type == "direct_roundtrip"]
        multi = [c for c in combos if c.type == "multi_roundtrip"]
        
        assert len(direct) == 1
        assert len(multi) == 2  # 2 duration options (2d, 3d)
    
    def test_priority_ordering(self):
        """Test that direct flights come before multi-stop."""
        combos = generate_all_combinations(
            origin_airports=["SFO"],
            dest_airports=["LIS"],
            stopover_codes=["KEF"],
            departure_dates=["2025-04-10"],
            return_dates=["2025-04-20"],
            num_stopovers=1,
            min_stopover_days=3,
            max_stopover_days=3,
            is_roundtrip=True
        )
        
        # First combination should be direct
        assert combos[0].type == "direct_roundtrip"
        
        # Multi-leg should come after
        multi_idx = next(i for i, c in enumerate(combos) if "multi" in c.type)
        assert multi_idx > 0


class TestDateGeneration:
    """Test date range generation."""
    
    def test_date_range_generation(self):
        """Test generating date range with flexibility."""
        # Use a date far in the future to avoid past-date filtering
        future_date = (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d")
        future_dt = datetime.strptime(future_date, "%Y-%m-%d")
        
        dates = generate_date_range(future_date, 2)
        
        assert len(dates) == 5  # -2, -1, 0, +1, +2
        
        # Verify the expected dates are present
        expected_dates = [
            (future_dt + timedelta(days=d)).strftime("%Y-%m-%d")
            for d in range(-2, 3)
        ]
        for expected in expected_dates:
            assert expected in dates
    
    def test_date_range_excludes_past(self):
        """Test that past dates are excluded."""
        # Use a date in the past
        past_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        dates = generate_date_range(past_date, 3)
        
        today = datetime.now().strftime("%Y-%m-%d")
        for date in dates:
            assert date >= today


class TestMultiLegDates:
    """Test multi-leg date calculation."""
    
    def test_build_multi_leg_dates(self):
        """Test building leg dates with stopovers."""
        legs = build_multi_leg_dates(
            origin="SFO",
            stopovers=("KEF", "LIS"),
            dest="ATH",
            start_date="2025-04-10",
            durations=(3, 4)
        )
        
        assert len(legs) == 3
        assert legs[0] == ("SFO", "KEF", "2025-04-10")
        assert legs[1] == ("KEF", "LIS", "2025-04-13")  # +3 days
        assert legs[2] == ("LIS", "ATH", "2025-04-17")  # +4 more days
    
    def test_single_stopover(self):
        """Test with single stopover."""
        legs = build_multi_leg_dates(
            origin="SFO",
            stopovers=("KEF",),
            dest="LIS",
            start_date="2025-04-10",
            durations=(5,)
        )
        
        assert len(legs) == 2
        assert legs[0] == ("SFO", "KEF", "2025-04-10")
        assert legs[1] == ("KEF", "LIS", "2025-04-15")


class TestBudgetFiltering:
    """Test budget filtering functionality."""
    
    def test_under_budget_included(self, searcher):
        """Test that results under budget are included."""
        result = searcher.search("SFO", "KEF", "2025-04-10", 2)
        
        assert result is not None
        assert result.total_price == 378.0  # 189 * 2
        assert result.total_price < 500  # Under a $500 budget
    
    def test_itinerary_total_calculation(self):
        """Test itinerary total price calculation."""
        leg1 = Leg(
            flight=FlightResult(
                origin="SFO", destination="KEF", date="2025-04-10",
                price_per_person=189, total_price=378,
                airline="Test", departure_time="12:00", arrival_time="18:00",
                duration_minutes=360, stops=0
            ),
            stopover_days=3
        )
        
        leg2 = Leg(
            flight=FlightResult(
                origin="KEF", destination="LIS", date="2025-04-13",
                price_per_person=142, total_price=284,
                airline="Test", departure_time="08:00", arrival_time="13:00",
                duration_minutes=300, stops=0
            ),
            stopover_days=0
        )
        
        itinerary = Itinerary(legs=[leg1, leg2], passengers=2, is_roundtrip=False)
        
        assert itinerary.total_price == 662.0  # 378 + 284
        assert itinerary.price_per_person == 331.0


class TestRouteSummary:
    """Test route summary formatting."""
    
    def test_direct_route_summary(self):
        """Test direct flight route summary."""
        leg = Leg(
            flight=FlightResult(
                origin="SFO", destination="LIS", date="2025-04-10",
                price_per_person=450, total_price=900,
                airline="Test", departure_time="12:00", arrival_time="18:00",
                duration_minutes=600, stops=1
            ),
            stopover_days=0
        )
        
        itinerary = Itinerary(legs=[leg], passengers=2, is_roundtrip=False)
        
        assert itinerary.route_summary == "SFO → LIS"
    
    def test_stopover_route_summary(self):
        """Test route summary with stopover."""
        leg1 = Leg(
            flight=FlightResult(
                origin="SFO", destination="KEF", date="2025-04-10",
                price_per_person=189, total_price=378,
                airline="Test", departure_time="12:00", arrival_time="18:00",
                duration_minutes=360, stops=0
            ),
            stopover_days=3
        )
        
        leg2 = Leg(
            flight=FlightResult(
                origin="KEF", destination="LIS", date="2025-04-13",
                price_per_person=142, total_price=284,
                airline="Test", departure_time="08:00", arrival_time="13:00",
                duration_minutes=300, stops=0
            ),
            stopover_days=0
        )
        
        itinerary = Itinerary(legs=[leg1, leg2], passengers=2, is_roundtrip=False)
        
        assert itinerary.route_summary == "SFO → KEF (3d) → LIS"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
