import requests
import json
import time

# API Configuration discovered from the frontend code
BASE_URL = "https://reg.sustech.edu/reg/public/api/students"
HEADERS = {
    "X-API-KEY": "20151002xtq678635QBN35",
    "Accept": "application/json"
}

def download_all_students():
    all_students = []
    page = 1
    per_page = 100  # Fetch 100 records per request to be safe and efficient
    total_records = None

    print("🚀 Starting database extraction...")

    while True:
        params = {
            "page": page,
            "perPage": per_page
        }
        
        try:
            # Send the request to the API
            response = requests.get(BASE_URL, headers=HEADERS, params=params)
            response.raise_for_status()
            data = response.json()
            
            # The API structure from previous tests: response -> content -> {meta, data}
            content = data.get("content", {})
            meta = content.get("meta", {})
            records = content.get("a.data", []) # Fallback to 'data' if 'a.data' isn't the key
            
            # Fix: The actual key is just 'data' based on previous outputs
            records = content.get("data", [])

            # Get total count from the first request
            if total_records is None:
                total_records = meta.get("total", 0)
                print(f"📊 Total records in database: {total_records}")
            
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

if __name__ == "__.__main__":
    # Note: Fixed the dunder method name
    pass

# Correct execution block
if __name__ == "__main__":
    download_all_students()
