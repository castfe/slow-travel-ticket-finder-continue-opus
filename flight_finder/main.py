#!/usr/bin/env python3
"""
Flight Finder Tool - Multi-Leg Budget Travel Search

A CLI tool that finds the best flight combinations (including multi-stop 
itineraries) for 2+ passengers within a total budget.
"""

import argparse
import signal
import sys
from datetime import datetime
from typing import List, Optional

from models import Itinerary, SearchCombination
from adapters import FastFlightsAdapter, MockAdapter
from airport_lookup import (
    download_airports_if_needed,
    find_airports_near_city,
    find_airport_by_code,
    display_airport_options,
    get_airport_coordinates,
)
from stopover_selector import (
    get_relevant_stopovers,
    display_stopover_options,
)
from flight_search import (
    RateLimitedSearcher,
    generate_all_combinations,
    generate_date_range,
    search_combination,
    estimate_search_time,
)
from cache import FlightCache
from checkpoint import CheckpointManager
from search_logger import SearchLogger
from output_formatter import (
    print_welcome_banner,
    print_search_warning,
    format_deal_found,
    format_progress,
    format_status_update,
    format_final_summary,
    format_closest_options,
    format_failed_searches,
    save_results_csv,
)


class SearchRunner:
    """Manages the search execution with progress tracking and interruption handling."""

    def __init__(self, logger: Optional[SearchLogger] = None):
        self.all_results: List[Itinerary] = []
        self.over_budget_results: List[Itinerary] = []
        self.best_price = float('inf')
        self.stopped_early = False
        self.completed_count = 0
        self.total_count = 0
        self.failed_searches: List[tuple] = []
        self.logger = logger
        
        # Trap Ctrl+C
        signal.signal(signal.SIGINT, self._handle_interrupt)

    def _handle_interrupt(self, sig, frame):
        """Handle Ctrl+C gracefully."""
        self.stopped_early = True
        print("\n\n⏹️  Stopping early... generating final report\n")

    def run(
        self,
        combinations: List[SearchCombination],
        budget: float,
        passengers: int,
        searcher: RateLimitedSearcher,
        checkpoint: CheckpointManager
    ):
        """
        Execute the search across all combinations.
        
        Args:
            combinations: List of search combinations
            budget: Maximum total budget
            passengers: Number of passengers
            searcher: RateLimitedSearcher instance
            checkpoint: CheckpointManager instance
        """
        self.total_count = len(combinations)
        
        print(f"\nStarting search... ({self.total_count} combinations)")
        print("Press Ctrl+C anytime to stop and see results found so far.\n")

        for i, combo in enumerate(combinations):
            if self.stopped_early:
                break

            self.completed_count = i + 1

            # Progress indicator (overwrites same line)
            sys.stdout.write(format_progress(
                self.completed_count, 
                self.total_count, 
                combo.description
            ))
            sys.stdout.flush()

            # Execute search
            try:
                itinerary = search_combination(combo, searcher, passengers)
                
                if itinerary:
                    if itinerary.total_price <= budget:
                        self.all_results.append(itinerary)
                        self._print_deal(itinerary)
                    else:
                        self.over_budget_results.append(itinerary)
                        
            except Exception as e:
                self.failed_searches.append((
                    combo.legs[0][0] if combo.legs else "?",
                    combo.legs[-1][1] if combo.legs else "?",
                    combo.legs[0][2] if combo.legs else "?",
                    str(e)
                ))

            # Checkpoint every 25 searches
            if self.completed_count % 25 == 0:
                checkpoint.save(
                    list(range(self.completed_count)),
                    self.all_results,
                    self.total_count
                )
                self._print_status_update()

        # Clear the progress line
        sys.stdout.write("\r" + " " * 80 + "\r")
        sys.stdout.flush()

        # Final output
        self._print_final_summary(budget)
        
        # Save CSV if we have results
        if self.all_results:
            filename = save_results_csv(self.all_results)
            print(f"✅ Full results saved to: {filename}")
        
        # Show failed searches if any
        if self.failed_searches:
            print(format_failed_searches(self.failed_searches))
        
        # Show search stats
        stats = searcher.get_stats()
        print(f"\n📊 Search stats: {stats['api_requests']} API calls, "
              f"{stats['cache_hits']} cache hits "
              f"({stats['cache_hit_rate']:.1f}% hit rate)")
        
        # Log search completion
        if self.logger:
            self.logger.log_search_complete(
                stats, 
                len(self.all_results), 
                self.best_price if self.best_price < float('inf') else None
            )

    def _print_deal(self, itinerary: Itinerary):
        """Print deal immediately when found."""
        is_new_best = itinerary.total_price < self.best_price
        self.best_price = min(self.best_price, itinerary.total_price)
        
        # Log deal found
        if self.logger:
            self.logger.log_deal_found(itinerary, is_new_best)
        
        # Clear progress line and print deal
        sys.stdout.write("\r" + " " * 80 + "\r")
        print(format_deal_found(itinerary, is_new_best))

    def _print_status_update(self):
        """Print periodic status every 25 searches."""
        sys.stdout.write("\r" + " " * 80 + "\r")
        print(format_status_update(
            self.completed_count,
            self.total_count,
            self.best_price,
            len(self.all_results)
        ))

    def _print_final_summary(self, budget: float):
        """Print final sorted summary."""
        print(format_final_summary(
            self.all_results,
            self.completed_count,
            self.total_count,
            self.stopped_early,
            budget
        ))
        
        # Show closest over-budget options if no results found
        if not self.all_results and self.over_budget_results:
            print(format_closest_options(self.over_budget_results, budget))


