"""Flight search adapters."""

from .base import FlightSearchAdapter
from .fast_flights_adapter import FastFlightsAdapter
from .mock_adapter import MockAdapter

__all__ = ["FlightSearchAdapter", "FastFlightsAdapter", "MockAdapter"]
