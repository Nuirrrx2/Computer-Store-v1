import sqlite3
import os
from datetime import datetime, timedelta

DB_NAME = 'Computer-Store.db'

def create_database():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Enable foreign keys
    cursor.execute('PRAGMA foreign_keys = ON;')

    # 1. categories
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS categories (
        category_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_name TEXT NOT NULL,
        description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 2. suppliers
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS suppliers (
        supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
        supplier_name TEXT NOT NULL,
        contact_name TEXT,
        email TEXT,
        phone TEXT,
        address TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 3. products
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS products (
        product_id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_name TEXT NOT NULL,
        category_id INTEGER,
        supplier_id INTEGER,
        price REAL NOT NULL,
        stock_quantity INTEGER DEFAULT 0,
        specifications TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (category_id) REFERENCES categories(category_id),
        FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
    )
    ''')

    # 4. customers
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS customers (
        customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        email TEXT UNIQUE,
        phone TEXT,
        address TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 5. employees
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS employees (
        employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        position TEXT,
        email TEXT UNIQUE,
        phone TEXT,
        hire_date DATE DEFAULT CURRENT_DATE
    )
    ''')

    # 6. orders
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER,
        employee_id INTEGER,
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        total_amount REAL,
        status TEXT DEFAULT 'Pending',
        shipping_address TEXT,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
        FOREIGN KEY (employee_id) REFERENCES employees(employee_id)
    )
    ''')

    # 7. order_items
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS order_items (
        order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        product_id INTEGER,
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        subtotal REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
        FOREIGN KEY (product_id) REFERENCES products(product_id)
    )
    ''')

    # 8. payments
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS payments (
        payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        amount REAL NOT NULL,
        payment_method TEXT,
        payment_status TEXT DEFAULT 'Completed',
        FOREIGN KEY (order_id) REFERENCES orders(order_id)
    )
    ''')

    # 9. warranties
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS warranties (
        warranty_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_item_id INTEGER,
        product_id INTEGER,
        customer_id INTEGER,
        start_date DATE NOT NULL,
        expiry_date DATE NOT NULL,
        warranty_status TEXT DEFAULT 'Active',
        FOREIGN KEY (order_item_id) REFERENCES order_items(order_item_id),
        FOREIGN KEY (product_id) REFERENCES products(product_id),
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    )
    ''')

    # Mock Data
    
    # Categories
    categories = [
        ('Laptops', 'Portable computers'),
        ('Desktops', 'Workstation and Gaming PCs'),
        ('Monitors', 'Display screens'),
        ('Keyboards', 'Input devices'),
        ('Mice', 'Pointing devices'),
        ('Printers', 'Output devices'),
        ('Storage', 'HDDs and SSDs'),
        ('Components', 'CPUs, GPUs, Motherboards'),
        ('Networking', 'Routers and Switches'),
        ('Accessories', 'Cables and adapters')
    ]
    cursor.executemany('INSERT INTO categories (category_name, description) VALUES (?, ?)', categories)

    # Suppliers
    suppliers = [
        ('TechCorp', 'John Doe', 'john@techcorp.com', '021234567', 'Bangkok'),
        ('GlobalIT', 'Jane Smith', 'jane@globalit.com', '029876543', 'Chonburi'),
        ('MicroSystems', 'Bob Wilson', 'bob@microsys.com', '023334444', 'Rayong'),
        ('AlphaParts', 'Alice Brown', 'alice@alphaparts.com', '025556666', 'Bangkok'),
        ('DeltaHardware', 'Charlie Davis', 'charlie@delta.com', '027778888', 'Pathum Thani'),
        ('Z-Tech', 'Zoe Chen', 'zoe@ztech.com', '029990000', 'Samut Prakan'),
        ('PrimeComp', 'Peter Parker', 'peter@prime.com', '021112222', 'Bangkok'),
        ('NextGen', 'Nancy Drew', 'nancy@nextgen.com', '024445555', 'Nonthaburi'),
        ('EliteDevices', 'Ethan Hunt', 'ethan@elite.com', '026667777', 'Chiang Mai'),
        ('FutureSource', 'Frank Castle', 'frank@future.com', '028889999', 'Phuket')
    ]
    cursor.executemany('INSERT INTO suppliers (supplier_name, contact_name, email, phone, address) VALUES (?, ?, ?, ?, ?)', suppliers)

    # Products
    products = [
        ('MacBook Air M2', 1, 1, 34900, 20, '8GB RAM, 256GB SSD'),
        ('Dell XPS 15', 1, 2, 65000, 15, '16GB RAM, 512GB SSD'),
        ('Gaming PC RTX 4070', 2, 3, 45000, 10, 'i7-13700K, 32GB RAM'),
        ('LG 27GP850-B', 3, 4, 12900, 25, '27 inch, 1440p, 165Hz'),
        ('Logitech G Pro X', 4, 5, 4500, 50, 'Mechanical Blue Switch'),
        ('Razer DeathAdder V3', 5, 6, 3200, 40, '63g Ultra-lightweight'),
        ('Samsung 980 Pro 1TB', 7, 7, 3900, 60, 'NVMe Gen4 SSD'),
        ('Intel Core i9-14900K', 8, 8, 21000, 12, '24 Cores, 32 Threads'),
        ('ASUS ROG Strix B650', 8, 9, 8500, 18, 'AM5 Motherboard'),
        ('TP-Link Archer AX73', 9, 10, 4200, 30, 'Wi-Fi 6 Router')
    ]
    cursor.executemany('INSERT INTO products (product_name, category_id, supplier_id, price, stock_quantity, specifications) VALUES (?, ?, ?, ?, ?, ?)', products)

    # Customers
    customers = [
        ('Somsak', 'Jaidee', 'somsak@email.com', '0810000001', 'Bangkok'),
        ('Wichai', 'Raksit', 'wichai@email.com', '0810000002', 'Nonthaburi'),
        ('Malee', 'Srisai', 'malee@email.com', '0810000003', 'Pathum Thani'),
        ('Anan', 'Boonmee', 'anan@email.com', '0810000004', 'Bangkok'),
        ('Kanda', 'Deejai', 'kanda@email.com', '0810000005', 'Samut Prakan'),
        ('Prasert', 'Yimwan', 'prasert@email.com', '0810000006', 'Chonburi'),
        ('Suda', 'Saengtong', 'suda@email.com', '0810000007', 'Bangkok'),
        ('Mana', 'Klaหาญ', 'mana@email.com', '0810000008', 'Rayong'),
        ('Piti', 'Chujai', 'piti@email.com', '0810000009', 'Nakhon Pathom'),
        ('Chujai', 'Piti', 'chujai@email.com', '0810000010', 'Bangkok')
    ]
    cursor.executemany('INSERT INTO customers (first_name, last_name, email, phone, address) VALUES (?, ?, ?, ?, ?)', customers)

    # Employees
    employees = [
        ('Somchai', 'Munkong', 'Manager', 'somchai@store.com', '0910000001', '2023-01-01'),
        ('Siri', 'Porn', 'Sales', 'siri@store.com', '0910000002', '2023-02-01'),
        ('Kovit', 'Kla', 'Technician', 'kovit@store.com', '0910000003', '2023-03-01'),
        ('Amara', 'Dee', 'Sales', 'amara@store.com', '0910000004', '2023-04-01'),
        ('Boonma', 'Sook', 'Inventory', 'boonma@store.com', '0910000005', '2023-05-01'),
        ('Chai', 'Yot', 'Sales', 'chai@store.com', '0910000006', '2023-06-01'),
        ('Dara', 'Rai', 'Support', 'dara@store.com', '0910000007', '2023-07-01'),
        ('Ekkai', 'Siri', 'Sales', 'ekkai@store.com', '0910000008', '2023-08-01'),
        ('Fah', 'Sai', 'Technician', 'fah@store.com', '0910000009', '2023-09-01'),
        ('Geng', 'Glua', 'Sales', 'geng@store.com', '0910000010', '2023-10-01')
    ]
    cursor.executemany('INSERT INTO employees (first_name, last_name, position, email, phone, hire_date) VALUES (?, ?, ?, ?, ?, ?)', employees)

    # Orders
    orders = []
    for i in range(1, 11):
        orders.append((i, (i % 5) + 1, 35000 + (i * 1000), 'Completed', 'Address ' + str(i)))
    cursor.executemany('INSERT INTO orders (customer_id, employee_id, total_amount, status, shipping_address) VALUES (?, ?, ?, ?, ?)', orders)

    # Order Items
    order_items = []
    for i in range(1, 11):
        order_items.append((i, i, 1, 34900, 34900))
    cursor.executemany('INSERT INTO order_items (order_id, product_id, quantity, unit_price, subtotal) VALUES (?, ?, ?, ?, ?)', order_items)

    # Payments
    payments = []
    for i in range(1, 11):
        payments.append((i, 35000 + (i * 1000), 'Credit Card', 'Completed'))
    cursor.executemany('INSERT INTO payments (order_id, amount, payment_method, payment_status) VALUES (?, ?, ?, ?)', payments)

    # Warranties
    warranties = []
    for i in range(1, 11):
        start_date = datetime.now().date()
        expiry_date = start_date + timedelta(days=365)
        warranties.append((i, i, i, start_date, expiry_date, 'Active'))
    cursor.executemany('INSERT INTO warranties (order_item_id, product_id, customer_id, start_date, expiry_date, warranty_status) VALUES (?, ?, ?, ?, ?, ?)', warranties)

    conn.commit()
    conn.close()
    print("Database created and mock data inserted successfully.")

if __name__ == "__main__":
    create_database()