def get_user_input() -> dict:
    """
    Collect all user inputs interactively.
    
    Returns:
        Dictionary of search parameters
    """
    params = {}
    
    # Download airports database if needed
    download_airports_if_needed()
    
    # Origin
    print("Origin city or airport codes: ", end="")
    origin_input = input().strip()
    
    if not origin_input:
        print("Error: Origin is required")
        sys.exit(1)
    
    # Check if it's a city name or codes
    if ',' in origin_input or (len(origin_input) == 3 and origin_input.isalpha()):
        # Direct code(s)
        if ',' in origin_input:
            params['origin_airports'] = [c.strip().upper() for c in origin_input.split(',')]
        else:
            params['origin_airports'] = [origin_input.upper()]
    else:
        # City name - search and display options
        print(f"Searching airports near {origin_input}...")
        
        print("Search radius in miles [50]: ", end="")
        radius_input = input().strip()
        radius = int(radius_input) if radius_input else 50
        
        airports = find_airports_near_city(origin_input, radius)
        
        if not airports:
            print(f"No airports found near '{origin_input}'")
            sys.exit(1)
        
        params['origin_airports'] = display_airport_options(airports)
    
    # Store first origin coordinates for stopover calculation
    first_origin = find_airport_by_code(params['origin_airports'][0])
    if first_origin:
        params['origin_lat'] = first_origin['lat']
        params['origin_lon'] = first_origin['lon']
    
    # Destination
    print("\nDestination city or airport codes: ", end="")
    dest_input = input().strip()
    
    if not dest_input:
        print("Error: Destination is required")
        sys.exit(1)
    
    if ',' in dest_input or (len(dest_input) == 3 and dest_input.isalpha()):
        if ',' in dest_input:
            params['dest_airports'] = [c.strip().upper() for c in dest_input.split(',')]
        else:
            params['dest_airports'] = [dest_input.upper()]
    else:
        print(f"Searching airports near {dest_input}...")
        
        print("Search radius in miles [50]: ", end="")
        radius_input = input().strip()
        radius = int(radius_input) if radius_input else 50
        
        airports = find_airports_near_city(dest_input, radius)
        
        if not airports:
            print(f"No airports found near '{dest_input}'")
            sys.exit(1)
        
        params['dest_airports'] = display_airport_options(airports)
    
    # Store first destination coordinates
    first_dest = find_airport_by_code(params['dest_airports'][0])
    if first_dest:
        params['dest_lat'] = first_dest['lat']
        params['dest_lon'] = first_dest['lon']
    
    # Passengers
    print("\nNumber of passengers [2]: ", end="")
    pax_input = input().strip()
    params['passengers'] = int(pax_input) if pax_input else 2
    
    # Trip type
    print("Trip type - oneway/roundtrip [roundtrip]: ", end="")
    trip_input = input().strip().lower()
    params['is_roundtrip'] = trip_input != 'oneway'
    
    # Departure date
    print("\nDeparture date (YYYY-MM-DD): ", end="")
    dep_date = input().strip()
    
    if not dep_date:
        print("Error: Departure date is required")
        sys.exit(1)
    
    # Validate date format and check if in past
    try:
        dep_datetime = datetime.strptime(dep_date, "%Y-%m-%d")
    except ValueError:
        print("Error: Invalid date format. Use YYYY-MM-DD")
        sys.exit(1)
    
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if dep_datetime < today:
        print(f"Error: Departure date {dep_date} is in the past.")
        print(f"       Did you mean {dep_date.replace(dep_date[:4], str(today.year + 1))}?")
        sys.exit(1)
    
    params['departure_date'] = dep_date
    
    # Departure flexibility
    print("Flexibility days ± [3]: ", end="")
    flex_input = input().strip()
    params['departure_flexibility'] = int(flex_input) if flex_input else 3
    
    # Return date (if roundtrip)
    if params['is_roundtrip']:
        print("\nReturn date (YYYY-MM-DD): ", end="")
        ret_date = input().strip()
        
        if not ret_date:
            print("Error: Return date is required for roundtrip")
            sys.exit(1)
        
        try:
            ret_datetime = datetime.strptime(ret_date, "%Y-%m-%d")
        except ValueError:
            print("Error: Invalid date format. Use YYYY-MM-DD")
            sys.exit(1)
        
        if ret_datetime < today:
            print(f"Error: Return date {ret_date} is in the past.")
            print(f"       Did you mean {ret_date.replace(ret_date[:4], str(today.year + 1))}?")
            sys.exit(1)
        
        if ret_datetime <= dep_datetime:
            print(f"Error: Return date must be after departure date.")
            sys.exit(1)
        
        params['return_date'] = ret_date
        
        print("Return flexibility days ± [3]: ", end="")
        ret_flex_input = input().strip()
        params['return_flexibility'] = int(ret_flex_input) if ret_flex_input else 3
    else:
        params['return_date'] = None
        params['return_flexibility'] = 0
    
    # Stopovers
    print("\nNumber of stopovers (0-3) [0]: ", end="")
    stops_input = input().strip()
    params['num_stopovers'] = int(stops_input) if stops_input else 0
    params['num_stopovers'] = max(0, min(3, params['num_stopovers']))
    
    params['stopover_codes'] = []
    
    if params['num_stopovers'] > 0:
        # Get stopover duration range
        print(f"Min days at each stopover [2]: ", end="")
        min_input = input().strip()
        params['min_stopover_days'] = int(min_input) if min_input else 2
        
        print(f"Max days at each stopover [5]: ", end="")
        max_input = input().strip()
        params['max_stopover_days'] = int(max_input) if max_input else 5
        
        # Get relevant stopovers
        if 'origin_lat' in params and 'dest_lat' in params:
            stopovers = get_relevant_stopovers(
                params['origin_lat'],
                params['origin_lon'],
                params['dest_lat'],
                params['dest_lon'],
                params['num_stopovers']
            )
            
            params['stopover_codes'] = display_stopover_options(
                stopovers,
                params['origin_airports'][0],
                params['dest_airports'][0]
            )
    else:
        params['min_stopover_days'] = 0
        params['max_stopover_days'] = 0
    
    # Budget
    print("\nTotal budget for all flights USD: ", end="")
    budget_input = input().strip()
    
    if not budget_input:
        print("Error: Budget is required")
        sys.exit(1)
    
    try:
        params['budget'] = float(budget_input.replace(',', '').replace('$', ''))
    except ValueError:
        print("Error: Invalid budget amount")
        sys.exit(1)
    
    return params


