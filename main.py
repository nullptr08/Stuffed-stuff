import requests
import json
import time
import sys

# --- CONFIGURATION ---
BASE_URL = "https://reg.sustech.edu/reg/public/api/students"
API_KEY = "20151002xtq678635QBN35"
HEADERS = {
    "X-API-KEY": API_KEY,
    "Accept": "application/json",
    "Content-Type": "application/json"
}
OUTPUT_FILE = "students_full_database.json"

def log(msg, level="INFO"):
    """Custom logger with timestamps"""
    timestamp = time.strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level}] {msg}")

def try_single_request():
    """Attempt to get all data in one go using paginate=0"""
    log("Attempting single request with paginate=0...", "START")
    params = {"paginate": 0}
    
    try:
        response = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=60)
        log(f"Status Code: {response.status_code}", "RESPONSE")
        
        if response.status_code != 200:
            log(f"Failed with status {response.status_code}. Response: {response.text[:200]}", "ERROR")
            return None
            
        data = response.json()
        log(f"Response Type: {type(data)}", "DEBUG")
        
        # Try to find the list of students in various common structures
        students = []
        if isinstance(data, list):
            students = data
            log(f"Found {len(students)} records in root list.", "SUCCESS")
        elif isinstance(data, dict):
            if "data" in data and isinstance(data["data"], list):
                students = data["data"]
                log(f"Found {len(students)} records in 'data' key.", "SUCCESS")
            elif "content" in data and isinstance(data["content"], dict) and "data" in data["content"]:
                students = data["content"]["data"]
                log(f"Found {len(students)} records in 'content.data' key.", "SUCCESS")
            else:
                log(f"Keys found in response: {list(data.keys())}", "DEBUG")
                log("Could not locate student list in dictionary structure.", "WARNING")
                return None
        
        return students

    except Exception as e:
        log(f"Exception during single request: {e}", "ERROR")
        return None

def try_paginated_request():
    """Fallback: Fetch page by page"""
    log("Switching to paginated fetch mode...", "START")
    all_students = []
    page = 1
    per_page = 100
    total_records = None
    
    while True:
        params = {"page": page, "perPage": per_page}
        try:
            log(f"Fetching page {page}...", "REQ")
            response = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=30)
            
            if response.status_code != 200:
                log(f"Error on page {page}: {response.status_code}", "ERROR")
                break
                
            data = response.json()
            
            # Extract records
            current_batch = []
            if isinstance(data, dict):
                if "data" in data and isinstance(data["data"], list):
                    current_batch = data["data"]
                    if "meta" in data and "total" in data["meta"]:
                        total_records = data["meta"]["total"]
                elif "content" in data and isinstance(data["content"], dict) and "data" in data["content"]:
                    current_batch = data["content"]["data"]
                    if "meta" in data["content"] and "total" in data["content"]["meta"]:
                        total_records = data["content"]["meta"]["total"]
            
            if not current_batch:
                log("No more records found. Ending pagination.", "INFO")
                break
                
            all_students.extend(current_batch)
            log(f"Page {page}: Retrieved {len(current_batch)} records. Total so far: {len(all_students)}", "PROGRESS")
            
            if total_records and len(all_students) >= total_records:
                log("Reached total record count. Stopping.", "SUCCESS")
                break
                
            page += 1
            time.sleep(0.1) # Be polite to localhost
            
        except Exception as e:
            log(f"Exception on page {page}: {e}", "ERROR")
            break
            
    return all_students

def save_to_json(data, filename):
    """Save data to JSON file with logging"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        log(f"Successfully saved {len(data)} records to '{filename}'", "SUCCESS")
    except Exception as e:
        log(f"Failed to save file: {e}", "ERROR")

def main():
    log("Starting Database Extraction Script", "INIT")
    
    # Strategy 1: Single Request
    students = try_single_request()
    
    # Strategy 2: Pagination Fallback
    if not students:
        log("Single request returned empty or failed. Trying pagination...", "WARN")
        students = try_paginated_request()
        
    # Final Check
    if students:
        log(f"Extraction Complete. Total Records: {len(students)}", "DONE")
        save_to_json(students, OUTPUT_FILE)
    else:
        log("Extraction Failed. No records retrieved.", "FAIL")
        sys.exit(1)

if __name__ == "__main__":
    main()