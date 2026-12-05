import requests
import json

BASE_URL = "https://reg.sustech.edu/reg/public/api/students"
HEADERS = {
    "X-API-KEY": "20151002xtq678635QBN35",
    "Accept": "application/json"
}

def test_endpoint(params, label):
    print(f"\n{'='*20} TESTING: {label} {'='*20}")
    try:
        response = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=10)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            try:
                data = response.json()
                # Print the top-level keys to understand the structure
                print(f"Response Keys: {list(data.keys())}")
                
                # Check if it's paginated or a flat list
                if 'content' in data:
                    print(f"Content Type: {type(data['content'])}")
                    if isinstance(data['content'], dict) and 'data' in data['content']:
                        print(f"Records Found: {len(data['content']['data'])}")
                        print(f"Meta Info: {data['content'].get('meta', {})}")
                    elif isinstance(data['content'], list):
                        print(f"Flat List Records: {len(data['content'])}")
                elif 'data' in data:
                     print(f"Direct Data Records: {len(data['data'])}")
                
                # Print the first record to see the schema
                records = []
                if 'content' in data and isinstance(data['content'], dict) and 'data' in data['content']:
                    records = data['content']['data']
                elif 'content' in data and isinstance(data['content'], list):
                    records = data['content']
                
                if records:
                    print(f"Sample Record Keys: {list(records[0].keys())[:5]}...")
                    
            except json.JSONDecodeError:
                print("ERROR: Response is not valid JSON!")
                print(response.text[:500])
        else:
            print(f"ERROR RESPONSE: {response.text[:500]}")
            
    except Exception as e:
        print(f"CONNECTION ERROR: {e}")

# Test 1: Default Pagination (Page 1)
test_endpoint({"page": 1, "perPage": 5}, "Page 1 (Small Batch)")

# Test 2: The Failing Page (Page 2)
test_endpoint({"page": 2, "perPage": 5}, "Page 2 (Small Batch)")

# Test 3: No Pagination (Flag used in frontend code)
test_endpoint({"paginate": 0}, "No Pagination (Full Dump)")

# Test 4: Single Record by ID (To check if specific records are broken)
# Replace with a known student ID from your previous successful fetch
test_endpoint({"studentno": "201336526"}, "Single Student Search")