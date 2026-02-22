"""
ticket_price_api.py — Live flight ticket price retrieval via Amadeus API.

Uses the Amadeus Flight Offers Search API (industry-standard GDS) to pull
real ticket prices for any airport pair and travel month.

Setup (free, 2 minutes, no credit card):
  1. Register at https://developers.amadeus.com
  2. Create an app → get Client ID and Client Secret
  3. Set environment variables:
       export AMADEUS_CLIENT_ID=your_id
       export AMADEUS_CLIENT_SECRET=your_secret

Falls back to distance-based estimation if API is unavailable.
"""

import os
import time
import requests
from datetime import date

_BASE = os.environ.get("AMADEUS_BASE_URL", "https://test.api.amadeus.com")
_AUTH_URL = f"{_BASE}/v1/security/oauth2/token"
_FLIGHTS_URL = f"{_BASE}/v2/shopping/flight-offers"

_token_cache = {"token": None, "expires": 0}

_price_cache = {}


def _get_token():
    """Get Amadeus OAuth2 access token, cached until expiry."""
    if _token_cache["token"] and time.time() < _token_cache["expires"]:
        return _token_cache["token"]

    client_id = os.environ.get("AMADEUS_CLIENT_ID", "")
    client_secret = os.environ.get("AMADEUS_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        return None

    try:
        resp = requests.post(_AUTH_URL, data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        }, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        _token_cache["token"] = data["access_token"]
        _token_cache["expires"] = time.time() + data.get("expires_in", 1799) - 60
        return _token_cache["token"]
    except Exception as e:
        print(f"[ticket_api] Auth failed: {e}")
        return None


def fetch_live_ticket_price(origin, destination, month):
    """Fetch live ticket prices from Amadeus Flight Offers Search.

    Searches for economy one-way flights on the 15th of the target month.
    If the target month has passed this year, searches next year.

    Parameters
    ----------
    origin, destination : str
        IATA airport codes.
    month : int
        Travel month (1-12).

    Returns
    -------
    dict or None
        {
            "price": float,         # median economy fare (USD)
            "cheapest": float,
            "median": float,
            "expensive": float,
            "num_offers": int,
            "source": "amadeus_live",
            "search_date": str,     # YYYY-MM-DD searched
        }
        Returns None if API unavailable or no results found.
    """
    cache_key = (origin, destination, month)
    if cache_key in _price_cache:
        return _price_cache[cache_key]

    token = _get_token()
    if token is None:
        return None

    today = date.today()
    year = today.year
    if month < today.month or (month == today.month and today.day > 15):
        year += 1

    depart_date = f"{year}-{month:02d}-15"

    try:
        resp = requests.get(
            _FLIGHTS_URL,
            headers={"Authorization": f"Bearer {token}"},
            params={
                "originLocationCode": origin,
                "destinationLocationCode": destination,
                "departureDate": depart_date,
                "adults": 1,
                "max": 10,
                "currencyCode": "USD",
                "travelClass": "ECONOMY",
                "nonStop": "false",
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        offers = data.get("data", [])
        if not offers:
            print(f"[ticket_api] No offers for {origin}→{destination} on {depart_date}")
            return None

        prices = sorted(float(o["price"]["total"]) for o in offers)
        median_idx = len(prices) // 2

        result = {
            "price": prices[median_idx],
            "cheapest": prices[0],
            "median": prices[median_idx],
            "expensive": prices[-1],
            "num_offers": len(prices),
            "source": "amadeus_live",
            "search_date": depart_date,
        }

        _price_cache[cache_key] = result
        print(f"[ticket_api] {origin}→{destination} {depart_date}: "
              f"${prices[0]:.0f}-${prices[-1]:.0f} ({len(prices)} offers)")
        return result

    except requests.exceptions.HTTPError as e:
        print(f"[ticket_api] HTTP error: {e}")
        return None
    except Exception as e:
        print(f"[ticket_api] Error: {e}")
        return None


def is_api_configured():
    """Check if Amadeus credentials are available."""
    return bool(os.environ.get("AMADEUS_CLIENT_ID"))

