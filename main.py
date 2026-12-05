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
    per_page = 50  # Increased to 50 for speed, but low enough to avoid 500 errors
    total_records = None
    
    print("🚀 Starting full database extraction (Paginated Mode)...")

    while True:
        params = {
            "page": page,
            "perPage": per_page
        }
        
        try:
            response = requests.get(BASE_URL, headers=HEADERS, params=params)
            
            if response.status_code != 200:
                print(f"❌ HTTP Error on page {page}: {response.status_code}")
                print(response.text[:200])
                break
                
            data = response.json()
            
            # FIX: Access 'content' directly, not 'content.data'
            records = data.get("content", [])
            meta = data.get("meta", {})
            
            # Get total count from the first request
            if total_records is None:
                total_records = meta.get("total", 0)
                print(f"📊 Total records identified: {total_records}")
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
            # Small delay to be polite to localhost server
            time.sleep(0.05) 
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Connection Error on page {page}: {e}")
            break

    # Save the complete dataset to a JSON file
    output_file = "full_export.json"
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            # Use ensure_ascii=False to properly save Arabic characters
            json.dump(all_students, f, indent=2, ensure_ascii=False)
        print(f"\n🎉 Success! Downloaded {len(all_students)} records to '{output_file}'")
    except IOError as e:
        print(f"❌ Failed to write to file: {e}")

if __name__ == "__main__":
    download_all_students()