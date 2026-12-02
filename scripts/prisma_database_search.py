#!/usr/bin/env python3
"""
PRISMA 2020 Bibliographic API Search & Export Script (DT-ICPS Unauthorized Access)
Uses ONLY Python 3 standard library (no pip install required).

Sources:
  1. OpenAlex API (free, no key required; indexes IEEE, Elsevier, ACM, Springer, etc.)
  2. Optional: Elsevier Scopus API (set environment variable SCOPUS_API_KEY)
  3. Optional: IEEE Xplore API (set environment variable IEEE_API_KEY)

Outputs:
  - prisma_2020_records.csv      (deduplicated bibliographic records)
  - prisma_2020_search_log.json  (exact query strings, timestamps, hit counts, dedup counts)
"""

import csv
import datetime
import json
import os
import time
import urllib.parse
import urllib.request

YEAR_START = 2019
YEAR_END = 2026
MAX_PER_SOURCE = 200  # Increase if you want deeper pagination

BOOLEAN_QUERY = (
    '("digital twin" OR "cyber-physical twin") AND '
    '("unauthorized access" OR "access control" OR authentication OR credential OR '
    'intrusion OR "privilege escalation" OR "insider threat") AND '
    '(ICS OR SCADA OR "industrial control system" OR "cyber-physical system" OR '
    '"operational technology" OR "Industry 4.0" OR IIoT)'
)

HEADERS = {"User-Agent": "DT-ICPS-PRISMA-Search/1.0 (mailto:researcher@example.edu)"}


