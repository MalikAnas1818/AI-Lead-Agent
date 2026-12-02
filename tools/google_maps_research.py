"""
Business research for leads that have NO website.

Uses only what is known about the business:
  1. the columns in the Google Sheet (name, category, phone, address, Google Maps URL,
     rating, review count ...), and
  2. optionally the Google Places API (set GOOGLE_MAPS_API_KEY) to add the Maps category,
     rating, review count, opening hours and editorial summary.

Nothing is scraped from google.com/maps (that is blocked and against Google's terms), and
nothing is invented: empty fields stay empty so the Research Agent says "Not enough information".

The result has exactly the same keys as the profile built by the website scraper.
"""
import requests

import config

PLACES_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ",".join([
    "places.displayName", "places.primaryTypeDisplayName", "places.formattedAddress",
    "places.nationalPhoneNumber", "places.internationalPhoneNumber", "places.websiteUri",
    "places.rating", "places.userRatingCount", "places.googleMapsUri",
    "places.regularOpeningHours.weekdayDescriptions", "places.editorialSummary",
    "places.businessStatus",
])


def _places_lookup(lead):
    """Return the best Places API match as a dict, or None."""
    if not config.GOOGLE_MAPS_API_KEY:
        return None
    query = " ".join(x for x in (lead.get("business_name"), lead.get("address")) if x)
    if not query:
        return None
    try:
        r = requests.post(
            PLACES_URL,
            headers={
                "Content-Type": "application/json",
                "X-Goog-Api-Key": config.GOOGLE_MAPS_API_KEY,
                "X-Goog-FieldMask": FIELD_MASK,
            },
            json={"textQuery": query, "maxResultCount": 1},
            timeout=20,
        )
        if r.status_code != 200:
            return None
        places = r.json().get("places") or []
        return places[0] if places else None
    except (requests.RequestException, ValueError):
        return None


def research_from_maps(lead):
    """
    lead: dict from SheetManager (business_name, category, phone, address, email,
          google_maps_url, rating, reviews ...)
    Returns (business_profile, source_note)
    """
    place = _places_lookup(lead)
    used_api = place is not None
    place = place or {}

    def pick(*vals):
        for v in vals:
            if v not in (None, "", []):
                return v
        return ""

    hours = ""
    if place.get("regularOpeningHours", {}).get("weekdayDescriptions"):
        hours = "; ".join(place["regularOpeningHours"]["weekdayDescriptions"])

    rating = pick(place.get("rating"), lead.get("rating"))
    reviews = pick(place.get("userRatingCount"), lead.get("reviews"))

    profile = {
        "business_name": pick(lead.get("business_name"), (place.get("displayName") or {}).get("text")),
        "business_type": pick(lead.get("category"), (place.get("primaryTypeDisplayName") or {}).get("text")),
        "description": pick((place.get("editorialSummary") or {}).get("text")),
        "services": "",
        "website": "",   # this lead has no website
        "email": lead.get("email", ""),
        "phone": pick(lead.get("phone"), place.get("nationalPhoneNumber"), place.get("internationalPhoneNumber")),
        "whatsapp": None,
        "address": pick(lead.get("address"), place.get("formattedAddress")),
        "instagram": None,
        "linkedin": None,
        "tech_stack": "",
        "pages_scraped": 0,
        "data_source": "Google Maps / business listing information only (no website available)",
    }
    # extra listing facts - only added when we really have them
    extras = {
        "google_maps_url": pick(lead.get("google_maps_url"), place.get("googleMapsUri")),
        "google_rating": rating,
        "google_review_count": reviews,
        "opening_hours": hours,
    }
    profile.update({k: v for k, v in extras.items() if v not in (None, "")})

    note = "Google Places API + sheet data" if used_api else "sheet / Google Maps listing data"
    return profile, note
