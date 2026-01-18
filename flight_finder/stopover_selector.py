"""Stopover city selection and geographic filtering."""

import math
from typing import List, Dict, Optional, Tuple

from airport_lookup import haversine_miles


# Curated list of popular stopover hubs
STOPOVER_HUBS = [
    # Asia
    {"city": "Bangkok", "code": "BKK", "lat": 13.69, "lon": 100.75, "region": "Asia"},
    {"city": "Taipei", "code": "TPE", "lat": 25.08, "lon": 121.23, "region": "Asia"},
    {"city": "Seoul", "code": "ICN", "lat": 37.46, "lon": 126.44, "region": "Asia"},
    {"city": "Tokyo", "code": "NRT", "lat": 35.76, "lon": 140.39, "region": "Asia"},
    {"city": "Singapore", "code": "SIN", "lat": 1.36, "lon": 103.99, "region": "Asia"},
    {"city": "Kuala Lumpur", "code": "KUL", "lat": 2.75, "lon": 101.71, "region": "Asia"},
    {"city": "Ho Chi Minh", "code": "SGN", "lat": 10.82, "lon": 106.65, "region": "Asia"},
    {"city": "Manila", "code": "MNL", "lat": 14.51, "lon": 121.02, "region": "Asia"},
    {"city": "Hong Kong", "code": "HKG", "lat": 22.31, "lon": 113.91, "region": "Asia"},
    
    # Europe
    {"city": "Lisbon", "code": "LIS", "lat": 38.77, "lon": -9.13, "region": "Europe"},
    {"city": "Porto", "code": "OPO", "lat": 41.24, "lon": -8.68, "region": "Europe"},
    {"city": "Madrid", "code": "MAD", "lat": 40.47, "lon": -3.56, "region": "Europe"},
    {"city": "Barcelona", "code": "BCN", "lat": 41.30, "lon": 2.08, "region": "Europe"},
    {"city": "Rome", "code": "FCO", "lat": 41.80, "lon": 12.24, "region": "Europe"},
    {"city": "Athens", "code": "ATH", "lat": 37.94, "lon": 23.94, "region": "Europe"},
    {"city": "Prague", "code": "PRG", "lat": 50.10, "lon": 14.26, "region": "Europe"},
    {"city": "Budapest", "code": "BUD", "lat": 47.43, "lon": 19.26, "region": "Europe"},
    {"city": "Dubrovnik", "code": "DBV", "lat": 42.56, "lon": 18.27, "region": "Europe"},
    {"city": "Split", "code": "SPU", "lat": 43.54, "lon": 16.30, "region": "Europe"},
    {"city": "London", "code": "LHR", "lat": 51.47, "lon": -0.46, "region": "Europe"},
    {"city": "Paris", "code": "CDG", "lat": 49.01, "lon": 2.55, "region": "Europe"},
    {"city": "Amsterdam", "code": "AMS", "lat": 52.31, "lon": 4.77, "region": "Europe"},
    {"city": "Frankfurt", "code": "FRA", "lat": 50.03, "lon": 8.57, "region": "Europe"},
    
    # Latin America
    {"city": "Mexico City", "code": "MEX", "lat": 19.44, "lon": -99.07, "region": "Latin America"},
    {"city": "Medellin", "code": "MDE", "lat": 6.16, "lon": -75.43, "region": "Latin America"},
    {"city": "Bogota", "code": "BOG", "lat": 4.70, "lon": -74.15, "region": "Latin America"},
    {"city": "Lima", "code": "LIM", "lat": -12.02, "lon": -77.11, "region": "Latin America"},
    {"city": "Buenos Aires", "code": "EZE", "lat": -34.82, "lon": -58.54, "region": "Latin America"},
    {"city": "Santiago", "code": "SCL", "lat": -33.39, "lon": -70.79, "region": "Latin America"},
    {"city": "Panama City", "code": "PTY", "lat": 9.07, "lon": -79.38, "region": "Latin America"},
    {"city": "San Jose CR", "code": "SJO", "lat": 9.99, "lon": -84.21, "region": "Latin America"},
    
    # Middle East / Africa
    {"city": "Istanbul", "code": "IST", "lat": 41.26, "lon": 28.74, "region": "Middle East"},
    {"city": "Dubai", "code": "DXB", "lat": 25.25, "lon": 55.36, "region": "Middle East"},
    {"city": "Cape Town", "code": "CPT", "lat": -33.96, "lon": 18.60, "region": "Africa"},
    {"city": "Marrakech", "code": "RAK", "lat": 31.61, "lon": -8.04, "region": "Africa"},
    {"city": "Cairo", "code": "CAI", "lat": 30.12, "lon": 31.41, "region": "Middle East"},
    
    # North America (for connections)
    {"city": "New York", "code": "JFK", "lat": 40.64, "lon": -73.78, "region": "North America"},
    {"city": "Los Angeles", "code": "LAX", "lat": 33.94, "lon": -118.41, "region": "North America"},
    {"city": "Miami", "code": "MIA", "lat": 25.79, "lon": -80.29, "region": "North America"},
    
    # Other
    {"city": "Reykjavik", "code": "KEF", "lat": 63.99, "lon": -22.62, "region": "Europe"},
    {"city": "Honolulu", "code": "HNL", "lat": 21.32, "lon": -157.92, "region": "Pacific"},
]


