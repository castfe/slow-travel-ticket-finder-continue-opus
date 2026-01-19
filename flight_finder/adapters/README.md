# Flight Search Adapters

This directory contains adapters for different flight search implementations. All adapters implement the `FlightSearchAdapter` interface and can be used interchangeably.

## Available Adapters

### 1. FastFlightsAdapter (Default)
**File**: `fast_flights_adapter.py`

Uses the `fast-flights` library to scrape Google Flights via HTTP requests.

**Pros**:
- Fast: ~2-3 seconds per search
- Lightweight: Simple HTTP requests
- No browser dependencies

**Cons**:
- Less accurate: May miss flights that load later
- Gets "Best" view, not "Cheapest" sorted view
- Doesn't wait for dynamic content to fully load

**Best for**: Quick searches, bulk searches, when speed matters

**Usage**:
```python
from adapters import FastFlightsAdapter

adapter = FastFlightsAdapter()
result = adapter.search_one_way("SFO", "LIS", "2026-04-15", 2)
```

---

### 2. PlaywrightCheapestAdapter (Most Accurate)
**File**: `playwright_cheapest_adapter.py`

Uses Playwright to launch a real browser, wait for all flights to load, and scrape the "Cheapest" tab.

**Pros**:
- Most accurate: Gets true cheapest price from Google
- Waits for all content: Ensures complete data
- Scrapes "Cheapest" sorted view: Better deals

**Cons**:
- Slow: ~10-15 seconds per search
- Resource-intensive: Requires Chromium browser
- More fragile: CSS selectors may break if Google updates UI

**Best for**: Final validation, when accuracy is critical, small batches

**Setup**:
```bash
pip install playwright
playwright install chromium
```

**Usage**:
```python
from adapters import PlaywrightCheapestAdapter

# Default: 10 second wait, headless mode
adapter = PlaywrightCheapestAdapter()

# Custom wait time
adapter = PlaywrightCheapestAdapter(wait_time=15.0)

# Headed mode for debugging (see browser window)
adapter = PlaywrightCheapestAdapter(wait_time=10.0, headless=False)

result = adapter.search_one_way("CLT", "LIS", "2026-09-30", 1)
```

**Configuration**:
- `wait_time` (float): Seconds to wait for flights to load (default: 10.0)
- `headless` (bool): Run browser in headless mode (default: True)

**Note**: This adapter only extracts the price from the "Cheapest" tab. Other fields (airline, times, etc.) are populated with placeholders since the cheapest tab doesn't show full details.

---

### 3. MockAdapter (Testing)
**File**: `mock_adapter.py`

Returns mock data for testing without making real API calls.

**Pros**:
- Instant: No network calls
- Predictable: Known test data
- Free: No rate limiting concerns

**Cons**:
- Not real data
- Requires fixture setup

**Best for**: Unit tests, development, demos

**Usage**:
```python
from adapters import MockAdapter

adapter = MockAdapter()
adapter.add_fixture("SFO", "LIS", "2026-04-15", price=450)
result = adapter.search_one_way("SFO", "LIS", "2026-04-15", 2)
```

---

## Comparison Table

| Feature | FastFlights | PlaywrightCheapest | Mock |
|---------|-------------|-------------------|------|
| **Speed** | ~2-3s | ~10-15s | Instant |
| **Accuracy** | Good | Excellent | N/A |
| **Data Source** | Google Flights (HTTP) | Google Flights (Browser) | Fixtures |
| **Dependencies** | `fast-flights` | `playwright` + Chromium | None |
| **Resource Usage** | Low | High | Minimal |
| **Best For** | Bulk searches | Final validation | Testing |
| **Price View** | "Best" tab | "Cheapest" tab | Fixed |
| **Wait Strategy** | No wait | 10s wait | N/A |

---

## Switching Adapters

All adapters implement the same interface, so switching is easy. Just change the adapter instantiation in [main.py](../main.py):

```python
# Fast but less accurate
adapter = FastFlightsAdapter()

# OR

# Slower but most accurate
from adapters import PlaywrightCheapestAdapter
adapter = PlaywrightCheapestAdapter(wait_time=10.0, headless=True)

# OR

# Mock for testing
adapter = MockAdapter()
```

The rest of your code (caching, rate limiting, logging) works the same with any adapter.

---

## Performance Considerations

### FastFlightsAdapter
- **Time per search**: ~2-3 seconds
- **100 searches**: ~3-5 minutes
- **Memory**: Low (~50MB)

### PlaywrightCheapestAdapter
- **Time per search**: ~10-15 seconds
- **100 searches**: ~16-25 minutes
- **Memory**: High (~200-300MB per browser instance)

**Recommendation**: Use FastFlightsAdapter for initial broad searches, then use PlaywrightCheapestAdapter to validate the best deals found.

---

## Creating Custom Adapters

To create your own adapter:

1. Inherit from `FlightSearchAdapter`
2. Implement `search_one_way(origin, dest, date, passengers)`
3. Return `FlightResult` or `None`
4. Add to `__init__.py`

Example:

```python
from .base import FlightSearchAdapter
from models import FlightResult

class MyCustomAdapter(FlightSearchAdapter):
    def search_one_way(self, origin, dest, date, passengers):
        # Your implementation here
        price = self._fetch_price_somehow(origin, dest, date)

        if price is None:
            return None

        return FlightResult(
            origin=origin,
            destination=dest,
            date=date,
            price_per_person=price,
            total_price=price * passengers,
            airline="Unknown",
            departure_time="",
            arrival_time="",
            duration_minutes=0,
            stops=0,
            flight_number=None,
        )
```

---

## Troubleshooting

### PlaywrightCheapestAdapter Issues

**Problem**: "Playwright not installed" error
```bash
pip install playwright
playwright install chromium
```

**Problem**: Browser crashes or times out
- Try increasing `wait_time`: `adapter = PlaywrightCheapestAdapter(wait_time=15.0)`
- Check internet connection
- Run in headed mode to debug: `adapter = PlaywrightCheapestAdapter(headless=False)`

**Problem**: Price not found
- Google may have changed their HTML structure
- Run in headed mode to see what the page looks like
- May need to update CSS selectors in `_extract_cheapest_price()`

**Problem**: Too slow
- Reduce `wait_time` (may reduce accuracy): `adapter = PlaywrightCheapestAdapter(wait_time=5.0)`
- Or use FastFlightsAdapter for bulk searches

---

## Rate Limiting

Both FastFlightsAdapter and PlaywrightCheapestAdapter are wrapped by `RateLimitedSearcher` which:
- Adds random delays (2-4 seconds) between requests
- Caches results (4-hour TTL)
- Prevents overwhelming Google's servers

Even though PlaywrightCheapestAdapter is slow, the rate limiter still applies to be respectful of Google's resources.
