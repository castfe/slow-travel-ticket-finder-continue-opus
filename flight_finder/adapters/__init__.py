"""Flight search adapters."""

from .base import FlightSearchAdapter
from .fast_flights_adapter import FastFlightsAdapter
from .mock_adapter import MockAdapter
from .playwright_cheapest_adapter import PlaywrightCheapestAdapter

__all__ = [
    "FlightSearchAdapter",
    "FastFlightsAdapter",
    "MockAdapter",
    "PlaywrightCheapestAdapter",
]
