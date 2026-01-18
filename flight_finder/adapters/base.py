"""Abstract base class for flight search adapters."""

from abc import ABC, abstractmethod
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from models import FlightResult


class FlightSearchAdapter(ABC):
    """Abstract interface for flight search implementations."""

    @abstractmethod
    def search_one_way(
        self,
        origin: str,
        dest: str,
        date: str,
        passengers: int
    ) -> Optional["FlightResult"]:
        """
        Search for one-way flights.
        
        Args:
            origin: Origin airport IATA code (e.g., "SFO")
            dest: Destination airport IATA code (e.g., "LIS")
            date: Departure date in YYYY-MM-DD format
            passengers: Number of passengers
            
        Returns:
            FlightResult if flights found, None otherwise
        """
        pass