def calculate_path_distance(
    point_lat: float,
    point_lon: float,
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float
) -> float:
    """
    Calculate approximate distance from a point to the great-circle path.
    
    Uses cross-track distance formula approximation.
    
    Args:
        point_lat, point_lon: The point to measure from
        origin_lat, origin_lon: Start of the path
        dest_lat, dest_lon: End of the path
        
    Returns:
        Distance in miles from point to path
    """
    R = 3959  # Earth radius in miles
    
    # Convert to radians
    point_lat_r = math.radians(point_lat)
    point_lon_r = math.radians(point_lon)
    origin_lat_r = math.radians(origin_lat)
    origin_lon_r = math.radians(origin_lon)
    dest_lat_r = math.radians(dest_lat)
    dest_lon_r = math.radians(dest_lon)
    
    # Angular distance from origin to point
    d_origin_point = haversine_miles(origin_lat, origin_lon, point_lat, point_lon) / R
    
    # Bearing from origin to destination
    y = math.sin(dest_lon_r - origin_lon_r) * math.cos(dest_lat_r)
    x = (math.cos(origin_lat_r) * math.sin(dest_lat_r) - 
         math.sin(origin_lat_r) * math.cos(dest_lat_r) * math.cos(dest_lon_r - origin_lon_r))
    bearing_od = math.atan2(y, x)
    
    # Bearing from origin to point
    y2 = math.sin(point_lon_r - origin_lon_r) * math.cos(point_lat_r)
    x2 = (math.cos(origin_lat_r) * math.sin(point_lat_r) - 
          math.sin(origin_lat_r) * math.cos(point_lat_r) * math.cos(point_lon_r - origin_lon_r))
    bearing_op = math.atan2(y2, x2)
    
    # Cross-track distance
    cross_track = math.asin(math.sin(d_origin_point) * math.sin(bearing_op - bearing_od))
    
    return abs(cross_track * R)


def get_relevant_stopovers(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    num_stops: int = 1,
    max_results: int = 15
) -> List[Dict]:
    """
    Get stopover hubs relevant for a route.
    
    Scores each hub by:
    1. Distance from great-circle path (closer = better)
    2. Must be geographically "between" origin and destination
    3. Excludes hubs too close to origin or destination
    
    Args:
        origin_lat, origin_lon: Origin coordinates
        dest_lat, dest_lon: Destination coordinates
        num_stops: Number of stopovers planned (affects scoring)
        max_results: Maximum number of hubs to return
        
    Returns:
        List of hub dicts with added 'path_distance' and 'score' fields
    """
    direct_distance = haversine_miles(origin_lat, origin_lon, dest_lat, dest_lon)
    
    # Minimum distance from endpoints (at least 10% of route)
    min_endpoint_dist = max(200, direct_distance * 0.1)
    
    # Maximum detour allowed (50% extra distance)
    max_via_distance = direct_distance * 1.5
    
    scored_hubs = []
    
    for hub in STOPOVER_HUBS:
        hub_lat = hub["lat"]
        hub_lon = hub["lon"]
        
        # Distance to origin and destination
        dist_to_origin = haversine_miles(hub_lat, hub_lon, origin_lat, origin_lon)
        dist_to_dest = haversine_miles(hub_lat, hub_lon, dest_lat, dest_lon)
        
        # Skip if too close to origin or destination
        if dist_to_origin < min_endpoint_dist or dist_to_dest < min_endpoint_dist:
            continue
        
        # Skip if it's a significant detour
        via_distance = dist_to_origin + dist_to_dest
        if via_distance > max_via_distance:
            continue
        
        # Calculate distance from great-circle path
        path_dist = calculate_path_distance(
            hub_lat, hub_lon,
            origin_lat, origin_lon,
            dest_lat, dest_lon
        )
        
        # Calculate detour ratio (1.0 = on direct path)
        detour_ratio = via_distance / direct_distance if direct_distance > 0 else float('inf')
        
        # Score: lower is better
        # Combine path distance and detour ratio
        score = path_dist + (detour_ratio - 1) * 500
        
        scored_hubs.append({
            **hub,
            "path_distance": round(path_dist),
            "detour_ratio": round(detour_ratio, 2),
            "via_distance": round(via_distance),
            "score": score,
        })
    
    # Sort by score (lower = better)
    scored_hubs.sort(key=lambda x: x["score"])
    
    return scored_hubs[:max_results]


