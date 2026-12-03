import json
import logging
import os
import threading
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


logger = logging.getLogger(__name__)
SERPAPI_CONNECT_TIMEOUT = float(os.getenv("SERPAPI_CONNECT_TIMEOUT", "5"))
SERPAPI_READ_TIMEOUT = float(os.getenv("SERPAPI_READ_TIMEOUT", "60"))
SERPAPI_CACHE_PATH = Path(os.getenv("SERPAPI_CACHE_PATH", Path(__file__).with_name("serpapi_cache.json")))
_session = requests.Session()
_retry = Retry(
    total=3,
    connect=3,
    read=3,
    status=3,
    other=0,
    backoff_factor=2,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"],
    raise_on_status=False,
)
_session.mount("https://", HTTPAdapter(max_retries=_retry))
_request_lock = threading.Lock()
_last_request_at = 0.0


class ProviderError(RuntimeError):
    pass


def _query(filters: dict) -> str:
    parts = list(filters.get("job_titles") or [])
    parts.extend(filters.get("skills") or [])
    parts.extend(filters.get("keywords") or [])
    parts.extend(filters.get("industries") or [])
    if filters.get("experience_level"):
        parts.append(filters["experience_level"])
    remote_preference = filters.get("remote_preference", "any")
    if remote_preference != "any":
        parts.append(remote_preference)
    if filters.get("employment_types"):
        parts.extend(filters["employment_types"])
    return " ".join(dict.fromkeys(part.strip() for part in parts if part.strip())) or "jobs"


def _cache_key(query: str, location: str) -> str:
    return f"{query.casefold()}|{location.casefold()}"


def _read_cache(key: str) -> list[dict]:
    try:
        cache = json.loads(SERPAPI_CACHE_PATH.read_text(encoding="utf-8"))
        result = cache.get(key, [])
        return result if isinstance(result, list) else []
    except (OSError, ValueError):
        return []


def _write_cache(key: str, jobs: list[dict]) -> None:
    try:
        try:
            cache = json.loads(SERPAPI_CACHE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}
        cache[key] = jobs
        SERPAPI_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        SERPAPI_CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")
    except OSError as exc:
        logger.warning("Could not save SerpApi cache: %s", exc)


def _request(params: dict, query: str) -> dict | None:
    global _last_request_at
    try:
        # Keep provider traffic bounded even if callers run searches concurrently.
        with _request_lock:
            delay = 0.5 - (time.monotonic() - _last_request_at)
            if delay > 0:
                time.sleep(delay)
            response = _session.get(
                "https://serpapi.com/search.json",
                params=params,
                timeout=(SERPAPI_CONNECT_TIMEOUT, SERPAPI_READ_TIMEOUT),
            )
            _last_request_at = time.monotonic()
        response.raise_for_status()
        return response.json()
    except (requests.Timeout, requests.ConnectionError) as exc:
        logger.warning("SerpApi request failed for query %r: %s", query, exc)
        return None
    except requests.RequestException as exc:
        # Avoid logging the URL/params because they contain the API key.
        logger.warning("SerpApi request failed for query %r: %s", query, exc)
        return None


def search_jobs(filters: dict) -> list[dict]:
    api_key = os.getenv("SERPAPI_API_KEY") or os.getenv("SERPAPI_KEY")
    if not api_key:
        raise ProviderError("SERPAPI_API_KEY is not configured")
    locations = filters.get("locations") or [""]
    found = []
    query = _query(filters)
    for location in locations[:3]:
        cache_key = _cache_key(query, location)
        params = {
            "engine": "google_jobs",
            "q": query,
            "api_key": api_key,
            "hl": "en",
        }
        if location:
            params["location"] = location
        posted = filters.get("date_posted", "week")
        if posted != "any":
            params["chips"] = f"date_posted:{'today' if posted == 'day' else posted}"
        payload = _request(params, query)
        if payload is None:
            found.extend(_read_cache(cache_key))
            continue
        if payload.get("error"):
            # SerpApi includes a useful explanation in this field. Log only that
            # response text and the query; never include params or the request URL
            # because they contain the API key.
            logger.warning("SerpApi returned an error for query %r: %s", query, payload["error"])
            found.extend(_read_cache(cache_key))
            continue
        location_jobs = []
        for item in payload.get("jobs_results", []):
            apply_options = item.get("apply_options") or []
            apply_link = next((option.get("link") for option in apply_options if option.get("link")), "")
            source_url = item.get("share_link") or apply_link
            if not apply_link:
                apply_link = source_url
            if not item.get("title") or not apply_link:
                continue
            detected = item.get("detected_extensions") or {}
            location_jobs.append({
                "job_title": item.get("title", ""),
                "company": item.get("company_name", ""),
                "location": item.get("location", location),
                "description": item.get("description", ""),
                "apply_link": apply_link,
                "source": item.get("via", "Google Jobs (SerpApi)"),
                "source_url": source_url,
                "posted_at": detected.get("posted_at", ""),
                "industry": "",
                "company_type": "",
            })
        _write_cache(cache_key, location_jobs)
        found.extend(location_jobs)
    return found
