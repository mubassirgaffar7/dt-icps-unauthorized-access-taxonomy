#!/usr/bin/env python3
"""
Script 3 of 3: Title/Abstract-Scoped Multi-Source Bibliographic Search
(OpenAlex + Crossref + arXiv APIs)
Uses ONLY Python 3 standard library (no pip install required).

Runs a precision title/abstract-scoped search (2019-2026, English) across three
independent open scholarly APIs to produce a clean, deduplicated multi-source
PRISMA record log.

Outputs:
  - multisource_prisma_records.csv
  - multisource_prisma_log.json
"""

import csv
import datetime
import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

HEADERS = {"User-Agent": "DT-ICPS-MultiSource-PRISMA/1.0 (mailto:researcher@example.edu)"}
YEAR_START = 2019
YEAR_END = 2026

TA_QUERY = (
    '("digital twin" OR "cyber-physical twin") AND '
    '("unauthorized access" OR "access control" OR authentication OR credential OR intrusion OR "privilege escalation" OR "insider threat") AND '
    '(ICS OR SCADA OR "industrial control" OR "cyber-physical" OR "operational technology" OR IIoT)'
)


def get_text(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def search_openalex_ta():
    print("[1/3] Querying OpenAlex (title_and_abstract.search, 2019-2026, English)...")
    params = urllib.parse.urlencode({
        "filter": f"title_and_abstract.search:{TA_QUERY},publication_year:{YEAR_START}-{YEAR_END},language:en",
        "per-page": 100,
        "page": 1,
    })
    data = json.loads(get_text(f"https://api.openalex.org/works?{params}"))
    total = data.get("meta", {}).get("count", 0)
    recs = []
    for w in data.get("results", []):
        venue = ((w.get("primary_location") or {}).get("source") or {}).get("display_name", "")
        recs.append({
            "Source_DB": "OpenAlex (Title/Abstract)",
            "Title": (w.get("title") or "").strip(),
            "Year": w.get("publication_year", ""),
            "Venue": venue,
            "DOI": (w.get("doi") or "").replace("https://doi.org/", "").strip(),
            "URL": w.get("doi") or w.get("id") or "",
        })
    print(f"      OpenAlex Title/Abstract total hits: {total}, exported: {len(recs)}")
    return total, recs


def search_crossref():
    print("[2/3] Querying Crossref API (2019-2026)...")
    params = urllib.parse.urlencode({
        "query.title": "digital twin security unauthorized access industrial control",
        "filter": f"from-pub-date:{YEAR_START}-01-01,until-pub-date:{YEAR_END}-12-31",
        "rows": 50,
    })
    data = json.loads(get_text(f"https://api.crossref.org/works?{params}")).get("message", {})
    total = data.get("total-results", 0)
    recs = []
    for item in data.get("items", []):
        yr = ""
        for k in ("published-print", "published-online", "issued"):
            dp = (item.get(k) or {}).get("date-parts", [[]])
            if dp and dp[0]:
                yr = dp[0][0]
                break
        doi = (item.get("DOI") or "").strip()
        recs.append({
            "Source_DB": "Crossref",
            "Title": ((item.get("title") or [""])[0]).strip(),
            "Year": yr,
            "Venue": ((item.get("container-title") or [""])[0]).strip(),
            "DOI": doi,
            "URL": f"https://doi.org/{doi}" if doi else "",
        })
    print(f"      Crossref total hits: {total}, exported: {len(recs)}")
    return total, recs


def search_arxiv():
    print("[3/3] Querying arXiv API (title/abstract, 2019-2026)...")
    q = 'all:"digital twin" AND (all:"unauthorized access" OR all:"access control" OR all:authentication OR all:intrusion) AND (all:ICS OR all:SCADA OR all:"cyber-physical" OR all:IIoT)'
    params = urllib.parse.urlencode({"search_query": q, "start": 0, "max_results": 50})
    xml_text = get_text(f"https://export.arxiv.org/api/query?{params}")
    root = ET.fromstring(xml_text)
    ns = {"a": "http://www.w3.org/2005/Atom", "o": "http://a9.com/-/spec/opensearch/1.1/"}
    total_el = root.find("o:totalResults", ns)
    total = int(total_el.text) if total_el is not None and total_el.text else 0
    recs = []
    for entry in root.findall("a:entry", ns):
        pub = (entry.findtext("a:published", "", ns) or "")[:4]
        if pub.isdigit() and not (YEAR_START <= int(pub) <= YEAR_END):
            continue
        title = " ".join((entry.findtext("a:title", "", ns) or "").split())
        aid = (entry.findtext("a:id", "", ns) or "").strip()
        recs.append({
            "Source_DB": "arXiv",
            "Title": title,
            "Year": pub,
            "Venue": "arXiv preprint",
            "DOI": "",
            "URL": aid,
        })
    print(f"      arXiv total hits: {total}, exported (2019-2026): {len(recs)}")
    return total, recs


def deduplicate(records):
    seen_dois, seen_titles, unique, dups = set(), set(), [], 0
    for r in records:
        dk = r["DOI"].lower().strip()
        tk = "".join(c for c in r["Title"].lower() if c.isalnum())
        if (dk and dk in seen_dois) or (tk and tk in seen_titles):
            dups += 1
            continue
        if dk:
            seen_dois.add(dk)
        if tk:
            seen_titles.add(tk)
        unique.append(r)
    return unique, dups


def main():
    log = {
        "run_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "date_range": f"{YEAR_START}-{YEAR_END}",
        "title_abstract_query": TA_QUERY,
        "databases": {},
    }
    all_recs = []
    for name, fn in [("OpenAlex_TitleAbstract", search_openalex_ta), ("Crossref", search_crossref), ("arXiv", search_arxiv)]:
        try:
            tot, recs = fn()
            log["databases"][name] = {"total_hits": tot, "exported": len(recs)}
            all_recs.extend(recs)
        except Exception as e:
            log["databases"][name] = {"error": str(e)}
            print(f"  ERR {name}: {e}")
        time.sleep(0.4)

    unique, dups = deduplicate(all_recs)
    log["total_exported_raw"] = len(all_recs)
    log["duplicates_removed"] = dups
    log["unique_records_for_screening"] = len(unique)

    with open("multisource_prisma_records.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["Source_DB", "Title", "Year", "Venue", "DOI", "URL"])
        w.writeheader()
        w.writerows(unique)

    with open("multisource_prisma_log.json", "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)

    print(f"\nDone! Raw={len(all_recs)}, Dups={dups}, Unique={len(unique)}")
    print("Saved: multisource_prisma_records.csv & multisource_prisma_log.json")


if __name__ == "__main__":
    main()
