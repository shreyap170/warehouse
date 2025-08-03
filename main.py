from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import jwt
import bcrypt
import sqlite3
from datetime import datetime, timedelta
from enum import Enum

app = FastAPI(title="Warehouse Inventory Tracker", description="An inventory management system for tracking stock levels and transactions")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()
SECRET_KEY = "warehouse-secret-key-2024"
ALGORITHM = "HS256"

# Database setup
DATABASE = "warehouse.db"

def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Products table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            sku TEXT UNIQUE NOT NULL,
            category TEXT,
            unit_price REAL DEFAULT 0.0,
            current_stock INTEGER DEFAULT 0,
            min_stock_threshold INTEGER DEFAULT 10,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            transaction_type TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL,
            total_value REAL,
            notes TEXT,
            user_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products (id),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Create default admin user
    cursor.execute("SELECT id FROM users WHERE username = 'admin'")
    if not cursor.fetchone():
        admin_password = hash_password("admin123")
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("admin", "admin@warehouse.com", admin_password, "admin")
        )
    
    conn.commit()
    conn.close()

# Enums
class TransactionType(str, Enum):
    IN = "IN"
    OUT = "OUT"
    ADJUSTMENT = "ADJUSTMENT"

class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"

# Pydantic models
class UserCreate(BaseModel):
    username: str
    email: str
    password: str
    role: Optional[UserRole] = UserRole.USER

class UserLogin(BaseModel):
    username: str
    password: str

class ProductCreate(BaseModel):
    name: str
    description: Optional[str] = None
    sku: str
    category: Optional[str] = None
    unit_price: Optional[float] = 0.0
    current_stock: Optional[int] = 0
    min_stock_threshold: Optional[int] = 10

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    unit_price: Optional[float] = None
    min_stock_threshold: Optional[int] = None

class TransactionCreate(BaseModel):
    product_id: int
    transaction_type: TransactionType
    quantity: int
    unit_price: Optional[float] = None
    notes: Optional[str] = None

class Product(BaseModel):
    id: int
    name: str
    description: Optional[str]
    sku: str
    category: Optional[str]
    unit_price: float
    current_stock: int
    min_stock_threshold: int
    created_at: str
    updated_at: str

class Transaction(BaseModel):
    id: int
    product_id: int
    transaction_type: str
    quantity: int
    unit_price: Optional[float]
    total_value: Optional[float]
    notes: Optional[str]
    user_id: int
    created_at: str

class LowStockAlert(BaseModel):
    product_id: int
    product_name: str
    sku: str
    current_stock: int
    min_stock_threshold: int
    shortage: int

# Utility functions
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=24)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("sub")
        role: str = payload.get("role")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        return {"user_id": user_id, "role": role}
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

