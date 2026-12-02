#!/usr/bin/env python3
"""
Script 2 of 3: Crossref DOI Verification & Missing Conference Page-Number Lookup
Uses ONLY Python 3 standard library (no pip install required).

Queries the public Crossref REST API (https://api.crossref.org/works/<DOI>) for
all 34 DOI-bearing references in the manuscript to verify exact title, year,
volume, issue, and missing page numbers (especially Kallapudi 2025, Karaarslan 2021,
and Varghese 2022).

Output:
  - crossref_doi_audit.json
"""

import datetime
import json
import time
import urllib.parse
import urllib.request

HEADERS = {"User-Agent": "DT-ICPS-Crossref-Audit/1.0 (mailto:researcher@example.edu)"}

DOIS = [
    # Corpus (11 DOI-bearing)
    "10.1007/978-3-030-00024-0_11",
    "10.1016/j.procir.2023.09.225",
    "10.1109/iThings-GreenCom-CPSCom-SmartData-Cybermatics55523.2022.00112",
    "10.1109/IDCIOT64235.2025.10914781",
    "10.1109/ISCTURKEY53027.2021.9654360",
    "10.1109/ACCESS.2025.3563621",
    "10.1109/NOMS47738.2020.9110256",
    "10.1016/j.icte.2024.05.007",
    "10.1109/ACCESS.2023.3257171",
    "10.1109/TPS-ISA56441.2022.00011",
    "10.1109/ICS51289.2020.00093",
    # Comparators (13 DOI-bearing)
    "10.1109/COMST.2022.3171465",
    "10.1007/978-3-030-25312-7_14",
    "10.1109/MSEC.2023.3271225",
    "10.1145/3746279",
    "10.1007/978-3-030-93479-8_4",
    "10.1109/TII.2019.2938885",
    "10.1080/27525783.2026.2679856",
    "10.1016/j.sysarc.2024.103120",
    "10.3390/info17030286",
    "10.1002/smr.2494",
    "10.1016/j.compind.2023.103961",
    "10.1109/percomworkshops53856.2022.9767492",
    "10.1109/JIOT.2023.3263909",
    # Methodological / Standards (7 DOI-bearing)
    "10.1177/001316446002000104",
    "10.2514/6.2012-1818",
    "10.1007/978-3-319-38756-7_4",
    "10.1016/j.ifacol.2018.08.474",
    "10.1136/bmj.n71",
    "10.6028/NIST.SP.800-82r3",
    "10.7326/M18-0850",
]


def query_crossref(doi):
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        m = json.loads(resp.read().decode("utf-8")).get("message", {})
    authors = [
        f"{a.get('family', '')}, {a.get('given', '')}".strip(", ")
        for a in m.get("author", [])
    ]
    year = None
    for k in ("published-print", "published-online", "issued", "created"):
        parts = (m.get(k) or {}).get("date-parts", [[]])
        if parts and parts[0]:
            year = parts[0][0]
            break
    return {
        "doi": doi,
        "status": "OK",
        "title": (m.get("title") or [""])[0],
        "authors": authors,
        "year": year,
        "container": (m.get("container-title") or [""])[0],
        "volume": m.get("volume", ""),
        "issue": m.get("issue", ""),
        "page": m.get("page", ""),
    }


def main():
    out = {
        "run_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "total_queried": len(DOIS),
        "results": [],
        "errors": [],
    }
    print(f"Querying Crossref REST API for {len(DOIS)} DOIs...")
    for i, d in enumerate(DOIS, 1):
        try:
            rec = query_crossref(d)
            out["results"].append(rec)
            print(f"  [{i:2d}/{len(DOIS)}] OK {d} | {rec['year']} | vol={rec['volume']} pp={rec['page']}")
        except Exception as e:
            out["errors"].append({"doi": d, "error": str(e)})
            print(f"  [{i:2d}/{len(DOIS)}] ERR {d}: {e}")
        time.sleep(0.25)

    with open("crossref_doi_audit.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nDone! OK={len(out['results'])}, Errors={len(out['errors'])}. Saved: crossref_doi_audit.json")


if __name__ == "__main__":
    main()