def parse_args() -> argparse.Namespace:
    """
    Parse command-line arguments.
    
    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description="Flight Finder - Multi-Leg Budget Travel Search",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Simple roundtrip search
  python main.py --from JFK --to CDG --depart 2025-03-15 --return 2025-03-22 --budget 1500

  # Multiple origin airports, one-way
  python main.py --from JFK,EWR,LGA --to LAX --depart 2025-04-01 --oneway --budget 400

  # With stopovers and flexibility
  python main.py --from SFO --to FCO --depart 2025-05-01 --return 2025-05-15 \\
                 --budget 2000 --passengers 2 --flex 5 --stopovers LHR,CDG

  # Full options
  python main.py --from NYC --to Paris --depart 2025-06-01 --return 2025-06-10 \\
                 --budget 3000 --passengers 3 --flex 3 --return-flex 5 \\
                 --stopovers LIS,MAD --stopover-min 2 --stopover-max 4
"""
    )
    
    # Required arguments (when not interactive)
    parser.add_argument(
        "--from", "-f",
        dest="origin",
        help="Origin airport code(s) or city name (comma-separated for multiple, e.g., JFK,EWR,LGA)"
    )
    parser.add_argument(
        "--to", "-t",
        dest="destination",
        help="Destination airport code(s) or city name (comma-separated for multiple)"
    )
    parser.add_argument(
        "--depart", "-d",
        dest="departure_date",
        help="Departure date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--budget", "-b",
        type=float,
        help="Total budget in USD for all passengers"
    )
    
    # Optional arguments
    parser.add_argument(
        "--return", "-r",
        dest="return_date",
        help="Return date (YYYY-MM-DD). Omit for one-way or use --oneway"
    )
    parser.add_argument(
        "--oneway",
        action="store_true",
        help="One-way trip (default is roundtrip if --return is provided)"
    )
    parser.add_argument(
        "--passengers", "-p",
        type=int,
        default=2,
        help="Number of passengers (default: 2)"
    )
    parser.add_argument(
        "--flex",
        type=int,
        default=3,
        help="Departure date flexibility in days +/- (default: 3)"
    )
    parser.add_argument(
        "--return-flex",
        type=int,
        default=3,
        help="Return date flexibility in days +/- (default: 3)"
    )
    parser.add_argument(
        "--stopovers", "-s",
        help="Stopover airport codes, comma-separated (e.g., LHR,CDG,AMS)"
    )
    parser.add_argument(
        "--stopover-min",
        type=int,
        default=2,
        help="Minimum days at each stopover (default: 2)"
    )
    parser.add_argument(
        "--stopover-max",
        type=int,
        default=5,
        help="Maximum days at each stopover (default: 5)"
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="Force interactive mode even if arguments are provided"
    )
    parser.add_argument(
        "--yes", "-y",
        action="store_true",
        help="Skip confirmation prompts (auto-confirm large searches)"
    )
    
    return parser.parse_args()


