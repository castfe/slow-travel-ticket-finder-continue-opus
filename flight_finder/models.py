"""Data models for Flight Finder Tool."""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class FlightResult:
    """Represents a single flight segment."""
    origin: str
    destination: str
    date: str
    price_per_person: float
    total_price: float
    airline: str
    departure_time: str
    arrival_time: str
    duration_minutes: int
    stops: int
    flight_number: Optional[str] = None

    @property
    def duration_formatted(self) -> str:
        """Format duration as 'Xh Ym'."""
        hours, mins = divmod(self.duration_minutes, 60)
        return f"{hours}h {mins}m"

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "origin": self.origin,
            "destination": self.destination,
            "date": self.date,
            "price_per_person": self.price_per_person,
            "total_price": self.total_price,
            "airline": self.airline,
            "departure_time": self.departure_time,
            "arrival_time": self.arrival_time,
            "duration_minutes": self.duration_minutes,
            "stops": self.stops,
            "flight_number": self.flight_number,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "FlightResult":
        """Create from dictionary."""
        return cls(**data)


@dataclass
class Leg:
    """A flight leg with optional stopover."""
    flight: FlightResult
    stopover_days: int = 0


@dataclass
class Itinerary:
    """Complete trip itinerary with one or more legs."""
    legs: List[Leg]
    passengers: int
    is_roundtrip: bool

    @property
    def total_price(self) -> float:
        """Total price for all legs."""
        return sum(leg.flight.total_price for leg in self.legs)

    @property
    def price_per_person(self) -> float:
        """Price per person across all legs."""
        return self.total_price / self.passengers

    @property
    def route_summary(self) -> str:
        """Human-readable route summary."""
        if not self.legs:
            return ""
        
        parts = [self.legs[0].flight.origin]
        for leg in self.legs:
            if leg.stopover_days > 0:
                parts.append(f"{leg.flight.destination} ({leg.stopover_days}d)")
            else:
                parts.append(leg.flight.destination)
        return " → ".join(parts)

    @property
    def total_stops(self) -> int:
        """Total number of stops across all legs."""
        return sum(leg.flight.stops for leg in self.legs)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "legs": [
                {"flight": leg.flight.to_dict(), "stopover_days": leg.stopover_days}
                for leg in self.legs
            ],
            "passengers": self.passengers,
            "is_roundtrip": self.is_roundtrip,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Itinerary":
        """Create from dictionary."""
        legs = [
            Leg(
                flight=FlightResult.from_dict(leg_data["flight"]),
                stopover_days=leg_data["stopover_days"]
            )
            for leg_data in data["legs"]
        ]
        return cls(
            legs=legs,
            passengers=data["passengers"],
            is_roundtrip=data["is_roundtrip"]
        )


@dataclass
class SearchCombination:
    """Represents a combination of search parameters."""
    type: str  # "direct_oneway", "direct_roundtrip", "multi_oneway", "multi_roundtrip"
    legs: List[Tuple[str, str, str]]  # List of (origin, dest, date) tuples
    description: str
    stopovers: List[Tuple[str, int]] = field(default_factory=list)  # (code, days) pairs
