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
OUTPUT_FILE = "full_export.json"
CHECKPOINT_FILE = "checkpoint.json"
PER_PAGE = 50  # Safe batch size to avoid 500 memory errors on your server

def log(msg, level="INFO"):
    timestamp = time.strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level: <8}] {msg}")
    sys.stdout.flush()

def fetch_page(page, per_page, retries=3):
    url = BASE_URL
    params = {"page": page, "perPage": per_page}
    
    for attempt in range(retries):
        try:
            log(f"Requesting Page {page} (Attempt {attempt+1}/{retries}) | Params: {params}", "DEBUG")
            response = requests.get(url, headers=HEADERS, params=params, timeout=60)
            
            log(f"Response Status: {response.status_code}", "DEBUG")
            
            # Handle the 500 Server Error you got earlier
            if response.status_code == 500:
                log(f"Server returned 500 on page {page}. Waiting 5 seconds before retry...", "WARN")
                time.sleep(5)
                continue
                
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as ex:
            log(f"Request Exception: {ex}", "ERROR")
            time.sleep(2)
            
    log(f"Failed to fetch page {page} after {retries} attempts.", "ERROR")
    return None

def main():
    log("=== STARTING DEEP ANALYSIS EXTRACTION ===", "START")
    
    # 1. Diagnostic Fetch (Page 1)
    log("Fetching Page 1 for structural diagnostics...", "DIAG")
    diag_data = fetch_page(1, 5)
    if not diag_data:
        log("Failed to fetch diagnostic page. Aborting.", "FATAL")
        return
        
    log(f"Top-level keys: {list(diag_data.keys())}", "DIAG")
    
    content = diag_data.get("content")
    log(f"Type of 'content': {type(content)}", "DIAG")
    
    total_records = 0
    last_page = 0
    
    # CORRECT PARSING LOGIC BASED ON YOUR DIAGNOSTICS
    if isinstance(content, dict):
        log(f"Keys inside 'content': {list(content.keys())}", "DIAG")
        meta = content.get("meta", {})
        records = content.get("data", [])
        log(f"Meta info: {meta}", "DIAG")
        log(f"Records found in diagnostic: {len(records)}", "DIAG")
        total_records = meta.get("total", 0)
        last_page = meta.get("last_page", 0)
    elif isinstance(content, list):
        log("'content' is a list. No meta info available directly.", "DIAG")
        records = content
        total_records = len(records)
    else:
        log(f"Unexpected 'content' type: {type(content)}. Raw snippet: {str(diag_data)[:500]}", "FATAL")
        return

    if total_records == 0 and last_page == 0:
        log("Total records reported as 0. API might be hiding totals. Falling back to blind pagination.", "WARN")
        total_pages = 999999 # Blind pagination fallback
    else:
        total_pages = last_page if last_page > 0 else ((total_records + PER_PAGE - 1) // PER_PAGE)
        
    log(f"Total records identified: {total_records}", "INFO")
    log(f"Calculated total pages: {total_pages} (at {PER_PAGE} per page)", "INFO")
    
    # 2. Load Checkpoint (Crucial for 500k+ records)
    start_page = 1
    all_records = []
    if os.path.exists(CHECKPOINT_FILE):
        try:
            with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
                ckpt = json.load(f)
                start_page = ckpt.get("page", 1)
                all_records = ckpt.get("data", [])
                log(f"Resuming from checkpoint: Page {start_page}, {len(all_records)} records already fetched.", "RESUME")
        except Exception as ex:
            log(f"Failed to load checkpoint: {ex}", "WARN")
            
    # 3. Main Loop
    log("Starting main extraction loop...", "START")
    consecutive_errors = 0
    
    for page in range(start_page, total_pages + 1):
        data = fetch_page(page, PER_PAGE)
        
        if not data:
            consecutive_errors += 1
            if consecutive_errors >= 3:
                log("Too many consecutive errors. Saving checkpoint and aborting.", "FATAL")
                break
            continue
            
        consecutive_errors = 0
        content = data.get("content", {})
        
        if isinstance(content, dict):
            records = content.get("data", [])
            meta = content.get("meta", {})
            if meta.get("total", 0) > total_records:
                total_records = meta.get("total")
                total_pages = (total_records + PER_PAGE - 1) // PER_PAGE
        elif isinstance(content, list):
            records = content
        else:
            records = []
            
        if not records:
            log(f"No records found on page {page}. Assuming end of data.", "INFO")
            break
            
        all_records.extend(records)
        
        # Save Checkpoint every 10 pages
        if page % 10 == 0 or page == total_pages or len(records) < PER_PAGE:
            log(f"Progress: Page {page}/{total_pages} | Total Fetched: {len(all_records)}/{total_records}", "PROGRESS")
            try:
                with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
                    json.dump({"page": page + 1, "data": all_records}, f)
            except Exception as ex:
                log(f"Checkpoint save failed: {ex}", "ERROR")
                
        if len(records) < PER_PAGE:
            log("Received fewer records than requested. End of data reached.", "INFO")
            break
            
        # Polite delay to prevent server overload
        time.sleep(0.05)
        
    # 4. Final Save
    log(f"Extraction complete. Total records in memory: {len(all_records)}", "SUCCESS")
    log(f"Saving to {OUTPUT_FILE}...", "SAVE")
    try:
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(all_records, f, ensure_ascii=False, indent=2)
        log("Save successful.", "SUCCESS")
        if os.path.exists(CHECKPOINT_FILE):
            os.remove(CHECKPOINT_FILE)
            log("Checkpoint cleaned up.", "CLEANUP")
    except Exception as ex:
        log(f"Failed to save final file: {ex}", "FATAL")

if __name__ == "__main__":
    main()