def get_params_from_args(args: argparse.Namespace) -> dict:
    """
    Convert command-line arguments to search parameters.
    
    Args:
        args: Parsed command-line arguments
        
    Returns:
        Dictionary of search parameters
    """
    params = {}
    
    # Download airports database if needed
    download_airports_if_needed()
    
    # Parse origin airports
    origin_input = args.origin.strip()
    if ',' in origin_input:
        params['origin_airports'] = [c.strip().upper() for c in origin_input.split(',')]
    elif len(origin_input) == 3 and origin_input.isalpha():
        params['origin_airports'] = [origin_input.upper()]
    else:
        # City name - search for airports
        airports = find_airports_near_city(origin_input, 50)
        if not airports:
            print(f"Error: No airports found near '{origin_input}'")
            print("Tip: Use airport codes directly (e.g., JFK,EWR,LGA)")
            sys.exit(1)
        # Take main airport(s) for the city
        params['origin_airports'] = [a['iata'] for a in airports[:3]]
        print(f"Using airports: {', '.join(params['origin_airports'])}")
    
    # Store first origin coordinates for stopover calculation
    first_origin = find_airport_by_code(params['origin_airports'][0])
    if first_origin:
        params['origin_lat'] = first_origin['lat']
        params['origin_lon'] = first_origin['lon']
    
    # Parse destination airports
    dest_input = args.destination.strip()
    if ',' in dest_input:
        params['dest_airports'] = [c.strip().upper() for c in dest_input.split(',')]
    elif len(dest_input) == 3 and dest_input.isalpha():
        params['dest_airports'] = [dest_input.upper()]
    else:
        # City name - search for airports
        airports = find_airports_near_city(dest_input, 50)
        if not airports:
            print(f"Error: No airports found near '{dest_input}'")
            print("Tip: Use airport codes directly (e.g., CDG,ORY)")
            sys.exit(1)
        params['dest_airports'] = [a['iata'] for a in airports[:3]]
        print(f"Using airports: {', '.join(params['dest_airports'])}")
    
    # Store first destination coordinates
    first_dest = find_airport_by_code(params['dest_airports'][0])
    if first_dest:
        params['dest_lat'] = first_dest['lat']
        params['dest_lon'] = first_dest['lon']
    
    # Passengers
    params['passengers'] = args.passengers
    
    # Trip type
    params['is_roundtrip'] = not args.oneway and args.return_date is not None
    
    # Departure date validation
    try:
        dep_datetime = datetime.strptime(args.departure_date, "%Y-%m-%d")
    except ValueError:
        print(f"Error: Invalid departure date format '{args.departure_date}'. Use YYYY-MM-DD")
        sys.exit(1)
    
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if dep_datetime < today:
        print(f"Error: Departure date {args.departure_date} is in the past.")
        sys.exit(1)
    
    params['departure_date'] = args.departure_date
    params['departure_flexibility'] = args.flex
    
    # Return date (if roundtrip)
    if params['is_roundtrip']:
        try:
            ret_datetime = datetime.strptime(args.return_date, "%Y-%m-%d")
        except ValueError:
            print(f"Error: Invalid return date format '{args.return_date}'. Use YYYY-MM-DD")
            sys.exit(1)
        
        if ret_datetime < today:
            print(f"Error: Return date {args.return_date} is in the past.")
            sys.exit(1)
        
        if ret_datetime <= dep_datetime:
            print(f"Error: Return date must be after departure date.")
            sys.exit(1)
        
        params['return_date'] = args.return_date
        params['return_flexibility'] = args.return_flex
    else:
        params['return_date'] = None
        params['return_flexibility'] = 0
    
    # Stopovers
    if args.stopovers:
        params['stopover_codes'] = [s.strip().upper() for s in args.stopovers.split(',')]
        params['num_stopovers'] = len(params['stopover_codes'])
        params['min_stopover_days'] = args.stopover_min
        params['max_stopover_days'] = args.stopover_max
    else:
        params['stopover_codes'] = []
        params['num_stopovers'] = 0
        params['min_stopover_days'] = 0
        params['max_stopover_days'] = 0
    
    # Budget
    params['budget'] = args.budget
    
    return params


