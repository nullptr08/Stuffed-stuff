import requests
import json
import time

# API Configuration discovered from frontend JS
BASE_URL = "https://reg.sustech.edu/reg/public/api/students"
HEADERS = {
    "X-API-KEY": "20151002xtq678635QBN35",
    "Accept": "application/json"
}

def download_all_students():
    all_students = []
    page = 1
    per_page = 100  # Fetch 100 at a time to balance speed and memory
    total_records = None
    
    print("🚀 Starting full database extraction (Paginated Mode)...")

    while True:
        params = {
            "page": page,
            "perPage": per_page
        }
        
        try:
            response = requests.get(BASE_URL, headers=HEADERS, params=params)
            response.raise_for_status()
            data = response.json()
            
            # Navigate the JSON structure found in your previous run
            content = data.get("content", {})
            meta = content.get("meta", {})
            records = content.get("data", [])
            
            # Get total count from the first request
            if total_records is None:
                total_records = meta.get("total", 0)
                print(f"📊 Total records in database: {total_records}")
                if total_records == 0:
                    print("⚠️ Database appears empty.")
                    break
            
            # Break if no more records are returned
            if not records:
                print("✅ No more records to fetch.")
                break
            
            # Add current page records to our master list
            all_students.extend(records)
            print(f"📥 Fetched page {page} ({len(records)} records). Progress: {len(all_students)}/{total_records}")
            
            # Safety break in case total_records is inaccurate
            if len(all_students) >= total_records:
                break
                
            page += 1
            time.sleep(0.05)  # Tiny delay to be polite to the localhost server
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Error fetching page {page}: {e}")
            break

    # Save the complete dataset to a JSON file
    output_file = "full_export.json"
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(all_students, f, indent=2, ensure_ascii=False)
        print(f"\n🎉 Success! Downloaded {len(all_students)} records to '{output_file}'")
    except IOError as e:
        print(f"❌ Failed to write to file: {e}")

if __name__ == "__main__":
    download_all_students()