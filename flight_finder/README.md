# Flight Finder Tool

A Python CLI tool that finds the best flight combinations (including multi-stop itineraries) for 2+ passengers within a total budget. Perfect for slow travel retirement planning.

## Features

- **Multi-airport search**: Search from multiple nearby airports (e.g., SFO, OAK, SJC)
- **Flexible dates**: Search across a date range for the best prices
- **Stopover support**: Find hidden-city and multi-leg itineraries that can save money
- **Budget filtering**: Only shows options under your total budget
- **Progress tracking**: See deals as they're found, with Ctrl+C to stop early
- **Caching**: Results are cached to avoid redundant searches
- **Resume capability**: Checkpoint saves let you resume interrupted searches

## Installation

1. Clone or download this repository:
   ```bash
   cd flight_finder
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the tool:
   ```bash
   python main.py
   ```

The airport database will be automatically downloaded on first run.

## Quick Start

### Command-Line Mode (Recommended for repeat searches)

```bash
# Simple roundtrip search
python main.py --from JFK --to CDG --depart 2025-03-15 --return 2025-03-22 --budget 1500

# Multiple origin airports, one-way
python main.py --from JFK,EWR,LGA --to LAX --depart 2025-04-01 --oneway --budget 400

# With stopovers and flexibility
python main.py --from SFO --to FCO --depart 2025-05-01 --return 2025-05-15 \
               --budget 2000 --passengers 2 --flex 5 --stopovers LHR,CDG

# Full options with auto-confirm
python main.py --from SFO --to LIS --depart 2025-06-01 --return 2025-06-10 \
               --budget 3000 --passengers 3 --flex 3 --return-flex 5 \
               --stopovers KEF,MAD --stopover-min 2 --stopover-max 4 -y
```

### Interactive Mode

Just run without arguments:
```bash
python main.py
```

```
=== ✈️  FLIGHT FINDER - Multi-Stop Budget Search ===

Origin city or airport codes: San Francisco
Searching airports near San Francisco...
Found 4 airports within 50 miles:
  [1] SFO - San Francisco International (0 mi)
  [2] OAK - Oakland International (12 mi)
  [3] SJC - San Jose International (35 mi)
  [ALL] Search all above
Select airports [ALL]: ALL

Destination city or airport codes: Lisbon
Found 1 airport:
  [1] LIS - Lisbon Portela
Select airports [1]: 1

Number of passengers [2]: 2
Trip type - oneway/roundtrip [roundtrip]: roundtrip
Departure date (YYYY-MM-DD): 2025-04-10
Flexibility ± days [3]: 3
Return date (YYYY-MM-DD): 2025-04-28
Return flexibility ± days [3]: 3

Number of stopovers (0-3) [0]: 1
Min days at each stopover [2]: 3
Max days at each stopover [5]: 5

Analyzing route SFO → LIS...
Relevant stopover cities:
  [ 1] Reykjavik (KEF) - 1,245 mi from path [Europe]
  [ 2] London (LHR) - 892 mi from path [Europe]
  [ 3] Madrid (MAD) - 312 mi from path [Europe]
  [ALL] Search all above
Select stopovers [ALL]: 1,3

Total budget for all flights USD: 2500

============================================================
To repeat this search, run:
  python main.py --from SFO,OAK,SJC --to LIS --depart 2025-04-10 --return 2025-04-28 --budget 2500 --passengers 2 --stopovers KEF,MAD
============================================================

Starting search... (234 combinations)
Press Ctrl+C anytime to stop and see results found so far.
```

## Command-Line Arguments

| Argument | Short | Description | Default |
|----------|-------|-------------|---------|
| `--from` | `-f` | Origin airport code(s) or city name | Required |
| `--to` | `-t` | Destination airport code(s) or city name | Required |
| `--depart` | `-d` | Departure date (YYYY-MM-DD) | Required |
| `--budget` | `-b` | Total budget in USD for all passengers | Required |
| `--return` | `-r` | Return date (YYYY-MM-DD) | - |
| `--oneway` | | One-way trip (default is roundtrip) | `false` |
| `--passengers` | `-p` | Number of passengers | `2` |
| `--flex` | | Departure date flexibility ±days | `3` |
| `--return-flex` | | Return date flexibility ±days | `3` |
| `--stopovers` | `-s` | Stopover airport codes (comma-separated) | - |
| `--stopover-min` | | Minimum days at each stopover | `2` |
| `--stopover-max` | | Maximum days at each stopover | `5` |
| `--interactive` | `-i` | Force interactive mode | `false` |
| `--yes` | `-y` | Skip confirmation prompts | `false` |

### Examples

```bash
# Basic roundtrip
python main.py -f JFK -t CDG -d 2025-03-15 -r 2025-03-22 -b 1500

# One-way with 3 passengers
python main.py --from LAX --to NRT --depart 2025-04-01 --oneway --budget 2000 -p 3

# Flexible dates (±7 days)
python main.py -f SFO -t LHR -d 2025-05-01 -r 2025-05-15 -b 1800 --flex 7 --return-flex 7

# With stopovers (3-5 days each)
python main.py -f BOS -t FCO -d 2025-06-01 -r 2025-06-20 -b 2500 \
               -s LIS,MAD --stopover-min 3 --stopover-max 5

