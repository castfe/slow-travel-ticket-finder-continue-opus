"""Airport database loading and radius search."""

import csv
import math
import os
import urllib.request
from typing import List, Dict, Optional


AIRPORTS_URL = "https://ourairports.com/data/airports.csv"
AIRPORTS_FILE = "data/airports.csv"

# Cache loaded airports in memory
_airports_cache: List[Dict] = []


def download_airports_if_needed():
    """Download airports.csv on first run."""
    if os.path.exists(AIRPORTS_FILE):
        return
    
    os.makedirs("data", exist_ok=True)
    print("Downloading airport database...")
    
    try:
        urllib.request.urlretrieve(AIRPORTS_URL, AIRPORTS_FILE)
        print("Done.")
    except Exception as e:
        print(f"Failed to download airports database: {e}")
        print(f"Please manually download from {AIRPORTS_URL}")
        print(f"and save to {AIRPORTS_FILE}")
        raise


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great-circle distance between two points in miles.
    
    Args:
        lat1, lon1: First point coordinates (degrees)
        lat2, lon2: Second point coordinates (degrees)
        
    Returns:
        Distance in miles
    """
    R = 3959  # Earth's radius in miles
    
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    
    return R * c


def load_airports() -> List[Dict]:
    """
    Load airports from CSV file.
    
    Returns:
        List of airport dictionaries
    """
    global _airports_cache
    
    if _airports_cache:
        return _airports_cache
    
    download_airports_if_needed()
    
    airports = []
    
    with open(AIRPORTS_FILE, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            # Only include medium and large airports with IATA codes
            if row.get('type') not in ('medium_airport', 'large_airport'):
                continue
            
            iata_code = row.get('iata_code', '').strip()
            if not iata_code or len(iata_code) != 3:
                continue
            
            try:
                lat = float(row.get('latitude_deg', 0))
                lon = float(row.get('longitude_deg', 0))
            except (ValueError, TypeError):
                continue
            
            airports.append({
                'code': iata_code.upper(),
                'name': row.get('name', ''),
                'city': row.get('municipality', ''),
                'country': row.get('iso_country', ''),
                'lat': lat,
                'lon': lon,
                'type': row.get('type', ''),
            })
    
    _airports_cache = airports
    return airports


def find_airports_near_city(city_name: str, radius_miles: int = 50, interactive: bool = True) -> List[Dict]:
    """
    Find airports within radius of a city.

    Searches by municipality name with smart matching:
    - Exact matches are prioritized over partial matches
    - When multiple cities match, user can select which one

    Args:
        city_name: City name to search for
        radius_miles: Search radius in miles
        interactive: If True, prompt user to disambiguate multiple cities

    Returns:
        List of airports with distance information, sorted by distance
    """
    airports = load_airports()

    city_lower = city_name.lower().strip()

    # Find airports that match the city name or airport name
    exact_matches = []
    partial_matches = []

    for airport in airports:
        airport_city = airport.get('city', '').lower()
        airport_name = airport.get('name', '').lower()

        # Exact match on city (case-insensitive)
        if airport_city == city_lower:
            exact_matches.append(airport)
        # Partial match on city or name (contains the search term)
        elif city_lower in airport_city or city_lower in airport_name:
            partial_matches.append(airport)

    # Prioritize exact matches
    matching_airports = exact_matches if exact_matches else partial_matches

    if not matching_airports:
        return []

    # Group airports by city to detect ambiguity
    cities_map = {}
    for airport in matching_airports:
        city_key = f"{airport['city']}, {airport['country']}"
        if city_key not in cities_map:
            cities_map[city_key] = []
        cities_map[city_key].append(airport)

    # If multiple distinct cities match, let user choose
    center_airport = None
    if len(cities_map) > 1 and interactive:
        print(f"\nMultiple cities found matching '{city_name}':")
        city_options = list(cities_map.keys())

        for i, city_key in enumerate(city_options, 1):
            airport_codes = ', '.join([a['code'] for a in cities_map[city_key][:3]])
            print(f"  [{i}] {city_key} ({airport_codes})")

        while True:
            try:
                choice = input(f"Select city [1-{len(city_options)}] or [0] to cancel: ").strip()
                idx = int(choice)
                if idx == 0:
                    return []
                if 1 <= idx <= len(city_options):
                    selected_city = city_options[idx - 1]
                    center_airport = cities_map[selected_city][0]
                    break
                print(f"Please enter a number between 1 and {len(city_options)}")
            except (ValueError, KeyboardInterrupt):
                return []
    else:
        # Use the first matching airport as center
        center_airport = matching_airports[0]

    center_lat = center_airport['lat']
    center_lon = center_airport['lon']

    # Find all airports within radius of that center
    nearby = []

    for airport in airports:
        distance = haversine_miles(
            center_lat, center_lon,
            airport['lat'], airport['lon']
        )

        if distance <= radius_miles:
            nearby.append({
                **airport,
                'distance_miles': round(distance, 1)
            })

    # Sort by distance
    nearby.sort(key=lambda x: x['distance_miles'])

    return nearby


def find_airport_by_code(code: str) -> Optional[Dict]:
    """
    Find a single airport by IATA code.
    
    Args:
        code: 3-letter IATA code
        
    Returns:
        Airport dict or None if not found
    """
    airports = load_airports()
    code_upper = code.upper().strip()
    
    for airport in airports:
        if airport['code'] == code_upper:
            return airport
    
    return None


def get_airport_coordinates(code: str) -> Optional[tuple]:
    """
    Get coordinates for an airport code.
    
    Args:
        code: 3-letter IATA code
        
    Returns:
        (lat, lon) tuple or None if not found
    """
    airport = find_airport_by_code(code)
    if airport:
        return (airport['lat'], airport['lon'])
    return None


def parse_airport_input(user_input: str, radius: int = 50) -> List[str]:
    """
    Parse user input for airport selection.
    
    Accepts:
    - City name: "San Francisco" → finds SFO, OAK, SJC
    - Comma-separated codes: "SFO, OAK, SJC" → returns as-is
    - Single code: "SFO" → returns ["SFO"]
    
    Args:
        user_input: User's input string
        radius: Search radius in miles for city search
        
    Returns:
        List of airport codes
    """
    user_input = user_input.strip()
    
    if not user_input:
        return []
    
    # Check if it's comma-separated codes
    if ',' in user_input:
        codes = [code.strip().upper() for code in user_input.split(',')]
        # Validate codes
        valid_codes = []
        for code in codes:
            if len(code) == 3 and code.isalpha():
                valid_codes.append(code)
        return valid_codes
    
    # Check if it's a single 3-letter code
    if len(user_input) == 3 and user_input.isalpha():
        return [user_input.upper()]
    
    # Otherwise, treat as city name
    airports = find_airports_near_city(user_input, radius)
    return [a['code'] for a in airports]


def display_airport_options(airports: List[Dict]) -> List[str]:
    """
    Display airport options and get user selection.
    
    Args:
        airports: List of airport dicts to display
        
    Returns:
        List of selected airport codes
    """
    if not airports:
        return []
    
    print(f"\nFound {len(airports)} airport(s):")
    
    for i, airport in enumerate(airports, 1):
        dist_str = f" ({airport['distance_miles']:.0f} mi)" if 'distance_miles' in airport else ""
        print(f"  [{i}] {airport['code']} - {airport['name']}{dist_str}")
    
    if len(airports) > 1:
        print(f"  [ALL] Search all above")
    
    # Get selection
    default = "ALL" if len(airports) > 1 else "1"
    selection = input(f"Select airports [{default}]: ").strip() or default
    
    if selection.upper() == "ALL":
        return [a['code'] for a in airports]
    
    # Parse comma-separated numbers
    selected_codes = []
    for part in selection.split(','):
        part = part.strip()
        try:
            idx = int(part) - 1
            if 0 <= idx < len(airports):
                selected_codes.append(airports[idx]['code'])
        except ValueError:
            # Maybe they typed a code directly
            if len(part) == 3 and part.upper().isalpha():
                selected_codes.append(part.upper())
    
    return selected_codes if selected_codes else [airports[0]['code']]
