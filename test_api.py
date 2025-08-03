import requests
import json

BASE_URL = "http://localhost:8002"

def test_api():
    print("Testing Warehouse Inventory Tracker API")
    print("=" * 50)
    
    # Test login with default admin
    print("\n1. Testing Admin Login")
    login_data = {
        "username": "admin",
        "password": "admin123"
    }
    
    response = requests.post(f"{BASE_URL}/login", json=login_data)
    print(f"Status: {response.status_code}")
    login_response = response.json()
    print(f"Response: {login_response}")
    
    if response.status_code == 200:
        token = login_response["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Test creating a product
        print("\n2. Testing Create Product")
        product_data = {
            "name": "Laptop Computer",
            "description": "High-performance laptop for office use",
            "sku": "LAP001",
            "category": "Electronics",
            "unit_price": 999.99,
            "current_stock": 50,
            "min_stock_threshold": 10
        }
        
        response = requests.post(f"{BASE_URL}/products", json=product_data, headers=headers)
        print(f"Status: {response.status_code}")
        create_response = response.json()
        print(f"Response: {create_response}")
        
        if response.status_code == 201:
            product_id = create_response["id"]
            
            # Test getting all products
            print("\n3. Testing Get All Products")
            response = requests.get(f"{BASE_URL}/products", headers=headers)
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            
            # Test getting specific product
            print(f"\n4. Testing Get Product {product_id}")
            response = requests.get(f"{BASE_URL}/products/{product_id}", headers=headers)
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            
            # Test creating a transaction (stock out)
            print(f"\n5. Testing Create Transaction (Stock Out)")
            transaction_data = {
                "product_id": product_id,
                "transaction_type": "OUT",
                "quantity": 45,
                "notes": "Sold to customer"
            }
            
            response = requests.post(f"{BASE_URL}/transactions", json=transaction_data, headers=headers)
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            
            # Test getting transactions
            print("\n6. Testing Get All Transactions")
            response = requests.get(f"{BASE_URL}/transactions", headers=headers)
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            
            # Test low stock alerts
            print("\n7. Testing Low Stock Alerts")
            response = requests.get(f"{BASE_URL}/alerts/low-stock", headers=headers)
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            
            # Test updating product
            print(f"\n8. Testing Update Product {product_id}")
            update_data = {
                "name": "Updated Laptop Computer",
                "min_stock_threshold": 15
            }
            
            response = requests.put(f"{BASE_URL}/products/{product_id}", json=update_data, headers=headers)
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            
            # Test creating stock in transaction
            print(f"\n9. Testing Create Transaction (Stock In)")
            transaction_data = {
                "product_id": product_id,
                "transaction_type": "IN",
                "quantity": 30,
                "unit_price": 950.00,
                "notes": "New stock received"
            }
            
            response = requests.post(f"{BASE_URL}/transactions", json=transaction_data, headers=headers)
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            
            # Test registering a new user
            print("\n10. Testing User Registration")
            register_data = {
                "username": "warehouse_user",
                "email": "user@warehouse.com",
                "password": "userpass123",
                "role": "user"
            }
            
            response = requests.post(f"{BASE_URL}/register", json=register_data)
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")

if __name__ == "__main__":
    try:
        test_api()
    except requests.exceptions.ConnectionError:
        print("Error: Could not connect to the API. Make sure the server is running on http://localhost:8002")
    except Exception as e:
        print(f"Error: {e}")

