import sqlite3
import os

DB_NAME = 'Computer-Store.db'

def setup_refined_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Enable Foreign Keys
    cursor.execute('PRAGMA foreign_keys = ON;')

    # Drop tables to ensure schema update
    tables = ['warranties', 'payments', 'order_items', 'orders', 'product_images', 'products', 'employees', 'customers', 'suppliers', 'categories']
    for t in tables: 
        cursor.execute(f"DROP TABLE IF EXISTS {t}")
        print(f"Dropped table {t}")

    # 1. Categories
    cursor.execute('''
    CREATE TABLE categories (
        category_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_name TEXT UNIQUE NOT NULL,
        description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 2. Suppliers
    cursor.execute('''
    CREATE TABLE suppliers (
        supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
        supplier_name TEXT UNIQUE NOT NULL,
        contact_name TEXT,
        email TEXT,
        phone TEXT,
        address TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 3. Products
    cursor.execute('''
    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku TEXT UNIQUE NOT NULL,
        brand TEXT NOT NULL,
        model TEXT NOT NULL,
        product_name TEXT NOT NULL,
        category_id INTEGER,
        supplier_id INTEGER,
        price REAL NOT NULL,
        stock_quantity INTEGER DEFAULT 0,
        specifications TEXT,
        status TEXT DEFAULT 'active' CHECK(status IN ('active', 'out_of_stock', 'discontinued')),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE SET NULL,
        FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE SET NULL
    )
    ''')

    # 4. Product Images
    cursor.execute('''
    CREATE TABLE product_images (
        image_id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        image_url TEXT NOT NULL,
        is_primary INTEGER DEFAULT 0 CHECK(is_primary IN (0, 1)),
        alt_text TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
    )
    ''')

    # 5. Customers
    cursor.execute('''
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        email TEXT UNIQUE,
        phone TEXT,
        address TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 6. Employees
    cursor.execute('''
    CREATE TABLE employees (
        employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        position TEXT,
        email TEXT UNIQUE,
        phone TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 7. Orders
    cursor.execute('''
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER,
        employee_id INTEGER,
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        total_amount REAL DEFAULT 0.0,
        order_status TEXT DEFAULT 'pending' CHECK(order_status IN ('pending', 'processing', 'shipped', 'delivered', 'cancelled')),
        payment_status TEXT DEFAULT 'unpaid' CHECK(payment_status IN ('unpaid', 'partially_paid', 'paid', 'refunded')),
        shipping_address TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE SET NULL,
        FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE SET NULL
    )
    ''')

    # 8. Order Items
    cursor.execute('''
    CREATE TABLE order_items (
        order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER,
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        subtotal REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE SET NULL
    )
    ''')

    # 9. Payments
    cursor.execute('''
    CREATE TABLE payments (
        payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        amount REAL NOT NULL,
        payment_method TEXT,
        payment_status TEXT DEFAULT 'completed',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
    )
    ''')

    # 10. Warranties
    cursor.execute('''
    CREATE TABLE warranties (
        warranty_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_item_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        customer_id INTEGER NOT NULL,
        start_date DATE NOT NULL,
        expiry_date DATE NOT NULL,
        warranty_status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (order_item_id) REFERENCES order_items(order_item_id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
    )
    ''')

    # --- Triggers ---
    
    # Trigger for created_at and updated_at
    id_map = {
        'categories': 'category_id', 'suppliers': 'supplier_id', 'products': 'product_id',
        'product_images': 'image_id', 'customers': 'customer_id', 'employees': 'employee_id',
        'orders': 'order_id', 'order_items': 'order_item_id', 'payments': 'payment_id', 'warranties': 'warranty_id'
    }
    for table, id_col in id_map.items():
        # Drop existing trigger if it exists
        cursor.execute(f"DROP TRIGGER IF EXISTS update_{table}_timestamp")
        # Create AFTER UPDATE trigger for updated_at
        cursor.execute(f'''
        CREATE TRIGGER update_{table}_timestamp
        AFTER UPDATE ON {table}
        FOR EACH ROW
        BEGIN
            UPDATE {table} SET updated_at = CURRENT_TIMESTAMP WHERE {id_col} = OLD.{id_col};
        END;
        ''')
    
    # Trigger to reduce stock when an order_item is inserted
    cursor.execute("DROP TRIGGER IF EXISTS trg_reduce_stock_on_order")
    cursor.execute('''
    CREATE TRIGGER trg_reduce_stock_on_order
    AFTER INSERT ON order_items
    FOR EACH ROW
    BEGIN
        UPDATE products
        SET stock_quantity = stock_quantity - NEW.quantity
        WHERE product_id = NEW.product_id;
    END;
    ''')

    # Trigger to update product status based on stock_quantity
    cursor.execute("DROP TRIGGER IF EXISTS trg_update_product_status_after_stock_change")
    cursor.execute('''
    CREATE TRIGGER trg_update_product_status_after_stock_change
    AFTER UPDATE OF stock_quantity ON products
    FOR EACH ROW
    WHEN NEW.status != 'discontinued' -- Do not override discontinued status
    BEGIN
        -- Set to out_of_stock if quantity drops to 0 or less and is currently active
        UPDATE products
        SET status = 'out_of_stock'
        WHERE product_id = NEW.product_id
          AND NEW.stock_quantity <= 0
          AND OLD.status = 'active';

        -- Set to active if quantity becomes positive and was out_of_stock
        UPDATE products
        SET status = 'active'
        WHERE product_id = NEW.product_id
          AND NEW.stock_quantity > 0
          AND OLD.status = 'out_of_stock';
    END;
    ''')

    conn.commit()
    conn.close()
    print("Database schema successfully updated with automatic stock-based status triggers.")

if __name__ == "__main__":
    setup_refined_db()
