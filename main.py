#!/usr/bin/env python3
"""
SUSTech Students DB - Section Extractor with Chunked Recovery
==============================================================
When a page returns 500, it automatically splits into chunks of 10,
then individual records of 1, to recover good data and skip bad records.
"""

import os
import sys
import json
import time
import requests
from datetime import datetime

# ============================================================
#  CONFIGURATION
# ============================================================
START_PAGE = int(os.environ.get("START_PAGE", 1))
END_PAGE   = int(os.environ.get("END_PAGE", 10309))
PER_PAGE   = 50
RETRY_DELAY = 2
MAX_RETRIES = 2
DELAY_BETWEEN = 0.05

API_URL = "https://reg.sustech.edu/reg/public/api/students"
HEADERS = {
    "X-API-KEY": "20151002xtq678635QBN35",
    "Accept": "application/json"
}
OUTPUT_FILE = f"full_export.jsonl"
LOG_FILE    = f"extract_p{START_PAGE}_to_p{END_PAGE}.log"
BAD_FILE    = f"bad_records_p{START_PAGE}_to_p{END_PAGE}.json"
CHECKPOINT_FILE = f"checkpoint_p{START_PAGE}_to_p{END_PAGE}.json"
# ============================================================

total_fetched = 0
bad_records = []

def log(msg, level="INFO"):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] [{level:8s}] {msg}"
    print(line)
    sys.stdout.flush()
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def fetch_page(page, per_page, retries=MAX_RETRIES):
    """Fetch a single page. Returns list of records or None on failure."""
    params = {"page": page, "perPage": per_page}
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(API_URL, headers=HEADERS, params=params, timeout=60)
            if resp.status_code == 200:
                data = resp.json()
                content = data.get("content", {})
                if isinstance(content, dict):
                    return content.get("data", [])
                return content if isinstance(content, list) else []
            elif resp.status_code == 500:
                if attempt < retries:
                    time.sleep(RETRY_DELAY)
                continue
            else:
                log(f"  HTTP {resp.status_code} on page={page} pp={per_page}", "ERROR")
                return None
        except requests.exceptions.Timeout:
            log(f"  Timeout on page={page} pp={per_page} (attempt {attempt}/{retries})", "WARN")
            if attempt < retries:
                time.sleep(RETRY_DELAY)
        except requests.exceptions.RequestException as e:
            log(f"  Request error: {e}", "ERROR")
            if attempt < retries:
                time.sleep(RETRY_DELAY)
    return None


def recover_page(page):
    """
    Chunked recovery: when a page fails with perPage=50,
    split into 5 sub-chunks of perPage=10.
    If a sub-chunk still fails, split into 10 individual records of perPage=1.
    """
    global total_fetched, bad_records
    recovered = []
    base_record = (page - 1) * PER_PAGE  # 0-indexed offset

    log(f"  RECOVERY: page {page} -> 5 chunks x 10", "RECOVER")

    for sc in range(1, 6):
        # Calculate the page number for perPage=10
        # Sub-chunk sc covers records: base_record + (sc-1)*10 to base_record + sc*10 - 1
        sub_page = base_record // 10 + sc
        chunk = fetch_page(sub_page, 10, retries=1)

        if chunk is not None:
            recovered.extend(chunk)
            log(f"    chunk {sc}/5  OK  ({len(chunk)} recs)", "RECOVER")
        else:
            log(f"    chunk {sc}/5  FAIL -> single record scan", "RECOVER")
            # Step 2: individual records
            for j in range(1, 11):
                rec_pos = base_record + (sc - 1) * 10 + j
                single = fetch_page(rec_pos, 1, retries=1)
                if single and len(single) > 0:
                    recovered.extend(single)
                else:
                    bad_records.append(rec_pos)
                    log(f"      record #{rec_pos} BAD", "BAD")

    return recovered


def save_checkpoint(page):
    with open(CHECKPOINT_FILE, "w") as f:
        json.dump({
            "last_completed_page": page,
            "total_records_fetched": total_fetched,
            "bad_records_count": len(bad_records)
        }, f)


def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        try:
            with open(CHECKPOINT_FILE, "r") as f:
                return json.load(f)
        except:
            pass
    return None


def main():
    global total_fetched
    total_pages = END_PAGE - START_PAGE + 1

    log("=" * 60, "START")
    log(f"Section: pages {START_PAGE} - {END_PAGE} ({total_pages} pages)")
    log(f"Output: {OUTPUT_FILE}", "START")
    log("=" * 60, "START")

    # Load checkpoint
    ckpt = load_checkpoint()
    resume_page = START_PAGE
    if ckpt and ckpt.get("last_completed_page", 0) >= START_PAGE:
        resume_page = ckpt["last_completed_page"] + 1
        total_fetched = ckpt.get("total_records_fetched", 0)
        log(f"Resuming from page {resume_page} ({total_fetched} records already fetched)", "RESUME")

    with open(OUTPUT_FILE, "a", encoding="utf-8") as out:
        for page in range(resume_page, END_PAGE + 1):
            records = fetch_page(page, PER_PAGE)

            if records is not None:
                # Success
                for rec in records:
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                total_fetched += len(records)

                if page % 10 == 0 or page == END_PAGE or len(records) < PER_PAGE:
                    pct = (page - START_PAGE + 1) / total_pages * 100
                    log(f"Page {page}/{END_PAGE}  {pct:5.1f}%  records={total_fetched}", "PROG")

            else:
                # Failed - use chunked recovery
                log(f"Page {page}: FAILED at pp={PER_PAGE}, starting chunked recovery", "WARN")
                recovered = recover_page(page)

                for rec in recovered:
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                total_fetched += len(recovered)
                lost = PER_PAGE - len(recovered)
                log(f"  page {page}: recovered {len(recovered)}, lost {lost}", "RECOVER")

            # Save checkpoint every 50 pages
            if page % 50 == 0:
                save_checkpoint(page)

            time.sleep(DELAY_BETWEEN)

    # Save bad records
    if bad_records:
        with open(BAD_FILE, "w") as f:
            json.dump({"bad_records": bad_records, "count": len(bad_records)}, f, indent=2)
        log(f"Bad records saved to {BAD_FILE} ({len(bad_records)} total)", "WARN")

    log("=" * 60, "DONE")
    log(f"Total records fetched: {total_fetched}", "DONE")
    log(f"Bad records skipped: {len(bad_records)}", "DONE")
    log(f"Output file: {OUTPUT_FILE}", "DONE")
    log("=" * 60, "DONE")

    # Clean up checkpoint on success
    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)


if __name__ == "__main__":
    main()