def print_command_hint(params: dict):
    """
    Print a command that can be used to repeat this search.
    
    Args:
        params: Search parameters dictionary
    """
    cmd_parts = ["python main.py"]
    cmd_parts.append(f"--from {','.join(params['origin_airports'])}")
    cmd_parts.append(f"--to {','.join(params['dest_airports'])}")
    cmd_parts.append(f"--depart {params['departure_date']}")
    
    if params['is_roundtrip'] and params['return_date']:
        cmd_parts.append(f"--return {params['return_date']}")
    else:
        cmd_parts.append("--oneway")
    
    cmd_parts.append(f"--budget {params['budget']:.0f}")
    cmd_parts.append(f"--passengers {params['passengers']}")
    
    if params['departure_flexibility'] != 3:
        cmd_parts.append(f"--flex {params['departure_flexibility']}")
    
    if params['is_roundtrip'] and params.get('return_flexibility', 3) != 3:
        cmd_parts.append(f"--return-flex {params['return_flexibility']}")
    
    if params['stopover_codes']:
        cmd_parts.append(f"--stopovers {','.join(params['stopover_codes'])}")
        if params['min_stopover_days'] != 2:
            cmd_parts.append(f"--stopover-min {params['min_stopover_days']}")
        if params['max_stopover_days'] != 5:
            cmd_parts.append(f"--stopover-max {params['max_stopover_days']}")
    
    print("\n" + "="*60)
    print("To repeat this search, run:")
    print(f"  {' '.join(cmd_parts)}")
    print("="*60 + "\n")


