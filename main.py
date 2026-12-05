#!/usr/bin/env python3
"""
Section Extractor - reads START_PAGE and END_PAGE from environment variables.

Usage:
  START_PAGE=1 END_PAGE=2000 python extract_section.py
  START_PAGE=2001 END_PAGE=4000 python extract_section.py
"""

import os
import sys
import requests
import json
import time
from datetime import datetime

# ============================================================
# READ FROM ENVIRONMENT VARIABLES
# ============================================================
START_PAGE = int(os.environ.get("START_PAGE", 1))
END_PAGE   = int(os.environ.get("END_PAGE", 10309))
# ============================================================

PER_PAGE   = 50
API_URL    = "https://reg.sustech.edu/reg/public/api/students"
HEADERS    = {
    "X-API-KEY": "20151002xtq678635QBN35",
    "Accept": "application/json"
}
OUTPUT_FILE = f"full_export.jsonl"
LOG_FILE    = f"extract_p{START_PAGE}_to_p{END_PAGE}.log"
DELAY_BETWEEN = 0.05
MAX_RETRIES = 3
RETRY_DELAY = 2

def log(msg, level="INFO"):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] [{level:8s}] {msg}"
    print(line)
    sys.stdout.flush()
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def fetch_page(page, per_page, retries=MAX_RETRIES):
    url = API_URL
    params = {"page": page, "perPage": per_page}
    
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=60)
            
            if resp.status_code == 200:
                data = resp.json()
                content = data.get("content", {})
                if isinstance(content, dict):
                    return content.get("data", [])
                return content if isinstance(content, list) else []
            
            if resp.status_code == 500:
                log(f"  500 on page={page} pp={per_page} (attempt {attempt}/{retries})", "WARN")
                if attempt < retries:
                    time.sleep(RETRY_DELAY)
                continue
            
            log(f"  HTTP {resp.status_code} on page={page}", "ERROR")
            return None
            
        except requests.exceptions.Timeout:
            log(f"  Timeout on page={page} (attempt {attempt}/{retries})", "WARN")
            if attempt < retries:
                time.sleep(RETRY_DELAY)
        except requests.exceptions.RequestException as e:
            log(f"  Request error: {e}", "ERROR")
            if attempt < retries:
                time.sleep(RETRY_DELAY)
    
    return None

def main():
    total_pages = END_PAGE - START_PAGE + 1
    log("=" * 60, "START")
    log(f"Section: pages {START_PAGE} - {END_PAGE} ({total_pages} pages)")
    log(f"Output: {OUTPUT_FILE}")
    log("=" * 60, "START")
    
    fetched = 0
    
    with open(OUTPUT_FILE, "a", encoding="utf-8") as out:
        for page in range(START_PAGE, END_PAGE + 1):
            records = fetch_page(page, PER_PAGE)
            
            if records is None:
                log(f"Page {page}: FAILED after {MAX_RETRIES} retries, skipping", "ERROR")
                continue
            
            for rec in records:
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            fetched += len(records)
            
            if page % 10 == 0 or page == END_PAGE or len(records) < PER_PAGE:
                pct = (page - START_PAGE + 1) / total_pages * 100
                log(f"Page {page}/{END_PAGE}  {pct:5.1f}%  records={fetched}", "PROG")
            
            if len(records) < PER_PAGE:
                log("Received fewer records than requested. End of data.", "INFO")
                break
            
            time.sleep(DELAY_BETWEEN)
    
    log("=" * 60, "DONE")
    log(f"Total records fetched: {fetched}")
    log(f"File: {OUTPUT_FILE}")
    log("=" * 60, "DONE")

if __name__ == "__main__":
    main()