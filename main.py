import requests
import json

BASE_URL = "https://reg.sustech.edu/reg/public/api/students"
HEADERS = {
    "X-API-KEY": "20151002xtq678635QBN35",
    "Accept": "application/json"
}

def download_all_students():
    print("🚀 Starting full database extraction (Single Request)...")
    
    # Using paginate=0 tells the backend to return everything in one go
    params = {"paginate": 0} 
    
    try:
        response = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=300)
        response.raise_for_status()
        
        data = response.json()
        
        # The structure might differ slightly without pagination
        # It usually returns the list directly or under 'data'
        if isinstance(data, list):
            students = data
        elif "data" in data:
            students = data["data"]
        else:
            students = []
            
        print(f"🎉 Success! Downloaded {len(students)} records.")
        
        with open("full_export_single.json", "w", encoding="utf-8") as f:
            json.dump(students, f, indent=2, ensure_ascii=False)
            
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    download_all_students()