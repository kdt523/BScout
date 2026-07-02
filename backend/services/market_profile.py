"""
B Scout — Market Profile Service
Resolves location → country/language/currency/coords.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import httpx

from core.logging import get_logger

logger = get_logger("market_profile")

# ---------------------------------------------------------------------------
# Lookup tables
# ---------------------------------------------------------------------------
COUNTRY_ALIASES: dict[str, str] = {
    "philippines": "PH", "phil": "PH", "phl": "PH",
    "united states": "US", "usa": "US", "united states of america": "US",
    "united kingdom": "GB", "uk": "GB", "great britain": "GB",
    "japan": "JP", "jpn": "JP",
    "australia": "AU", "aus": "AU",
    "canada": "CA", "can": "CA",
    "germany": "DE", "deu": "DE", "deutschland": "DE",
    "france": "FR", "fra": "FR",
    "singapore": "SG", "sgp": "SG",
    "uae": "AE", "united arab emirates": "AE",
    "indonesia": "ID", "idn": "ID",
    "thailand": "TH", "tha": "TH",
    "malaysia": "MY", "mys": "MY",
    "vietnam": "VN", "viet nam": "VN",
    "india": "IN", "ind": "IN",
    "china": "CN", "chn": "CN", "prc": "CN",
    "south korea": "KR", "korea": "KR",
    "brazil": "BR", "bra": "BR",
    "mexico": "MX", "mex": "MX",
    "nigeria": "NG", "nga": "NG",
    "south africa": "ZA", "rsa": "ZA",
    "kenya": "KE", "ken": "KE",
    "egypt": "EG", "egy": "EG",
    "turkey": "TR", "tur": "TR",
    "colombia": "CO", "col": "CO",
    "spain": "ES", "esp": "ES",
    "italy": "IT", "ita": "IT",
    "netherlands": "NL", "nld": "NL", "holland": "NL",
    "sweden": "SE", "swe": "SE",
    "norway": "NO", "nor": "NO",
    "new zealand": "NZ", "nzl": "NZ",
    "switzerland": "CH", "che": "CH",
    "hong kong": "HK", "hkg": "HK",
    "taiwan": "TW", "twn": "TW",
    "argentina": "AR", "arg": "AR",
    "chile": "CL", "chl": "CL",
    "peru": "PE", "per": "PE",
}

CITY_COUNTRY_HINTS: dict[str, str] = {
    "naga": "PH", "manila": "PH", "cebu": "PH", "davao": "PH", "quezon": "PH",
    "new york": "US", "los angeles": "US", "chicago": "US", "houston": "US",
    "london": "GB", "manchester": "GB", "birmingham": "GB",
    "tokyo": "JP", "osaka": "JP", "kyoto": "JP", "yokohama": "JP",
    "sydney": "AU", "melbourne": "AU", "brisbane": "AU",
    "toronto": "CA", "vancouver": "CA", "montreal": "CA",
    "berlin": "DE", "munich": "DE", "frankfurt": "DE", "hamburg": "DE",
    "paris": "FR", "lyon": "FR", "marseille": "FR",
    "singapore": "SG",
    "dubai": "AE", "abu dhabi": "AE",
    "jakarta": "ID", "bali": "ID", "surabaya": "ID",
    "bangkok": "TH", "phuket": "TH", "chiang mai": "TH",
    "kuala lumpur": "MY", "kl": "MY",
    "ho chi minh": "VN", "hanoi": "VN",
    "mumbai": "IN", "delhi": "IN", "bangalore": "IN", "hyderabad": "IN",
    "beijing": "CN", "shanghai": "CN", "shenzhen": "CN",
    "seoul": "KR", "busan": "KR",
    "são paulo": "BR", "rio de janeiro": "BR",
    "mexico city": "MX",
    "nairobi": "KE",
    "lagos": "NG",
    "cairo": "EG",
    "istanbul": "TR",
}

COUNTRY_DEFAULT_LANGUAGE: dict[str, str] = {
    "PH": "en", "US": "en", "GB": "en", "AU": "en", "CA": "en", "NZ": "en",
    "SG": "en", "NG": "en", "KE": "en", "ZA": "en", "GH": "en",
    "JP": "ja", "CN": "zh", "KR": "ko", "TW": "zh",
    "DE": "de", "AT": "de", "CH": "de",
    "FR": "fr", "BE": "fr",
    "ES": "es", "MX": "es", "AR": "es", "CO": "es", "CL": "es", "PE": "es",
    "PT": "pt", "BR": "pt",
    "IT": "it", "NL": "nl", "SE": "sv", "NO": "nb", "FI": "fi", "DA": "da",
    "IN": "hi", "PK": "ur", "BD": "bn",
    "TH": "th", "VN": "vi", "ID": "id", "MY": "ms",
    "AE": "ar", "SA": "ar", "EG": "ar", "TR": "tr",
}

LANGUAGE_NAMES: dict[str, str] = {
    "en": "English", "ja": "Japanese", "zh": "Chinese", "ko": "Korean",
    "de": "German", "fr": "French", "es": "Spanish", "pt": "Portuguese",
    "it": "Italian", "nl": "Dutch", "sv": "Swedish", "no": "Norwegian",
    "fi": "Finnish", "da": "Danish", "ar": "Arabic", "hi": "Hindi",
    "ur": "Urdu", "bn": "Bengali", "th": "Thai", "vi": "Vietnamese",
    "id": "Indonesian", "ms": "Malay", "tr": "Turkish",
}

USD_TO_LOCAL_APPROX: dict[str, float] = {
    "PHP": 57.5, "USD": 1.0, "GBP": 0.79, "EUR": 0.92, "JPY": 149.5,
    "AUD": 1.52, "CAD": 1.36, "SGD": 1.33, "HKD": 7.82, "TWD": 31.5,
    "KRW": 1320.0, "CNY": 7.24, "INR": 83.5, "IDR": 15_500.0, "THB": 35.2,
    "MYR": 4.65, "VND": 24_500.0, "BRL": 5.05, "MXN": 17.2, "ARS": 850.0,
    "TRY": 32.5, "NGN": 1580.0, "KES": 128.0, "EGP": 30.9, "ZAR": 18.7,
    "AED": 3.67, "SAR": 3.75, "NOK": 10.8, "SEK": 10.5, "CHF": 0.90,
    "NZD": 1.63, "DKK": 6.88,
}

CURRENCY_SYMBOL_OVERRIDES: dict[str, str] = {
    "PHP": "₱", "USD": "$", "GBP": "£", "EUR": "€", "JPY": "¥",
    "AUD": "A$", "CAD": "C$", "SGD": "S$", "HKD": "HK$", "KRW": "₩",
    "CNY": "¥", "INR": "₹", "IDR": "Rp", "THB": "฿", "MYR": "RM",
    "VND": "₫", "BRL": "R$", "MXN": "MX$", "AED": "د.إ", "SAR": "﷼",
    "TRY": "₺", "NGN": "₦", "KES": "KSh", "EGP": "£", "ZAR": "R",
    "NOK": "kr", "SEK": "kr", "CHF": "CHF", "NZD": "NZ$",
}

GLOBAL_CITY_COORDS: dict[str, tuple[float, float]] = {
    "manila": (14.5995, 120.9842), "naga": (13.6218, 123.1945),
    "cebu": (10.3157, 123.8854), "davao": (7.1907, 125.4553),
    "new york": (40.7128, -74.0060), "los angeles": (34.0522, -118.2437),
    "chicago": (41.8781, -87.6298), "houston": (29.7604, -95.3698),
    "london": (51.5074, -0.1278), "manchester": (53.4808, -2.2426),
    "tokyo": (35.6762, 139.6503), "osaka": (34.6937, 135.5023),
    "sydney": (-33.8688, 151.2093), "melbourne": (-37.8136, 144.9631),
    "toronto": (43.6532, -79.3832), "vancouver": (49.2827, -123.1207),
    "berlin": (52.5200, 13.4050), "munich": (48.1351, 11.5820),
    "paris": (48.8566, 2.3522), "madrid": (40.4168, -3.7038),
    "singapore": (1.3521, 103.8198), "dubai": (25.2048, 55.2708),
    "jakarta": (-6.2088, 106.8456), "bangkok": (13.7563, 100.5018),
    "kuala lumpur": (3.1390, 101.6869), "ho chi minh": (10.8231, 106.6297),
    "mumbai": (19.0760, 72.8777), "delhi": (28.7041, 77.1025),
    "beijing": (39.9042, 116.4074), "shanghai": (31.2304, 121.4737),
    "seoul": (37.5665, 126.9780), "busan": (35.1796, 129.0756),
    "nairobi": (-1.2921, 36.8219), "lagos": (6.5244, 3.3792),
    "cairo": (30.0444, 31.2357), "istanbul": (41.0082, 28.9784),
    "são paulo": (-23.5505, -46.6333), "rio de janeiro": (-22.9068, -43.1729),
    "mexico city": (19.4326, -99.1332), "buenos aires": (-34.6037, -58.3816),
}

COUNTRY_NAMES: dict[str, str] = {
    "PH": "Philippines", "US": "United States", "GB": "United Kingdom",
    "AU": "Australia", "CA": "Canada", "JP": "Japan", "DE": "Germany",
    "FR": "France", "SG": "Singapore", "AE": "United Arab Emirates",
    "ID": "Indonesia", "TH": "Thailand", "MY": "Malaysia", "VN": "Vietnam",
    "IN": "India", "CN": "China", "KR": "South Korea", "BR": "Brazil",
    "MX": "Mexico", "NG": "Nigeria", "ZA": "South Africa", "KE": "Kenya",
    "EG": "Egypt", "TR": "Turkey", "NZ": "New Zealand", "CH": "Switzerland",
    "HK": "Hong Kong", "TW": "Taiwan", "ES": "Spain", "IT": "Italy",
    "NL": "Netherlands", "SE": "Sweden", "NO": "Norway", "AR": "Argentina",
    "CL": "Chile", "PE": "Peru", "CO": "Colombia",
}

COUNTRY_CURRENCIES: dict[str, str] = {
    "PH": "PHP", "US": "USD", "GB": "GBP", "AU": "AUD", "CA": "CAD",
    "JP": "JPY", "DE": "EUR", "FR": "EUR", "ES": "EUR", "IT": "EUR",
    "NL": "EUR", "SG": "SGD", "AE": "AED", "ID": "IDR", "TH": "THB",
    "MY": "MYR", "VN": "VND", "IN": "INR", "CN": "CNY", "KR": "KRW",
    "BR": "BRL", "MX": "MXN", "NG": "NGN", "ZA": "ZAR", "KE": "KES",
    "EG": "EGP", "TR": "TRY", "NZ": "NZD", "CH": "CHF", "HK": "HKD",
    "TW": "TWD", "NO": "NOK", "SE": "SEK", "AR": "ARS", "CL": "CLP",
    "PE": "PEN", "CO": "COP",
}


@dataclass
class MarketProfile:
    input_location: str
    city_label: str
    country_code: str
    country_name: str
    locale_code: str
    language_code: str
    language_name: str
    currency_code: str
    currency_symbol: str
    usd_to_local_rate: float
    lat: float | None = None
    lng: float | None = None
    source: str = "lookup"

    def to_dict(self) -> dict:
        return {
            "input_location": self.input_location,
            "city_label": self.city_label,
            "country_code": self.country_code,
            "country_name": self.country_name,
            "locale_code": self.locale_code,
            "language_code": self.language_code,
            "language_name": self.language_name,
            "currency_code": self.currency_code,
            "currency_symbol": self.currency_symbol,
            "usd_to_local_rate": self.usd_to_local_rate,
            "lat": self.lat,
            "lng": self.lng,
            "source": self.source,
        }


def _resolve_country_from_text(location: str) -> str | None:
    loc = location.lower().strip()
    # Check aliases
    for alias, code in COUNTRY_ALIASES.items():
        if alias in loc:
            return code
    # Check city hints
    for city, code in CITY_COUNTRY_HINTS.items():
        if city in loc:
            return code
    return None


def _city_label_from_location(location: str) -> str:
    """Extract the primary city name from a location string."""
    parts = [p.strip() for p in location.split(",")]
    return parts[0].title() if parts else location.title()


async def _nominatim_geocode(location: str) -> dict | None:
    """Geocode a location string using Nominatim."""
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": location, "format": "jsonv2", "limit": 1, "addressdetails": 1},
                headers={"User-Agent": "BScout/2.0"},
            )
            resp.raise_for_status()
            data = resp.json()
            if data:
                return data[0]
    except Exception as exc:
        logger.warning("nominatim_failed", error=str(exc)[:100])
    return None


async def build_market_profile(
    location: str,
    user_locale: str | None = None,
    user_country: str | None = None,
) -> MarketProfile:
    """
    Build a MarketProfile from a location string.
    1. Local lookup table
    2. Nominatim geocoding
    3. Country/language/currency resolution
    """
    city_label = _city_label_from_location(location)
    city_lower = city_label.lower()

    # --- Try local coords lookup ---
    lat, lng = None, None
    for city_key, coords in GLOBAL_CITY_COORDS.items():
        if city_key in city_lower or city_lower in city_key:
            lat, lng = coords
            break

    # --- Resolve country code ---
    country_code = user_country or _resolve_country_from_text(location) or "US"

    # --- Try Nominatim if no coords yet ---
    source = "lookup"
    if lat is None:
        geo = await _nominatim_geocode(location)
        if geo:
            lat = float(geo.get("lat", 0))
            lng = float(geo.get("lon", 0))
            source = "nominatim"
            addr = geo.get("address", {})
            if not user_country:
                gc = addr.get("country_code", "").upper()
                if gc:
                    country_code = gc

    # --- Language ---
    language_code = "en"
    if user_locale and "_" in user_locale:
        language_code = user_locale.split("_")[0].lower()
    else:
        language_code = COUNTRY_DEFAULT_LANGUAGE.get(country_code, "en")

    language_name = LANGUAGE_NAMES.get(language_code, "English")

    # --- Currency ---
    currency_code = COUNTRY_CURRENCIES.get(country_code, "USD")
    currency_symbol = CURRENCY_SYMBOL_OVERRIDES.get(currency_code, "$")
    usd_rate = USD_TO_LOCAL_APPROX.get(currency_code, 1.0)

    # --- Country name ---
    country_name = COUNTRY_NAMES.get(country_code, country_code)

    locale_code = f"{language_code}_{country_code}"

    profile = MarketProfile(
        input_location=location,
        city_label=city_label,
        country_code=country_code,
        country_name=country_name,
        locale_code=locale_code,
        language_code=language_code,
        language_name=language_name,
        currency_code=currency_code,
        currency_symbol=currency_symbol,
        usd_to_local_rate=usd_rate,
        lat=lat,
        lng=lng,
        source=source,
    )

    logger.info(
        "market_profile_built",
        city=city_label,
        country=country_code,
        currency=currency_code,
        lat=lat,
        lng=lng,
        source=source,
    )
    return profile


def usd_to_local(amount_usd: float, profile: MarketProfile) -> int:
    """Convert USD amount to local currency."""
    return int(amount_usd * profile.usd_to_local_rate)


def localize_amount(amount: float, profile: MarketProfile) -> str:
    """Format amount with local currency symbol."""
    sym = profile.currency_symbol
    if amount >= 1_000_000:
        return f"{sym}{amount / 1_000_000:.2f}M"
    elif amount >= 1_000:
        return f"{sym}{amount / 1_000:.1f}K"
    return f"{sym}{amount:,.0f}"
