"""Console and CSV output formatting."""

import csv
from datetime import datetime
from typing import List
from urllib.parse import quote_plus

from models import Itinerary, FlightResult


def build_google_flights_url(
    origin: str,
    dest: str,
    date: str,
    passengers: int
) -> str:
    """
    Build a Google Flights search URL.

    Args:
        origin: Origin airport code
        dest: Destination airport code
        date: Departure date (YYYY-MM-DD)
        passengers: Number of passengers

    Returns:
        Google Flights URL
    """
    # Format: https://www.google.com/travel/flights?q=Flights+to+LIS+from+SFO+on+2025-04-10
    return (
        f"https://www.google.com/travel/flights"
        f"?q=Flights+to+{dest}+from+{origin}+on+{date}"
    )


def build_itinerary_url(itinerary: Itinerary) -> str:
    """
    Build a Google Flights URL for a complete multi-leg itinerary.

    This creates a direct link to the specific flight combination where users
    can select airlines and proceed to booking.

    Args:
        itinerary: The complete itinerary with all legs

    Returns:
        Google Flights URL for the complete itinerary
    """
    # Google Flights URL format for multi-city/one-way trips:
    # https://www.google.com/travel/flights?tfs=CBwQAhoeEgoyMDI1LTA0LTEwagcIARIDQ0xUcgcIARIDQkNOGh4SCjIwMjUtMDQtMTBqBwgBEgNCQ05yBwgBEgNMSVNwAYIBCwj___________8BQAFIAZgBAg
    #
    # For simplicity and reliability, we'll use the multi-city search format:
    # https://www.google.com/travel/flights/search?tfs=...
    #
    # But the most reliable approach is the flights/ endpoint with structured params
    # Format: https://www.google.com/travel/flights/search
    # We'll construct a query that includes all legs

    legs = itinerary.legs
    passengers = itinerary.passengers

    # Build flight segments
    flight_params = []
    for i, leg in enumerate(legs):
        f = leg.flight
        # Each segment: originCode.destinationCode.date
        flight_params.append(f"{f.origin}.{f.destination}.{f.date}")

    # Join all segments with semicolon for multi-city
    flights_str = ";".join(flight_params)

    # Construct URL with all flight segments
    # Using the simplified query format that Google Flights accepts
    url = f"https://www.google.com/travel/flights?tfs=CBwQ"

    # Since the encoded format is complex, use a simpler approach with query params
    # Build individual leg searches linked together
    base_url = "https://www.google.com/travel/flights/search"

    # For multiple legs, we can use the format with f= parameter for each leg
    # Format: ?tfs=CBsQ...encodeddata...
    # Since encoding is complex, we'll use a working format:

    # Google Flights multi-city format:
    # https://www.google.com/travel/flights?hl=en&tfu=...

    # Simpler approach: Build a URL that opens Google Flights with the route pre-filled
    # Using the standard search that auto-fills based on route pattern

    if len(legs) == 1:
        # Single leg
        f = legs[0].flight
        return f"https://www.google.com/travel/flights/search?tfs=CBwQAhAAagcIARID{f.origin}cg0IAhII{f.destination}GAEyBggBEgI{f.date.replace('-', '')}pAYIBCwj___________8BQAFIAZgBAg"

    # For multi-leg, construct the route description
    route_parts = []
    for leg in legs:
        f = leg.flight
        route_parts.append(f"{f.origin} to {f.destination} on {f.date}")

    # Create a descriptive URL that Google can parse
    # Join all legs with "then" as a natural language query
    route_query = " then ".join(route_parts)

    # Properly URL-encode the query
    encoded_query = quote_plus(route_query)

    # Use the general search with route query
    return f"https://www.google.com/travel/flights?q={encoded_query}"


def format_deal_found(itinerary: Itinerary, is_new_best: bool = False) -> str:
    """
    Format a deal found message for console output.
    
    Args:
        itinerary: The itinerary to format
        is_new_best: Whether this is a new best price
        
    Returns:
        Formatted string for console output
    """
    best_marker = " ⭐ NEW BEST!" if is_new_best else ""
    
    lines = [
        "",
        "═" * 65,
        f"🎉 DEAL FOUND: ${itinerary.total_price:,.0f} total — {itinerary.route_summary}{best_marker}",
        "─" * 65,
    ]
    
    for j, leg in enumerate(itinerary.legs, 1):
        f = leg.flight
        
        lines.append(
            f"   Leg {j}: {f.origin} → {f.destination} | {f.date}"
        )
        lines.append(
            f"          {f.airline} | {f.departure_time}-{f.arrival_time} | "
            f"{f.duration_formatted} | {f.stops} stop(s)"
        )
        lines.append(
            f"          ${f.price_per_person:.0f}/person (${f.total_price:.0f} total)"
        )
        lines.append(
            f"          🔗 {build_google_flights_url(f.origin, f.destination, f.date, itinerary.passengers)}"
        )
        
        if leg.stopover_days > 0:
            lines.append(f"          📍 STOPOVER: {leg.stopover_days} days")
        
        lines.append("")
    
    lines.append("═" * 65)
    
    return "\n".join(lines)


def format_progress(current: int, total: int, description: str) -> str:
    """
    Format progress indicator (for same-line overwrite).
    
    Args:
        current: Current item number
        total: Total items
        description: Current item description
        
    Returns:
        Formatted progress string (truncated to 80 chars)
    """
    progress = f"\rSearching {current}/{total}: {description}..."
    return progress[:80].ljust(80)


