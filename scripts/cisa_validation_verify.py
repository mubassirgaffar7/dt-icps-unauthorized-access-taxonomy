#!/usr/bin/env python3
"""
Script 1 of 3: Official CISA CSAF JSON Verification & Prospective Expansion
Uses ONLY Python 3 standard library (no pip install required).

What it fetches:
  1. Official CISA CSAF JSON records for all 6 existing validation advisories (Cases 1-6),
     including complete per-CVE descriptions, CWEs, and CVSS scores for Cases 4 & 5.
  2. Six additional post-freeze (late Oct - Nov 2026) CISA ICS advisories from the official
     cisagov/CSAF repository to expand prospective validation from n=6 to n=12.

Output:
  - cisa_validation_verified.json
"""

import datetime
import json
import time
import urllib.request

HEADERS = {"User-Agent": "DT-ICPS-Validation-Audit/1.0"}
RAW_BASE = "https://raw.githubusercontent.com/cisagov/CSAF/develop/csaf_files/OT/white/2026"
LIST_API = "https://api.github.com/repos/cisagov/CSAF/contents/csaf_files/OT/white/2026"

EXISTING_IDS = [
    "icsa-26-244-01",
    "icsa-26-246-02",
    "icsa-26-272-02",
    "icsa-26-272-06",
    "icsa-26-288-01",
    "icsa-26-288-02",
]


def get_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_csaf_summary(advisory_id, data):
    doc = data.get("document", {})
    tracking = doc.get("tracking", {})
    vulns_out = []
    for v in data.get("vulnerabilities", []):
        cwe = v.get("cwe") or {}
        scores = []
        for s in v.get("scores", []):
            if "cvss_v3" in s:
                scores.append({"v3": s["cvss_v3"].get("baseScore"), "vector": s["cvss_v3"].get("vectorString")})
            if "cvss_v4" in s:
                scores.append({"v4": s["cvss_v4"].get("baseScore"), "vector": s["cvss_v4"].get("vectorString")})
        notes = [n.get("text", "") for n in v.get("notes", []) if n.get("text")]
        vulns_out.append({
            "cve": v.get("cve", ""),
            "cwe_id": cwe.get("id", ""),
            "cwe_name": cwe.get("name", ""),
            "scores": scores,
            "notes": notes[:2],
        })
    return {
        "advisory_id": advisory_id.upper(),
        "title": doc.get("title", ""),
        "initial_release_date": tracking.get("initial_release_date", ""),
        "current_release_date": tracking.get("current_release_date", ""),
        "url": f"https://www.cisa.gov/news-events/ics-advisories/{advisory_id}",
        "csaf_url": f"{RAW_BASE}/{advisory_id}.json",
        "vulnerability_count": len(vulns_out),
        "vulnerabilities": vulns_out,
    }


def main():
    out = {
        "run_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "existing_cases": [],
        "new_prospective_cases": [],
        "errors": [],
    }

    print("[1/2] Fetching official CISA CSAF JSON for existing 6 cases...")
    for aid in EXISTING_IDS:
        url = f"{RAW_BASE}/{aid}.json"
        try:
            data = get_json(url)
            summary = extract_csaf_summary(aid, data)
            out["existing_cases"].append(summary)
            print(f"  OK {aid.upper()}: {summary['title']} ({summary['vulnerability_count']} CVEs)")
        except Exception as e:
            out["errors"].append({"id": aid, "error": str(e)})
            print(f"  ERR {aid.upper()}: {e}")
        time.sleep(0.3)

    print("\n[2/2] Discovering 6 newer post-freeze CISA ICS advisories (late Oct - Nov 2026)...")
    try:
        listing = get_json(LIST_API)
        icsa_files = sorted(
            [item["name"].replace(".json", "") for item in listing if item.get("name", "").startswith("icsa-26-") and item["name"].endswith(".json")]
        )
        newer = [aid for aid in icsa_files if aid > "icsa-26-288-02"]
        selected = newer[-6:] if len(newer) >= 6 else newer
        for aid in selected:
            try:
                data = get_json(f"{RAW_BASE}/{aid}.json")
                summary = extract_csaf_summary(aid, data)
                out["new_prospective_cases"].append(summary)
                print(f"  OK NEW {aid.upper()}: {summary['title']} ({summary['vulnerability_count']} CVEs)")
            except Exception as e:
                out["errors"].append({"id": aid, "error": str(e)})
                print(f"  ERR NEW {aid.upper()}: {e}")
            time.sleep(0.3)
    except Exception as e:
        out["errors"].append({"id": "LIST_API", "error": str(e)})
        print(f"  ERR listing new advisories: {e}")

    with open("cisa_validation_verified.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    print("\nDone! Saved: cisa_validation_verified.json")


if __name__ == "__main__":
    main()