def main():
    """Main entry point."""
    args = parse_args()
    
    print_welcome_banner()
    
    # Determine if we should use interactive mode
    has_required_args = all([
        args.origin,
        args.destination, 
        args.departure_date,
        args.budget
    ])
    
    use_interactive = args.interactive or not has_required_args
    
    if use_interactive:
        # Check for resume option
        checkpoints = CheckpointManager.list_checkpoints()
        if checkpoints:
            print("Found previous incomplete searches:")
            for i, cp in enumerate(checkpoints[:5], 1):
                print(f"  [{i}] {cp['id']} - {cp['completed']}/{cp['total']} "
                      f"({cp['progress_pct']:.0f}%) - {cp['results_count']} results")
            print("  [N] Start new search")
            
            choice = input("\nResume or start new? [N]: ").strip().upper() or "N"
            
            if choice != "N":
                try:
                    idx = int(choice) - 1
                    if 0 <= idx < len(checkpoints):
                        # Resume logic would go here
                        print("Resume functionality coming soon...")
                        # For now, continue to new search
                except ValueError:
                    pass
        
        # Get user input interactively
        params = get_user_input()
        
        # Show command hint for future use
        print_command_hint(params)
    else:
        # Use command-line arguments
        print("Running with command-line arguments...\n")
        params = get_params_from_args(args)
    
    # Generate date ranges
    departure_dates = generate_date_range(
        params['departure_date'],
        params['departure_flexibility']
    )
    
    return_dates = []
    if params['is_roundtrip'] and params['return_date']:
        return_dates = generate_date_range(
            params['return_date'],
            params['return_flexibility']
        )
    
    # Generate all combinations
    combinations = generate_all_combinations(
        origin_airports=params['origin_airports'],
        dest_airports=params['dest_airports'],
        stopover_codes=params['stopover_codes'],
        departure_dates=departure_dates,
        return_dates=return_dates,
        num_stopovers=params['num_stopovers'],
        min_stopover_days=params['min_stopover_days'],
        max_stopover_days=params['max_stopover_days'],
        is_roundtrip=params['is_roundtrip']
    )
    
    if not combinations:
        print("\n❌ No search combinations generated.")
        if not departure_dates:
            print(f"   All departure dates are in the past. Check your departure date.")
        if params['is_roundtrip'] and not return_dates:
            print(f"   All return dates are in the past. Check your return date.")
        sys.exit(1)
    
    # Warn if large search space
    estimated_time = estimate_search_time(len(combinations))
    print_search_warning(len(combinations), estimated_time)
    
    if len(combinations) > 1000 and not (not use_interactive and args.yes):
        confirm = input("Continue? [y/N]: ").strip().lower()
        if confirm != 'y':
            print("Search cancelled.")
            sys.exit(0)
    
    # Initialize components
    cache = FlightCache()
    
    # Create search logger for this session
    search_logger = SearchLogger()
    search_logger.log_search_params(params)
    
    # Choose adapter based on your needs:
    #
    # Option 1: Fast but less accurate (HTTP requests, ~2-3 seconds per search)
    adapter = FastFlightsAdapter()
    #
    # Option 2: Slower but most accurate (Playwright browser, waits 10s, scrapes "Cheapest" tab)
    # from adapters import PlaywrightCheapestAdapter
    # adapter = PlaywrightCheapestAdapter(wait_time=10.0, headless=True)
    #
    # Option 3: Mock data for testing
    # adapter = MockAdapter()
    
    searcher = RateLimitedSearcher(adapter, cache, logger=search_logger)
    checkpoint = CheckpointManager()
    
    # Run search
    runner = SearchRunner(logger=search_logger)
    runner.run(
        combinations=combinations,
        budget=params['budget'],
        passengers=params['passengers'],
        searcher=searcher,
        checkpoint=checkpoint
    )
    
    # Clean up old checkpoints
    removed = CheckpointManager.cleanup_old(max_age_hours=72)
    if removed > 0:
        print(f"\n🧹 Cleaned up {removed} old checkpoint(s)")
    
    # Print log file location for user reference
    print(f"\n📝 Search log saved to: {search_logger.get_log_filepath()}")


if __name__ == "__main__":
    main()