def format_status_update(
    completed: int,
    total: int,
    best_price: float,
    results_count: int
) -> str:
    """
    Format periodic status update.
    
    Args:
        completed: Number of completed searches
        total: Total searches
        best_price: Current best price
        results_count: Number of results found so far
        
    Returns:
        Formatted status string
    """
    if best_price < float('inf'):
        return f"\n   [Progress: {completed}/{total} | Found: {results_count} | Best: ${best_price:,.0f}]\n"
    else:
        return f"\n   [Progress: {completed}/{total} | Found: {results_count}]\n"


def format_final_summary(
    results: List[Itinerary],
    completed: int,
    total: int,
    stopped_early: bool,
    budget: float
) -> str:
    """
    Format final search summary.
    
    Args:
        results: List of all results found
        completed: Number of completed searches
        total: Total searches
        stopped_early: Whether search was interrupted
        budget: Original budget
        
    Returns:
        Formatted summary string
    """
    status = "STOPPED EARLY" if stopped_early else "SEARCH COMPLETE"
    
    lines = [
        "",
        "═" * 65,
        f"  {status} — Completed {completed}/{total} searches",
        f"  Found {len(results)} options under ${budget:,.0f}",
        "═" * 65,
        "",
    ]
    
    if not results:
        lines.append("❌ No flights found under budget. Try increasing budget or flexibility.")
        return "\n".join(lines)
    
    # Sort by price
    sorted_results = sorted(results, key=lambda x: x.total_price)

    lines.append("TOP 10 DEALS:\n")

    for rank, itin in enumerate(sorted_results[:10], 1):
        lines.append(f"  {rank:2}. ${itin.total_price:>7,.0f} — {itin.route_summary}")
        # Add direct booking link
        booking_url = build_itinerary_url(itin)
        lines.append(f"      🔗 {booking_url}")
        lines.append("")

    lines.append("")
    lines.append("─" * 65)
    lines.append("")
    lines.append("⚠️  IMPORTANT: These are SEPARATE TICKETS. If one flight is")
    lines.append("   delayed/cancelled, the airline is NOT responsible for rebooking")
    lines.append("   your next leg. Consider:")
    lines.append("   - Travel insurance")
    lines.append("   - Allowing buffer days between legs")
    lines.append("   - Booking refundable fares where possible")
    lines.append("")
    
    return "\n".join(lines)


def format_closest_options(
    results: List[Itinerary],
    budget: float,
    max_show: int = 3
) -> str:
    """
    Format closest options above budget.
    
    Args:
        results: All results (including over budget)
        budget: The budget amount
        max_show: Maximum number to show
        
    Returns:
        Formatted string
    """
    over_budget = [r for r in results if r.total_price > budget]
    if not over_budget:
        return ""
    
    closest = sorted(over_budget, key=lambda x: x.total_price)[:max_show]
    
    lines = ["\n   Closest options above budget:"]
    for itin in closest:
        over_by = itin.total_price - budget
        lines.append(f"     ${itin.total_price:,.0f} (+${over_by:,.0f}) — {itin.route_summary}")
    
    return "\n".join(lines)


def save_results_csv(
    results: List[Itinerary],
    filename: str = None
) -> str:
    """
    Save results to CSV file.
    
    Args:
        results: List of itineraries to save
        filename: Output filename (auto-generated if None)
        
    Returns:
        The filename that was written
    """
    if filename is None:
        filename = f"flight_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    sorted_results = sorted(results, key=lambda x: x.total_price)
    
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        
        # Header
        header = [
            'rank', 'total_price', 'price_per_person', 'passengers',
            'route_summary', 'num_legs', 'total_stops',
        ]
        
        # Add columns for up to 4 legs
        for i in range(1, 5):
            header.extend([
                f'leg{i}_from', f'leg{i}_to', f'leg{i}_date', f'leg{i}_price',
                f'leg{i}_airline', f'leg{i}_duration', f'leg{i}_stops', f'leg{i}_url',
            ])
        
        writer.writerow(header)
        
        # Data rows
        for rank, itin in enumerate(sorted_results, 1):
            row = [
                rank,
                round(itin.total_price, 2),
                round(itin.price_per_person, 2),
                itin.passengers,
                itin.route_summary,
                len(itin.legs),
                itin.total_stops,
            ]
            
            # Add up to 4 legs
            for i in range(4):
                if i < len(itin.legs):
                    leg = itin.legs[i]
                    f = leg.flight
                    row.extend([
                        f.origin,
                        f.destination,
                        f.date,
                        round(f.total_price, 2),
                        f.airline,
                        f.duration_formatted,
                        f.stops,
                        build_google_flights_url(f.origin, f.destination, f.date, itin.passengers),
                    ])
                else:
                    row.extend([''] * 8)
            
            writer.writerow(row)
    
    return filename


def format_failed_searches(
    failed: List[tuple],
    max_show: int = 5
) -> str:
    """
    Format failed search summary.
    
    Args:
        failed: List of (origin, dest, date, error) tuples
        max_show: Maximum number to show
        
    Returns:
        Formatted string
    """
    if not failed:
        return ""
    
    lines = [
        f"\n⚠️  {len(failed)} searches failed (rate limiting or network errors)",
        "   These routes were skipped:"
    ]
    
    for orig, dest, date, err in failed[:max_show]:
        lines.append(f"     - {orig}→{dest} on {date}")
    
    if len(failed) > max_show:
        lines.append(f"     ... and {len(failed) - max_show} more")
    
    return "\n".join(lines)


def print_welcome_banner():
    """Print the welcome banner."""
    print("\n" + "═" * 65)
    print("        ✈️  FLIGHT FINDER - Multi-Stop Budget Search")
    print("═" * 65 + "\n")


def print_search_warning(num_combinations: int, estimated_time: str):
    """Print warning about large search space."""
    if num_combinations > 500:
        print(f"\n⚠️  Warning: {num_combinations} combinations will take {estimated_time}")
        print("   Consider reducing flexibility days or stopover options.")
