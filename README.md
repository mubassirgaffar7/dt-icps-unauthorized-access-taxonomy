# DT-ICPS Unauthorized-Access Taxonomy — Replication Package

This repository contains the complete replication dataset, verification audit logs, publication figures, and protocol-accurate Modbus/TCP proof-of-concept (PoC) code accompanying:

> **A Systematic Taxonomy of Unauthorized Access Causes in Digital Twin-Enabled Industrial Cyber-Physical Systems: A PRISMA-ScR-Guided Review with MITRE ATT&CK-ICS Mapping**

## Repository Structure

```text
├── README.md
├── LICENSE
├── data/
│   ├── taxonomy_22_causes.csv           # 22 causes (Tier, Scope, Layer, Sources)
│   ├── attack_ics_v19_crosswalk.csv     # MITRE ATT&CK for ICS v19 mapping
│   └── cisa_validation_6_cases.csv      # 6 held-out/prospective CISA ICS advisories
├── modbus_poc/
│   ├── run_poc_demo.py                  # Self-contained Modbus/TCP PoC (Python 3 stdlib)
│   ├── poc_unmitigated_log.txt          # Captured unmitigated attack run log
│   └── poc_mitigated_log.txt            # Captured token-mitigated run log
├── api_audits/
│   ├── cisa_validation_verified.json    # Official CISA CSAF JSON verification (6/6)
│   ├── crossref_doi_audit.json          # Crossref REST API DOI audit (31/31 HTTP 200)
│   ├── prisma_2020_records.csv          # OpenAlex broad full-text export (200 records)
│   ├── prisma_2020_search_log.json      # OpenAlex broad query & hit count log
│   ├── multisource_prisma_records.csv   # OpenAlex T/A + Crossref + arXiv (149 unique)
│   └── multisource_prisma_log.json      # Multi-source query & deduplication log
├── scripts/
│   ├── prisma_database_search.py        # OpenAlex (+ optional Scopus/IEEE) API script
│   ├── cisa_validation_verify.py        # Official CISA CSAF JSON verification script
│   ├── crossref_doi_verify.py           # Crossref 31-DOI metadata verification script
│   └── multisource_prisma_search.py     # Title/abstract OpenAlex + Crossref + arXiv script
└── figures/
    ├── fig1_dt_icps_architecture.png    # 300-DPI Bidirectional DT-ICPS Architecture
    ├── fig2_prisma_validation_workflow.png # 300-DPI PRISMA-ScR & Validation Workflow
    ├── fig3_layer_tier_distribution.png # 300-DPI Layer × Tier Distribution
    ├── fig4_attack_confidence_by_tier.png # 300-DPI ATT&CK-ICS Confidence × Tier
    ├── fig5_causal_chains.png             # 300-DPI Cross-Layer Causal Chains
    └── fig6_modbus_poc_comparison.png     # 300-DPI Modbus/TCP PoC vs. Port 802 TLS
```

## Reproducing the Modbus/TCP Proof of Concept (Cause #9)

Requires Python 3.8+ (standard library only, no third-party packages, loopback `127.0.0.1` only):

```bash
python3 modbus_poc/run_poc_demo.py
```

The script implements 7-byte MBAP framing (`Transaction ID`, `Protocol ID 0x0000`, `Length`, `Unit ID`) and Modbus PDU function codes `0x01` (Read Coils) and `0x05` (Write Single Coil) per the *MODBUS Messaging on TCP/IP Implementation Guide V1.0b* (2006) and *MODBUS Application Protocol Specification V1.1b3* (2012), executing both an unmitigated scenario and an application-layer pre-shared-token mitigated scenario.

## Archiving & Citation

This package is archived via GitHub and Zenodo. Please cite the companion paper and Zenodo DOI once published.
