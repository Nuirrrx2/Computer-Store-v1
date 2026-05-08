from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3
import os
import uuid
from datetime import datetime
from werkzeug.utils import secure_filename
from PIL import Image

app = Flask(__name__)
app.secret_key = 'computer-store-ultimate-key-2024'

# --- Configuration ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'Computer-Store.db')
UPLOAD_BASE = os.path.join(BASE_DIR, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}

os.makedirs(UPLOAD_BASE, exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON;')
    return conn

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def process_and_save_image(file, category_name):
    year = str(datetime.now().year)
    safe_category = secure_filename(category_name.lower())
    relative_path = os.path.join('products', safe_category, year)
    full_path = os.path.join(UPLOAD_BASE, relative_path)
    os.makedirs(full_path, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.webp"
    file_full_path = os.path.join(full_path, filename)
    img = Image.open(file)
    if img.mode in ("RGBA", "P"): img = img.convert("RGB")
    img.save(file_full_path, "WEBP", quality=85, optimize=True)
    return f"/static/uploads/{relative_path}/{filename}".replace('\\', '/')

# --- API FOR DYNAMIC UI ---
@app.route('/api/order/<int:id>')
def get_order_details(id):
    conn = get_db_connection()
    order = conn.execute('''
        SELECT o.*, c.first_name || ' ' || c.last_name as customer_name, e.first_name as employee_name
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN employees e ON o.employee_id = e.employee_id
        WHERE o.order_id = ?
    ''', (id,)).fetchone()
    
    items = conn.execute('''
        SELECT oi.*, p.product_name, p.sku, p.brand
        FROM order_items oi
        JOIN products p ON oi.product_id = p.product_id
        WHERE oi.order_id = ?
    ''', (id,)).fetchall()
    
    conn.close()
    if not order: return jsonify({'error': 'Order not found'}), 404
    
    return jsonify({
        'order': dict(order),
        'items': [dict(i) for i in items]
    })

# --- CORE ROUTES ---

@app.route('/')
def index():
    page = request.args.get('page', 'dashboard')
    search = request.args.get('search', '')
    cat_filter = request.args.get('category_id', '')
    current_page = int(request.args.get('p', 1))
    per_page = 8
    offset = (current_page - 1) * per_page

    conn = get_db_connection()
    categories = [dict(r) for row in [conn.execute('SELECT * FROM categories').fetchall()] for r in row]
    suppliers = [dict(r) for row in [conn.execute('SELECT * FROM suppliers').fetchall()] for r in row]
    customers = [dict(r) for row in [conn.execute('SELECT * FROM customers').fetchall()] for r in row]
    employees = [dict(r) for row in [conn.execute('SELECT * FROM employees').fetchall()] for r in row]

    data = {}
    
    if page == 'dashboard':
        # Enhanced query with Sold Count calculation
        query = '''
            SELECT p.*, c.category_name, pi.image_url, 
                   IFNULL((SELECT SUM(quantity) FROM order_items WHERE product_id = p.product_id), 0) as sold_count
            FROM products p
            LEFT JOIN categories c ON p.category_id = c.category_id
            LEFT JOIN product_images pi ON p.product_id = pi.product_id AND pi.is_primary = 1
            WHERE (p.product_name LIKE ? OR p.brand LIKE ? OR p.sku LIKE ?)
        '''
        params = [f'%{search}%', f'%{search}%', f'%{search}%']
        if cat_filter:
            query += ' AND p.category_id = ?'
            params.append(cat_filter)
        
        total_items = conn.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()[0]
        total_pages = (total_items + per_page - 1) // per_page
        query += ' ORDER BY p.created_at DESC LIMIT ? OFFSET ?'
        params.extend([per_page, offset])
        data['products'] = [dict(row) for row in conn.execute(query, params).fetchall()]
        data['pagination'] = {'current': current_page, 'total': total_pages, 'has_next': current_page < total_pages, 'has_prev': current_page > 1}

    elif page == 'orders':
        # Fetch Sales Orders with summary info
        query = '''
            SELECT o.*, c.first_name || ' ' || c.last_name as customer_name,
                   (SELECT COUNT(*) FROM order_items WHERE order_id = o.order_id) as item_count
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            ORDER BY o.order_date DESC
        '''
        data['list'] = [dict(row) for row in conn.execute(query).fetchall()]

    elif page == 'analytics':
        # 1. Revenue & Order Volume Breakdown
        data['total_paid'] = conn.execute("SELECT SUM(total_amount) FROM orders WHERE payment_status='paid'").fetchone()[0] or 0
        data['total_pending'] = conn.execute("SELECT SUM(total_amount) FROM orders WHERE payment_status != 'paid' AND order_status != 'cancelled'").fetchone()[0] or 0
        
        # 2. Monthly Trend: Combined Revenue and Order Volume
        data['monthly_sales'] = [dict(row) for row in conn.execute('''
            SELECT strftime('%Y-%m', order_date) as month, 
                   SUM(total_amount) as revenue,
                   COUNT(order_id) as order_count
            FROM orders 
            WHERE order_status != 'cancelled'
            GROUP BY month ORDER BY month ASC LIMIT 12
        ''').fetchall()]
        
        # 3. Category Intelligence: Total Revenue per Category (Excluding Cancelled)
        data['category_sales'] = [dict(row) for row in conn.execute('''
            SELECT c.category_name, SUM(oi.subtotal) as total
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.order_id
            JOIN products p ON oi.product_id = p.product_id
            JOIN categories c ON p.category_id = c.category_id
            WHERE o.order_status != 'cancelled'
            GROUP BY c.category_name ORDER BY total DESC
        ''').fetchall()]

        data['order_count'] = conn.execute("SELECT COUNT(*) FROM orders WHERE order_status != 'cancelled'").fetchone()[0]
        data['customer_count'] = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]

    elif page in ['categories', 'suppliers', 'customers', 'employees']:
        data['list'] = [dict(row) for row in conn.execute(f"SELECT * FROM {page}").fetchall()]

    conn.close()
    return render_template('index.html', page=page, data=data, categories=categories, suppliers=suppliers, customers=customers, employees=employees, search=search, cat_filter=cat_filter)

# --- SPECIALIZED ROUTES ---

@app.route('/order/pay/<int:id>', methods=['POST'])
def pay_order(id):
    conn = get_db_connection()
    try:
        method = request.form.get('payment_method', 'Cash')
        amount = conn.execute("SELECT total_amount FROM orders WHERE order_id = ?", (id,)).fetchone()[0]
        
        # 1. Update Order Status
        conn.execute("UPDATE orders SET payment_status = 'paid', order_status = 'processing' WHERE order_id = ?", (id,))
        # 2. Record Payment
        conn.execute("INSERT INTO payments (order_id, amount, payment_method, payment_status) VALUES (?, ?, ?, 'completed')", (id, amount, method))
        
        conn.commit()
        flash(f'Payment of ฿{amount:,.2f} recorded. Order #{id} is now PAID.', 'success')
    except Exception as e:
        flash(f'Payment Error: {str(e)}', 'error')
    finally:
        conn.close()
    return redirect(url_for('index', page='orders'))

# --- CRUD LOGIC ---

@app.route('/<table_name>/add', methods=['POST'])
def crud_add(table_name):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        d = request.form
        if table_name == 'products':
            cat = conn.execute('SELECT category_name FROM categories WHERE category_id = ?', (d.get('category_id'),)).fetchone()
            cat_name = cat['category_name'] if cat else 'uncategorized'
            
            sku = d.get('sku')
            if not sku:
                last_id_row = conn.execute('SELECT MAX(product_id) FROM products').fetchone()
                next_id = (last_id_row[0] or 0) + 1
                sku = f"SKU-{next_id:04d}"

            cursor.execute('''
                INSERT INTO products (sku, brand, model, product_name, category_id, supplier_id, price, stock_quantity, status, specifications)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (sku, d.get('brand'), d.get('model'), d.get('product_name'), d.get('category_id'), d.get('supplier_id'), d.get('price'), d.get('stock_quantity'), d.get('status'), d.get('specifications')))
            pid = cursor.lastrowid
            files = request.files.getlist('product_images')
            for i, f in enumerate(files):
                if f and allowed_file(f.filename):
                    url = process_and_save_image(f, cat_name)
                    cursor.execute('INSERT INTO product_images (product_id, image_url, is_primary) VALUES (?, ?, ?)', (pid, url, 1 if i == 0 else 0))
        elif table_name == 'categories': 
            cat_name = d.get('category_name')
            existing = conn.execute('SELECT category_id FROM categories WHERE category_name = ?', (cat_name,)).fetchone()
            if existing:
                flash(f'Error: Category "{cat_name}" already exists.', 'error')
                return redirect(url_for('index', page='categories'))
            cursor.execute('INSERT INTO categories (category_name, description) VALUES (?, ?)', (cat_name, d.get('description')))
        elif table_name == 'suppliers': 
            supplier_name = d.get('supplier_name')
            existing = conn.execute('SELECT supplier_id FROM suppliers WHERE supplier_name = ?', (supplier_name,)).fetchone()
            if existing:
                flash(f'Error: Supplier "{supplier_name}" already exists in the system.', 'error')
                return redirect(url_for('index', page='suppliers'))
            cursor.execute('INSERT INTO suppliers (supplier_name, contact_name, email, phone, address) VALUES (?, ?, ?, ?, ?)', (supplier_name, d.get('contact_name'), d.get('email'), d.get('phone'), d.get('address')))
        elif table_name == 'customers': 
            email = d.get('email')
            if email:
                existing = conn.execute('SELECT customer_id FROM customers WHERE email = ?', (email,)).fetchone()
                if existing:
                    flash(f'Error: Email "{email}" is already registered to another customer.', 'error')
                    return redirect(url_for('index', page='customers'))
            cursor.execute('INSERT INTO customers (first_name, last_name, email, phone, address) VALUES (?, ?, ?, ?, ?)', (d.get('first_name'), d.get('last_name'), email, d.get('phone'), d.get('address')))
        elif table_name == 'employees': 
            email = d.get('email')
            if email:
                existing = conn.execute('SELECT employee_id FROM employees WHERE email = ?', (email,)).fetchone()
                if existing:
                    flash(f'Error: Email "{email}" is already registered to another employee.', 'error')
                    return redirect(url_for('index', page='employees'))
            cursor.execute('INSERT INTO employees (first_name, last_name, position, email, phone) VALUES (?, ?, ?, ?, ?)', (d.get('first_name'), d.get('last_name'), d.get('position'), email, d.get('phone')))
        
        conn.commit()
        flash('Success: Registry updated.', 'success')
    except Exception as e: flash(f'Error: {str(e)}', 'error')
    finally: conn.close()
    return redirect(url_for('index', page=table_name if table_name != 'products' else 'dashboard'))

@app.route('/<table_name>/edit/<int:id>', methods=['POST'])
def crud_edit(table_name, id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        d = request.form
        print(f"DEBUG: Updating {table_name} ID {id} with status: {d.get('status')}")
        
        if table_name == 'products':
            # Ensure status is valid before update
            valid_statuses = ['active', 'out_of_stock', 'discontinued']
            status = d.get('status')
            if status not in valid_statuses:
                flash(f'Error: Status "{status}" is invalid. Use: {", ".join(valid_statuses)}', 'error')
                return redirect(url_for('index', page='dashboard'))

            # Prevent empty SKU during edit
            sku = d.get('sku')
            if not sku:
                existing_sku = conn.execute('SELECT sku FROM products WHERE product_id = ?', (id,)).fetchone()
                sku = existing_sku['sku'] if existing_sku else None

            cursor.execute('''
                UPDATE products 
                SET sku=?, brand=?, model=?, product_name=?, category_id=?, supplier_id=?, price=?, stock_quantity=?, status=?, specifications=? 
                WHERE product_id=?
            ''', (sku, d.get('brand'), d.get('model'), d.get('product_name'), 
                  d.get('category_id'), d.get('supplier_id'), d.get('price'), 
                  d.get('stock_quantity'), status, d.get('specifications'), id))
            
            # Handle Images
            files = request.files.getlist('product_images')
            if any(f.filename for f in files):
                cat = conn.execute('SELECT category_name FROM categories WHERE category_id = ?', (d.get('category_id'),)).fetchone()
                cat_name = cat['category_name'] if cat else 'uncategorized'
                cursor.execute('UPDATE product_images SET is_primary = 0 WHERE product_id = ?', (id,))
                for i, f in enumerate(files):
                    if f and allowed_file(f.filename):
                        url = process_and_save_image(f, cat_name)
                        cursor.execute('INSERT INTO product_images (product_id, image_url, is_primary) VALUES (?, ?, ?)', (id, url, 1 if i == 0 else 0))
        
        elif table_name == 'categories':
            cat_name = d.get('category_name')
            existing = conn.execute('SELECT category_id FROM categories WHERE category_name = ? AND category_id != ?', (cat_name, id)).fetchone()
            if existing:
                flash(f'Error: Category "{cat_name}" already exists.', 'error')
                return redirect(url_for('index', page='categories'))
            cursor.execute('UPDATE categories SET category_name=?, description=? WHERE category_id=?', (cat_name, d.get('description'), id))
        
        elif table_name == 'suppliers':
            supplier_name = d.get('supplier_name')
            existing = conn.execute('SELECT supplier_id FROM suppliers WHERE supplier_name = ? AND supplier_id != ?', (supplier_name, id)).fetchone()
            if existing:
                flash(f'Error: Cannot rename to "{supplier_name}". This supplier name is already in use.', 'error')
                return redirect(url_for('index', page='suppliers'))
            cursor.execute('UPDATE suppliers SET supplier_name=?, contact_name=?, email=?, phone=?, address=? WHERE supplier_id=?', (supplier_name, d.get('contact_name'), d.get('email'), d.get('phone'), d.get('address'), id))
        
        elif table_name == 'customers':
            cursor.execute('UPDATE customers SET first_name=?, last_name=?, email=?, phone=?, address=? WHERE customer_id=?', (d.get('first_name'), d.get('last_name'), d.get('email'), d.get('phone'), d.get('address'), id))
        
        elif table_name == 'employees':
            cursor.execute('UPDATE employees SET first_name=?, last_name=?, position=?, email=?, phone=? WHERE employee_id=?', (d.get('first_name'), d.get('last_name'), d.get('position'), d.get('email'), d.get('phone'), id))
        
        conn.commit()
        if cursor.rowcount > 0:
            flash(f'Success: {table_name[:-1] if not table_name.endswith("ies") else "category"} updated successfully.', 'success')
        else:
            flash(f'Warning: No changes made to {table_name} ID {id}.', 'error')
            
    except Exception as e:
        conn.rollback()
        flash(f'Update Error: {str(e)}', 'error')
        print(f"ERROR: {str(e)}")
    finally:
        conn.close()
    
    return redirect(url_for('index', page='dashboard' if table_name == 'products' else table_name))

@app.route('/<table_name>/delete/<int:id>')
def crud_delete(table_name, id):
    conn = get_db_connection()
    try:
        id_col = f"{table_name[:-1] if table_name.endswith('s') else table_name}_id"
        if table_name == 'categories': id_col = 'category_id'
        conn.execute(f"DELETE FROM {table_name} WHERE {id_col} = ?", (id,))
        conn.commit()
        flash('Record removed.', 'success')
    except Exception as e: flash(f'Error: {str(e)}', 'error')
    finally: conn.close()
    return redirect(url_for('index', page=table_name if table_name != 'products' else 'dashboard'))

if __name__ == '__main__':
    app.run(debug=True)
