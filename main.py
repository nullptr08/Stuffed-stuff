import requests
import json
import time
import sys
import os

# --- CONFIGURATION ---
BASE_URL = "https://reg.sustech.edu/reg/public/api/students"
API_KEY = "20151002xtq678635QBN35"
HEADERS = {
    "X-API-KEY": API_KEY,
    "Accept": "application/json"
}
OUTPUT_FILE = "full_export.jsonl"  # JSONL format for appending
CHECKPOINT_FILE = "extraction_checkpoint.json"
PER_PAGE = 50
MAX_RETRIES = 2
DELAY_BETWEEN_REQUESTS = 0.1

def log(msg, level="INFO"):
    timestamp = time.strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level: <8}] {msg}")
    sys.stdout.flush()

def fetch_page(page, per_page, retries=MAX_RETRIES):
    """Fetch a single page. Returns records list or None on failure."""
    params = {"page": page, "perPage": per_page}
    
    for attempt in range(retries):
        try:
            response = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=60)
            
            if response.status_code == 200:
                data = response.json()
                content = data.get("content", {})
                if isinstance(content, dict):
                    records = content.get("data", [])
                    meta = content.get("meta", {})
                    return records, meta
                return [], {}
            
            elif response.status_code == 500:
                log(f"  500 Error on page {page} (attempt {attempt+1}/{retries})", "WARN")
                if attempt < retries - 1:
                    time.sleep(2)
                continue
            
            else:
                log(f"  HTTP {response.status_code} on page {page}", "ERROR")
                return None, None
                
        except requests.exceptions.Timeout:
            log(f"  Timeout on page {page} (attempt {attempt+1}/{retries})", "WARN")
            if attempt < retries - 1:
                time.sleep(3)
        except requests.exceptions.RequestException as ex:
            log(f"  Request error on page {page}: {ex}", "ERROR")
            if attempt < retries - 1:
                time.sleep(2)
    
    return None, None

def binary_search_bad_records(page, per_page):
    """
    When a page fails, use binary search to find which specific records
    are causing the 500 error, and return only the good ones.
    """
    log(f"  Starting binary search for bad records in page {page} (perPage={per_page})", "SEARCH")
    
    good_records = []
    bad_record_positions = []
    
    # Split the failed page into smaller chunks using different page/perPage combos
    # Page N with perPage P covers records: ((N-1)*P + 1) to (N*P)
    start_record = (page - 1) * per_page + 1
    end_record = page * per_page
    
    # Try fetching individual records by using perPage=1
    for record_num in range(start_record, end_record + 1):
        # To fetch record N with perPage=1, we need page=N
        records, _ = fetch_page(page=record_num, per_page=1, retries=1)
        
        if records is not None and len(records) > 0:
            good_records.extend(records)
        else:
            bad_record_positions.append(record_num)
            log(f"  ⚠️  BAD RECORD FOUND at position {record_num} - SKIPPING", "SKIP")
        
        time.sleep(0.05)  # Small delay to not overwhelm the server
    
    if bad_record_positions:
        log(f"  Binary search complete: {len(good_records)} good, {len(bad_record_positions)} bad (positions: {bad_record_positions})", "SEARCH")
    else:
        log(f"  Binary search complete: all {len(good_records)} records OK (transient error)", "SEARCH")
    
    return good_records

def load_checkpoint():
    """Load progress from checkpoint file."""
    if os.path.exists(CHECKPOINT_FILE):
        try:
            with open(CHECKPOINT_FILE, "r") as f:
                return json.load(f)
        except:
            pass
    return {"last_completed_page": 0, "total_records_fetched": 0, "bad_records": []}

def save_checkpoint(last_page, total_fetched, bad_records):
    """Save progress to checkpoint file."""
    with open(CHECKPOINT_FILE, "w") as f:
        json.dump({
            "last_completed_page": last_page,
            "total_records_fetched": total_fetched,
            "bad_records": bad_records
        }, f)