# Multiple airports + auto-confirm large searches
python main.py -f JFK,EWR,LGA -t CDG,ORY -d 2025-07-01 -r 2025-07-14 -b 2000 -y
```

## Interactive Input Parameters

### Origin & Destination
- **City name**: `San Francisco` → searches nearby airports
- **Single code**: `SFO` → uses that specific airport
- **Multiple codes**: `SFO, OAK, SJC` → searches all listed airports

### Dates
- **Format**: YYYY-MM-DD (e.g., `2025-04-10`)
- **Flexibility**: Days before/after to search (e.g., `±3` searches 7 days)

### Stopovers (0-3)
When you add stopovers, the tool:
1. Analyzes your route geography
2. Suggests relevant stopover cities
3. Searches all combinations of:
   - Different stopover airports
   - Different stopover durations (within your min/max)
   - Different departure dates

### Budget
Total budget for ALL passengers and ALL flight legs combined.

## Understanding the Output

### Real-time Results
```
═════════════════════════════════════════════════════════════════
🎉 DEAL FOUND: $1,156 total — SFO → KEF (3d) → LIS → SFO ⭐ NEW BEST!
─────────────────────────────────────────────────────────────────
   Leg 1: SFO → KEF | 2025-04-11
          Icelandair | 4:30 PM-6:15 AM+1 | 7h 45m | 0 stop(s)
          $189/person ($378 total)
          🔗 https://www.google.com/travel/flights?q=...
          📍 STOPOVER: 3 days

   Leg 2: KEF → LIS | 2025-04-14
          Icelandair | 8:00 AM-1:30 PM | 3h 30m | 0 stop(s)
          $142/person ($284 total)
          🔗 https://www.google.com/travel/flights?q=...
          
   ...
═════════════════════════════════════════════════════════════════
```

### Final Summary
At the end (or when you press Ctrl+C), you get:
- Top 10 deals sorted by price
- CSV file with all results
- Search statistics

## How Stopover Selection Works

The tool scores potential stopover cities by:

1. **Path distance**: How far the city is from the direct route
2. **Detour ratio**: Total distance vs direct distance (max 1.5x)
3. **Geographic position**: Must be logically "between" origin and destination

For example, SFO → LIS:
- Reykjavik (KEF) is great: minimal detour, on the way
- Tokyo (NRT) is excluded: huge detour, wrong direction

## Limitations & Disclaimers

### ⚠️ SEPARATE TICKETS
Multi-leg itineraries are **NOT** protected bookings. If one flight is delayed or cancelled:
- The airline is NOT responsible for rebooking connecting flights
- You may miss subsequent flights with no compensation

**Recommendations:**
- Travel insurance
- Buffer days between legs
- Refundable fares where possible

### Price Accuracy
- Prices are estimates from Google Flights
- Actual prices change frequently
- Always verify on the airline's website before booking

### Rate Limiting
- The tool runs slowly by design (2-4 seconds between searches)
- This avoids being blocked by Google
- Large searches can take 30+ minutes

### Technical Limitations
- Depends on Google Flights HTML structure
- May break if Google changes their website
- The `fast-flights` library may need updates

## Troubleshooting

### "No airports found near [city]"
- Try a different city name spelling
- Use airport codes directly: `SFO` or `SFO, OAK`

### "No flights found under budget"
- Increase your budget
- Add more flexibility days
- Try different airports or stopovers

### Search seems stuck
- This is normal - searches take 2-4 seconds each
- Press Ctrl+C to stop and see results found so far

### Import errors
- Ensure you're in the `flight_finder` directory
- Run `pip install -r requirements.txt`

## Project Structure

```
flight_finder/
├── main.py                 # Entry point, user prompts
├── models.py               # Data classes (FlightResult, Itinerary, etc.)
├── cache.py                # Search result caching
├── checkpoint.py           # Resume interrupted searches
├── airport_lookup.py       # Airport database & city search
├── stopover_selector.py    # Hub list & geographic filtering
├── flight_search.py        # Search orchestration & rate limiting
├── output_formatter.py     # Console & CSV output
├── adapters/
│   ├── base.py             # Abstract adapter interface
│   ├── fast_flights_adapter.py  # Real Google Flights searches
│   └── mock_adapter.py     # For testing
├── data/
│   ├── airports.csv        # Auto-downloaded airport database
│   └── flight_cache.json   # Cached search results
├── checkpoints/            # Resume files
├── tests/
│   ├── test_search.py
│   ├── test_adapters.py
│   └── fixtures/           # Mock flight data
└── requirements.txt
```

## Development

### Running Tests
```bash
cd flight_finder
pip install pytest
pytest tests/ -v
```

### Using Mock Adapter
For development without hitting Google Flights:

```python
# In main.py, change:
adapter = FastFlightsAdapter()  # Production
# To:
adapter = MockAdapter()  # Testing
```

### Adding Test Fixtures
Add JSON files to `tests/fixtures/` with naming: `{origin}_{dest}_{date}.json`

## License

MIT License - feel free to modify and share.

## Credits

- [fast-flights](https://github.com/AWeirdDev/flights) - Google Flights scraping library
- [OurAirports](https://ourairports.com/) - Airport database
