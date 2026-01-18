"""Flight search result caching."""

import json
import os
import time
from typing import Optional

from models import FlightResult


CACHE_FILE = "data/flight_cache.json"
CACHE_TTL_HOURS = 4


class FlightCache:
    """Simple file-based cache for flight search results."""

    def __init__(self, cache_file: str = CACHE_FILE, ttl_hours: float = CACHE_TTL_HOURS):
        """
        Initialize cache.
        
        Args:
            cache_file: Path to cache JSON file
            ttl_hours: Cache time-to-live in hours
        """
        self.cache_file = cache_file
        self.ttl_hours = ttl_hours
        self.cache: dict = {}
        self._load()

    def _load(self):
        """Load cache from file."""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r') as f:
                    self.cache = json.load(f)
            except (json.JSONDecodeError, IOError):
                self.cache = {}

    def _save(self):
        """Save cache to file."""
        os.makedirs(os.path.dirname(self.cache_file) or ".", exist_ok=True)
        with open(self.cache_file, 'w') as f:
            json.dump(self.cache, f, indent=2)

    def _make_key(self, origin: str, dest: str, date: str) -> str:
        """Create cache key from search parameters."""
        return f"{origin}-{dest}-{date}"

    def get(self, origin: str, dest: str, date: str) -> Optional[FlightResult]:
        """
        Get cached result if available and not expired.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date (YYYY-MM-DD)
            
        Returns:
            Cached FlightResult or None if cache miss
        """
        key = self._make_key(origin, dest, date)
        
        if key not in self.cache:
            return None
        
        entry = self.cache[key]
        age_hours = (time.time() - entry["timestamp"]) / 3600
        
        if age_hours >= self.ttl_hours:
            # Cache expired
            del self.cache[key]
            return None
        
        # Return cached result (None means "no flights found" was cached)
        if entry["data"] is None:
            return None
        
        return FlightResult.from_dict(entry["data"])

    def set(self, origin: str, dest: str, date: str, result: Optional[FlightResult]):
        """
        Cache a search result.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date (YYYY-MM-DD)
            result: FlightResult to cache, or None if no flights found
        """
        key = self._make_key(origin, dest, date)
        
        self.cache[key] = {
            "timestamp": time.time(),
            "data": result.to_dict() if result else None
        }
        self._save()

    def has(self, origin: str, dest: str, date: str) -> bool:
        """
        Check if a valid (non-expired) cache entry exists.
        
        Args:
            origin: Origin airport code
            dest: Destination airport code
            date: Departure date (YYYY-MM-DD)
            
        Returns:
            True if valid cache entry exists
        """
        key = self._make_key(origin, dest, date)
        
        if key not in self.cache:
            return False
        
        entry = self.cache[key]
        age_hours = (time.time() - entry["timestamp"]) / 3600
        
        return age_hours < self.ttl_hours

    def clear(self):
        """Clear all cached entries."""
        self.cache = {}
        self._save()

    def clear_expired(self):
        """Remove expired entries from cache."""
        current_time = time.time()
        keys_to_remove = []
        
        for key, entry in self.cache.items():
            age_hours = (current_time - entry["timestamp"]) / 3600
            if age_hours >= self.ttl_hours:
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            del self.cache[key]
        
        if keys_to_remove:
            self._save()
        
        return len(keys_to_remove)

    def stats(self) -> dict:
        """Get cache statistics."""
        current_time = time.time()
        valid_count = 0
        expired_count = 0
        
        for entry in self.cache.values():
            age_hours = (current_time - entry["timestamp"]) / 3600
            if age_hours < self.ttl_hours:
                valid_count += 1
            else:
                expired_count += 1
        
        return {
            "total_entries": len(self.cache),
            "valid_entries": valid_count,
            "expired_entries": expired_count,
            "ttl_hours": self.ttl_hours,
        }