def http_get_json(url, extra_headers=None):
    hdrs = dict(HEADERS)
    if extra_headers:
        hdrs.update(extra_headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def search_openalex():
    print("[1/3] Querying OpenAlex API (2019-2026, English)...")
    records = []
    total_hits = 0
    page = 1
    per_page = 50
    while len(records) < MAX_PER_SOURCE:
        params = urllib.parse.urlencode({
            "search": BOOLEAN_QUERY,
            "filter": f"publication_year:{YEAR_START}-{YEAR_END},language:en",
            "per-page": per_page,
            "page": page,
        })
        url = f"https://api.openalex.org/works?{params}"
        data = http_get_json(url)
        if page == 1:
            total_hits = data.get("meta", {}).get("count", 0)
            print(f"      OpenAlex total hits: {total_hits}")
        results = data.get("results", [])
        if not results:
            break
        for w in results:
            authors = "; ".join(
                a.get("author", {}).get("display_name", "")
                for a in w.get("authorships", [])
                if a.get("author", {}).get("display_name")
            )
            venue = (w.get("primary_location") or {}).get("source") or {}
            records.append({
                "Source_DB": "OpenAlex",
                "Title": (w.get("title") or "").strip(),
                "Authors": authors,
                "Year": w.get("publication_year", ""),
                "Venue": venue.get("display_name", ""),
                "DOI": (w.get("doi") or "").replace("https://doi.org/", "").strip(),
                "URL": w.get("doi") or w.get("id") or "",
            })
        if len(results) < per_page:
            break
        page += 1
        time.sleep(0.3)
    return total_hits, records[:MAX_PER_SOURCE]


def search_scopus(api_key):
    print("[2/3] Querying Elsevier Scopus API...")
    scopus_q = f"TITLE-ABS-KEY({BOOLEAN_QUERY}) AND PUBYEAR > {YEAR_START - 1} AND PUBYEAR < {YEAR_END + 1} AND LANGUAGE(english)"
    records = []
    total_hits = 0
    start = 0
    count = 25
    while len(records) < MAX_PER_SOURCE:
        params = urllib.parse.urlencode({"query": scopus_q, "start": start, "count": count})
        url = f"https://api.elsevier.com/content/search/scopus?{params}"
        data = http_get_json(url, extra_headers={"X-ELS-APIKey": api_key, "Accept": "application/json"})
        sr = data.get("search-results", {})
        if start == 0:
            total_hits = int(sr.get("opensearch:totalResults", 0))
            print(f"      Scopus total hits: {total_hits}")
        entries = sr.get("entry", [])
        if not entries or (len(entries) == 1 and "error" in entries[0]):
            break
        for e in entries:
            doi = (e.get("prism:doi") or "").strip()
            records.append({
                "Source_DB": "Scopus",
                "Title": (e.get("dc:title") or "").strip(),
                "Authors": (e.get("dc:creator") or "").strip(),
                "Year": (e.get("prism:coverDate") or "")[:4],
                "Venue": (e.get("prism:publicationName") or "").strip(),
                "DOI": doi,
                "URL": f"https://doi.org/{doi}" if doi else (e.get("prism:url") or ""),
            })
        start += count
        if start >= total_hits:
            break
        time.sleep(0.4)
    return total_hits, records[:MAX_PER_SOURCE]


def search_ieee(api_key):
    print("[3/3] Querying IEEE Xplore API...")
    records = []
    total_hits = 0
    start_rec = 1
    max_rec = 50
    while len(records) < MAX_PER_SOURCE:
        params = urllib.parse.urlencode({
            "apikey": api_key,
            "querytext": BOOLEAN_QUERY,
            "start_year": YEAR_START,
            "end_year": YEAR_END,
            "max_records": max_rec,
            "start_record": start_rec,
        })
        url = f"https://ieeexploreapi.ieee.org/api/v1/search/articles?{params}"
        data = http_get_json(url)
        if start_rec == 1:
            total_hits = int(data.get("total_records", 0))
            print(f"      IEEE Xplore total hits: {total_hits}")
        articles = data.get("articles", [])
        if not articles:
            break
        for a in articles:
            doi = (a.get("doi") or "").strip()
            authors = "; ".join(
                au.get("full_name", "")
                for au in (a.get("authors") or {}).get("authors", [])
            )
            records.append({
                "Source_DB": "IEEE Xplore",
                "Title": (a.get("title") or "").strip(),
                "Authors": authors,
                "Year": a.get("publication_year", ""),
                "Venue": (a.get("publication_title") or "").strip(),
                "DOI": doi,
                "URL": f"https://doi.org/{doi}" if doi else (a.get("html_url") or ""),
            })
        start_rec += max_rec
        if start_rec > total_hits:
            break
        time.sleep(0.4)
    return total_hits, records[:MAX_PER_SOURCE]


def deduplicate(records):
    seen_dois = set()
    seen_titles = set()
    unique = []
    dups = 0
    for r in records:
        doi_key = r["DOI"].lower().strip()
        title_key = "".join(ch for ch in r["Title"].lower() if ch.isalnum())
        if (doi_key and doi_key in seen_dois) or (title_key and title_key in seen_titles):
            dups += 1
            continue
        if doi_key:
            seen_dois.add(doi_key)
        if title_key:
            seen_titles.add(title_key)
        unique.append(r)
    return unique, dups


def main():
    log = {
        "run_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "date_range": f"{YEAR_START}-{YEAR_END}",
        "boolean_query": BOOLEAN_QUERY,
        "databases": {},
    }
    all_records = []

    oa_hits, oa_recs = search_openalex()
    log["databases"]["OpenAlex"] = {"total_hits": oa_hits, "exported": len(oa_recs)}
    all_records.extend(oa_recs)

    scopus_key = os.environ.get("SCOPUS_API_KEY", "").strip()
    if scopus_key:
        sc_hits, sc_recs = search_scopus(scopus_key)
        log["databases"]["Scopus"] = {"total_hits": sc_hits, "exported": len(sc_recs)}
        all_records.extend(sc_recs)
    else:
        print("[2/3] Skipping Scopus (set SCOPUS_API_KEY env var to enable).")

    ieee_key = os.environ.get("IEEE_API_KEY", "").strip()
    if ieee_key:
        ie_hits, ie_recs = search_ieee(ieee_key)
        log["databases"]["IEEE Xplore"] = {"total_hits": ie_hits, "exported": len(ie_recs)}
        all_records.extend(ie_recs)
    else:
        print("[3/3] Skipping IEEE Xplore (set IEEE_API_KEY env var to enable).")

    unique, dups = deduplicate(all_records)
    log["total_exported_raw"] = len(all_records)
    log["duplicates_removed"] = dups
    log["unique_records_for_screening"] = len(unique)

    with open("prisma_2020_records.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Source_DB", "Title", "Authors", "Year", "Venue", "DOI", "URL"])
        writer.writeheader()
        writer.writerows(unique)

    with open("prisma_2020_search_log.json", "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)

    print("\nDone!")
    print(f"  Raw exported:      {len(all_records)}")
    print(f"  Duplicates removed:{dups}")
    print(f"  Unique records:    {len(unique)}")
    print("  Saved: prisma_2020_records.csv & prisma_2020_search_log.json")


if __name__ == "__main__":
    main()