def require_admin(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

# Initialize database on startup
init_db()

# API Routes
@app.get("/")
async def root():
    return {
        "message": "Warehouse Inventory Tracker API",
        "version": "1.0.0",
        "features": [
            "Product management",
            "Stock tracking",
            "Transaction logging",
            "Low stock alerts",
            "User authentication"
        ]
    }

@app.post("/register", status_code=status.HTTP_201_CREATED)
async def register_user(user: UserCreate):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if user already exists
    cursor.execute("SELECT id FROM users WHERE username = ? OR email = ?", (user.username, user.email))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Username or email already registered")
    
    # Create new user
    hashed_password = hash_password(user.password)
    cursor.execute(
        "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
        (user.username, user.email, hashed_password, user.role.value)
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    
    return {"message": "User registered successfully", "user_id": user_id}

@app.post("/login")
async def login_user(user: UserLogin):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute("SELECT id, password_hash, role FROM users WHERE username = ?", (user.username,))
    result = cursor.fetchone()
    conn.close()
    
    if not result or not verify_password(user.password, result[1]):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    
    access_token = create_access_token(data={"sub": result[0], "role": result[2]})
    return {"access_token": access_token, "token_type": "bearer", "role": result[2]}

@app.get("/products", response_model=List[Product])
async def get_products(current_user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, name, description, sku, category, unit_price, current_stock, 
               min_stock_threshold, created_at, updated_at 
        FROM products ORDER BY name
    """)
    products = cursor.fetchall()
    conn.close()
    
    return [
        Product(
            id=p[0], name=p[1], description=p[2], sku=p[3], category=p[4],
            unit_price=p[5], current_stock=p[6], min_stock_threshold=p[7],
            created_at=p[8], updated_at=p[9]
        ) for p in products
    ]

@app.post("/products", response_model=Product, status_code=status.HTTP_201_CREATED)
async def create_product(product: ProductCreate, current_user: dict = Depends(require_admin)):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if SKU already exists
    cursor.execute("SELECT id FROM products WHERE sku = ?", (product.sku,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="SKU already exists")
    
    cursor.execute("""
        INSERT INTO products (name, description, sku, category, unit_price, current_stock, min_stock_threshold)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (product.name, product.description, product.sku, product.category, 
          product.unit_price, product.current_stock, product.min_stock_threshold))
    
    conn.commit()
    product_id = cursor.lastrowid
    
    cursor.execute("""
        SELECT id, name, description, sku, category, unit_price, current_stock, 
               min_stock_threshold, created_at, updated_at 
        FROM products WHERE id = ?
    """, (product_id,))
    created_product = cursor.fetchone()
    conn.close()
    
    return Product(
        id=created_product[0], name=created_product[1], description=created_product[2],
        sku=created_product[3], category=created_product[4], unit_price=created_product[5],
        current_stock=created_product[6], min_stock_threshold=created_product[7],
        created_at=created_product[8], updated_at=created_product[9]
    )

@app.get("/products/{product_id}", response_model=Product)
async def get_product(product_id: int, current_user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, name, description, sku, category, unit_price, current_stock, 
               min_stock_threshold, created_at, updated_at 
        FROM products WHERE id = ?
    """, (product_id,))
    product = cursor.fetchone()
    conn.close()
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    return Product(
        id=product[0], name=product[1], description=product[2], sku=product[3],
        category=product[4], unit_price=product[5], current_stock=product[6],
        min_stock_threshold=product[7], created_at=product[8], updated_at=product[9]
    )

@app.put("/products/{product_id}", response_model=Product)
async def update_product(product_id: int, product_update: ProductUpdate, current_user: dict = Depends(require_admin)):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if product exists
    cursor.execute("SELECT id FROM products WHERE id = ?", (product_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Product not found")
    
    # Update product
    update_fields = []
    update_values = []
    
    if product_update.name is not None:
        update_fields.append("name = ?")
        update_values.append(product_update.name)
    
    if product_update.description is not None:
        update_fields.append("description = ?")
        update_values.append(product_update.description)
    
    if product_update.category is not None:
        update_fields.append("category = ?")
        update_values.append(product_update.category)
    
    if product_update.unit_price is not None:
        update_fields.append("unit_price = ?")
        update_values.append(product_update.unit_price)
    
    if product_update.min_stock_threshold is not None:
        update_fields.append("min_stock_threshold = ?")
        update_values.append(product_update.min_stock_threshold)
    
    if update_fields:
        update_fields.append("updated_at = CURRENT_TIMESTAMP")
        update_values.append(product_id)
        
        cursor.execute(
            f"UPDATE products SET {', '.join(update_fields)} WHERE id = ?",
            update_values
        )
        conn.commit()
    
    # Get updated product
    cursor.execute("""
        SELECT id, name, description, sku, category, unit_price, current_stock, 
               min_stock_threshold, created_at, updated_at 
        FROM products WHERE id = ?
    """, (product_id,))
    updated_product = cursor.fetchone()
    conn.close()
    
    return Product(
        id=updated_product[0], name=updated_product[1], description=updated_product[2],
        sku=updated_product[3], category=updated_product[4], unit_price=updated_product[5],
        current_stock=updated_product[6], min_stock_threshold=updated_product[7],
        created_at=updated_product[8], updated_at=updated_product[9]
    )

@app.delete("/products/{product_id}")
async def delete_product(product_id: int, current_user: dict = Depends(require_admin)):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Product not found")
    
    conn.commit()
    conn.close()
    
    return {"message": "Product deleted successfully"}

@app.post("/transactions", response_model=Transaction, status_code=status.HTTP_201_CREATED)
async def create_transaction(transaction: TransactionCreate, current_user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if product exists
    cursor.execute("SELECT current_stock, unit_price FROM products WHERE id = ?", (transaction.product_id,))
    product_data = cursor.fetchone()
    if not product_data:
        conn.close()
        raise HTTPException(status_code=404, detail="Product not found")
    
    current_stock, product_unit_price = product_data
    
    # Calculate new stock level
    if transaction.transaction_type == TransactionType.IN:
        new_stock = current_stock + transaction.quantity
    elif transaction.transaction_type == TransactionType.OUT:
        if current_stock < transaction.quantity:
            conn.close()
            raise HTTPException(status_code=400, detail="Insufficient stock")
        new_stock = current_stock - transaction.quantity
    else:  # ADJUSTMENT
        new_stock = transaction.quantity
    
    # Use provided unit price or product's unit price
    unit_price = transaction.unit_price if transaction.unit_price is not None else product_unit_price
    total_value = unit_price * transaction.quantity
    
    # Create transaction record
    cursor.execute("""
        INSERT INTO transactions (product_id, transaction_type, quantity, unit_price, total_value, notes, user_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (transaction.product_id, transaction.transaction_type.value, transaction.quantity,
          unit_price, total_value, transaction.notes, current_user["user_id"]))
    
    transaction_id = cursor.lastrowid
    
    # Update product stock
    cursor.execute(
        "UPDATE products SET current_stock = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (new_stock, transaction.product_id)
    )
    
    conn.commit()
    
    # Get created transaction
    cursor.execute("""
        SELECT id, product_id, transaction_type, quantity, unit_price, total_value, notes, user_id, created_at
        FROM transactions WHERE id = ?
    """, (transaction_id,))
    created_transaction = cursor.fetchone()
    conn.close()
    
    return Transaction(
        id=created_transaction[0], product_id=created_transaction[1],
        transaction_type=created_transaction[2], quantity=created_transaction[3],
        unit_price=created_transaction[4], total_value=created_transaction[5],
        notes=created_transaction[6], user_id=created_transaction[7],
        created_at=created_transaction[8]
    )

@app.get("/transactions", response_model=List[Transaction])
async def get_transactions(current_user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, product_id, transaction_type, quantity, unit_price, total_value, notes, user_id, created_at
        FROM transactions ORDER BY created_at DESC
    """)
    transactions = cursor.fetchall()
    conn.close()
    
    return [
        Transaction(
            id=t[0], product_id=t[1], transaction_type=t[2], quantity=t[3],
            unit_price=t[4], total_value=t[5], notes=t[6], user_id=t[7], created_at=t[8]
        ) for t in transactions
    ]

@app.get("/alerts/low-stock", response_model=List[LowStockAlert])
async def get_low_stock_alerts(current_user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, name, sku, current_stock, min_stock_threshold
        FROM products 
        WHERE current_stock <= min_stock_threshold
        ORDER BY (current_stock - min_stock_threshold) ASC
    """)
    low_stock_products = cursor.fetchall()
    conn.close()
    
    return [
        LowStockAlert(
            product_id=p[0], product_name=p[1], sku=p[2],
            current_stock=p[3], min_stock_threshold=p[4],
            shortage=p[4] - p[3]
        ) for p in low_stock_products
    ]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)