def main():
    log("=" * 70, "START")
    log("  FULL DATABASE EXTRACTION WITH BAD-RECORD DETECTION", "START")
    log("=" * 70, "START")
    
    # Step 1: Diagnostic fetch
    log("Step 1: Fetching page 1 for diagnostics...", "DIAG")
    records, meta = fetch_page(1, 5)
    
    if records is None:
        log("FATAL: Cannot connect to API. Is the server running?", "FATAL")
        return
    
    total_records = meta.get("total", 0)
    total_pages = (total_records + PER_PAGE - 1) // PER_PAGE
    
    log(f"  Total records in database: {total_records:,}", "DIAG")
    log(f"  Total pages at {PER_PAGE}/page: {total_pages:,}", "DIAG")
    log(f"  Response structure: content.data + content.meta ✓", "DIAG")
    
    # Step 2: Load checkpoint
    checkpoint = load_checkpoint()
    start_page = checkpoint["last_completed_page"] + 1
    total_fetched = checkpoint["total_records_fetched"]
    all_bad_records = checkpoint["bad_records"]
    
    if start_page > 1:
        log(f"  Resuming from page {start_page} ({total_fetched} records already fetched)", "RESUME")
    else:
        # Clear output file for fresh start
        open(OUTPUT_FILE, "w").close()
    
    # Step 3: Main extraction loop
    log(f"Step 2: Starting extraction from page {start_page}...", "EXTRACT")
    consecutive_failures = 0
    
    for page in range(start_page, total_pages + 1):
        records, meta = fetch_page(page, PER_PAGE)
        
        if records is not None:
            # Success - write records to file
            with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
                for record in records:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
            
            total_fetched += len(records)
            consecutive_failures = 0
            
            # Progress logging every 10 pages
            if page % 10 == 0 or page == total_pages or len(records) < PER_PAGE:
                pct = (total_fetched / total_records * 100) if total_records > 0 else 0
                log(f"  Page {page}/{total_pages} | Fetched: {total_fetched:,}/{total_records:,} ({pct:.1f}%)", "PROGRESS")
            
            # Save checkpoint every 50 pages
            if page % 50 == 0:
                save_checkpoint(page, total_fetched, all_bad_records)
        
        else:
            # Page failed - use binary search to recover what we can
            log(f"  Page {page} FAILED - initiating binary search recovery...", "RECOVER")
            
            recovered_records = binary_search_bad_records(page, PER_PAGE)
            
            if recovered_records:
                with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
                    for record in recovered_records:
                        f.write(json.dumps(record, ensure_ascii=False) + "\n")
                
                total_fetched += len(recovered_records)
                log(f"  Recovered {len(recovered_records)} records from page {page}", "RECOVER")
            
            # Track how many records we lost from this page
            expected = min(PER_PAGE, total_records - (page - 1) * PER_PAGE)
            lost = expected - len(recovered_records)
            if lost > 0:
                all_bad_records.append({"page": page, "lost_records": lost})
                log(f"  ⚠️  {lost} unrecoverable records on page {page}", "WARN")
            
            consecutive_failures += 1
            
            if consecutive_failures >= 5:
                log("  Too many consecutive failures. Saving and stopping.", "FATAL")
                save_checkpoint(page - 1, total_fetched, all_bad_records)
                return
        
        # End of data check
        if records is not None and len(records) < PER_PAGE:
            log(f"  Received fewer records than requested. End of data.", "DONE")
            break
        
        time.sleep(DELAY_BETWEEN_REQUESTS)
    
    # Step 4: Final summary
    save_checkpoint(total_pages, total_fetched, all_bad_records)
    
    log("=" * 70, "DONE")
    log(f"  EXTRACTION COMPLETE", "DONE")
    log(f"  Total records fetched: {total_fetched:,}", "DONE")
    log(f"  Total records in DB:   {total_records:,}", "DONE")
    log(f"  Missing/bad records:   {total_records - total_fetched:,}", "DONE")
    log(f"  Output file:           {OUTPUT_FILE}", "DONE")
    log(f"  File size:             {os.path.getsize(OUTPUT_FILE) / 1024 / 1024:.1f} MB", "DONE")
    if all_bad_records:
        log(f"  Bad record pages:      {[b['page'] for b in all_bad_records]}", "WARN")
    log("=" * 70, "DONE")

if __name__ == "__main__":
    main()