def display_stopover_options(
    stopovers: List[Dict],
    origin_code: str,
    dest_code: str
) -> List[str]:
    """
    Display stopover options and get user selection.
    
    Args:
        stopovers: List of stopover hub dicts
        origin_code: Origin airport code (for display)
        dest_code: Destination airport code (for display)
        
    Returns:
        List of selected stopover codes
    """
    if not stopovers:
        print("\nNo relevant stopovers found for this route.")
        return []
    
    print(f"\nAnalyzing route {origin_code} → {dest_code}...")
    print(f"Relevant stopover cities:\n")
    
    for i, hub in enumerate(stopovers, 1):
        region = hub.get("region", "")
        path_dist = hub.get("path_distance", 0)
        print(f"  [{i:2}] {hub['city']} ({hub['code']}) - {path_dist:,} mi from path [{region}]")
    
    print(f"  [ALL] Search all above")
    
    # Get selection
    selection = input(f"\nSelect stopovers [ALL]: ").strip() or "ALL"
    
    if selection.upper() == "ALL":
        return [h["code"] for h in stopovers]
    
    # Parse comma-separated numbers or codes
    selected_codes = []
    for part in selection.split(','):
        part = part.strip()
        try:
            idx = int(part) - 1
            if 0 <= idx < len(stopovers):
                selected_codes.append(stopovers[idx]["code"])
        except ValueError:
            # Maybe they typed a code directly
            if len(part) == 3 and part.upper().isalpha():
                code = part.upper()
                if any(h["code"] == code for h in stopovers):
                    selected_codes.append(code)
    
    return selected_codes if selected_codes else [stopovers[0]["code"]]


def get_hub_by_code(code: str) -> Optional[Dict]:
    """
    Get a stopover hub by its airport code.
    
    Args:
        code: 3-letter IATA code
        
    Returns:
        Hub dict or None if not found
    """
    code_upper = code.upper()
    for hub in STOPOVER_HUBS:
        if hub["code"] == code_upper:
            return hub
    return None


def filter_sequential_stopovers(
    stopovers: List[str],
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float
) -> List[Tuple[str, ...]]:
    """
    Filter stopover permutations to only include geographically sensible orderings.
    
    For multiple stopovers, ensures they are in a logical geographic sequence.
    
    Args:
        stopovers: List of stopover codes
        origin_lat, origin_lon: Origin coordinates
        dest_lat, dest_lon: Destination coordinates
        
    Returns:
        List of valid stopover orderings (tuples)
    """
    import itertools
    
    if len(stopovers) <= 1:
        return [tuple(stopovers)] if stopovers else [()]
    
    valid_orderings = []
    
    for perm in itertools.permutations(stopovers):
        # Check if this ordering is geographically sensible
        points = [(origin_lat, origin_lon)]
        
        for code in perm:
            hub = get_hub_by_code(code)
            if hub:
                points.append((hub["lat"], hub["lon"]))
        
        points.append((dest_lat, dest_lon))
        
        # Calculate total distance for this ordering
        total_dist = 0
        for i in range(len(points) - 1):
            total_dist += haversine_miles(
                points[i][0], points[i][1],
                points[i+1][0], points[i+1][1]
            )
        
        # Compare to direct distance
        direct_dist = haversine_miles(origin_lat, origin_lon, dest_lat, dest_lon)
        
        # Allow up to 75% extra distance for multi-stop
        if total_dist <= direct_dist * 1.75:
            valid_orderings.append(perm)
    
    return valid_orderings if valid_orderings else [tuple(stopovers)]
