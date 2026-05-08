import sqlite3
import os
import shutil # For copying files/directories

SOURCE_DB = r"C:\Users\hw453\OneDrive\เดสก์ท็อป\Computer-Store-main\Computer-Store.db"
TARGET_DB = "Computer-Store.db"

SOURCE_UPLOADS_BASE = r"C:\Users\hw453\OneDrive\เดสก์ท็อป\Computer-Store-main\uploads\images\products"
TARGET_UPLOADS_BASE = r"static\uploads\products" # Relative to project root

def sync_data():
    if not os.path.exists(SOURCE_DB):
        print(f"Source database not found at {SOURCE_DB}")
        return

    src_conn = sqlite3.connect(SOURCE_DB)
    src_conn.row_factory = sqlite3.Row # Enable row factory for source for easier column access
    
    tgt_conn = sqlite3.connect(TARGET_DB)
    tgt_cursor = tgt_conn.cursor()

    tgt_cursor.execute('PRAGMA foreign_keys = OFF;')

    # Ensure tables are in dependency order
    tables_to_sync = ['categories', 'suppliers', 'products', 'customers', 'employees', 'orders', 'order_items', 'product_images']

    for table in tables_to_sync:
        print(f"Syncing table: {table}")
        
        src_cursor = src_conn.cursor() # New cursor for each table
        src_cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}'")
        if not src_cursor.fetchone():
            print(f"  Table {table} does not exist in source. Skipping.")
            continue

        tgt_cursor.execute(f"PRAGMA table_info({table})")
        tgt_cols_info = tgt_cursor.fetchall()
        tgt_col_names = [info[1] for info in tgt_cols_info]
        
        src_cursor.execute(f"PRAGMA table_info({table})")
        src_cols_info = src_cursor.fetchall()
        src_col_names = [info[1] for info in src_cols_info]

        # General approach for most tables
        if table not in ['products', 'product_images']: # Exclude products and product_images for special handling
            common_cols = [col for col in src_col_names if col in tgt_col_names]
            if not common_cols:
                print(f"  No common columns for {table}. Skipping.")
                continue

            col_names_str = ",".join(common_cols)
            src_cursor.execute(f"SELECT {col_names_str} FROM {table}")
            rows = src_cursor.fetchall() # These are sqlite3.Row objects now
            
            # Convert to list of tuples for executemany
            data_to_insert = [[row[col] for col in common_cols] for row in rows]

            tgt_cursor.execute(f"DELETE FROM {table}")
            placeholders = ",".join(["?"] * len(common_cols))
            tgt_cursor.executemany(f"INSERT INTO {table} ({col_names_str}) VALUES ({placeholders})", data_to_insert)
            print(f"  Inserted {len(rows)} records into {table}.")

        elif table == 'products':
            src_cursor.execute("SELECT * FROM products")
            rows = src_cursor.fetchall()
            
            new_rows = []
            for row in rows:
                # Map source columns to target columns
                new_row_dict = {col: None for col in tgt_col_names}
                
                # Copy existing common columns
                for col in [c for c in src_col_names if c in tgt_col_names]:
                    new_row_dict[col] = row[col]
                
                # Populate new columns (sku, brand, model, status)
                p_id = row['product_id']
                p_name = row['product_name']
                parts = p_name.split(' ', 1)
                brand = parts[0]
                model = parts[1] if len(parts) > 1 else p_name
                sku = f"SKU-{p_id:04d}"
                
                new_row_dict['sku'] = sku
                new_row_dict['brand'] = brand
                new_row_dict['model'] = model
                new_row_dict['status'] = 'active' # Default status on sync
                
                # Ensure all target columns are filled, handle missing ones from source
                insert_values = []
                for col in tgt_col_names:
                    if col in new_row_dict:
                        insert_values.append(new_row_dict[col])
                    elif col in ['created_at', 'updated_at']:
                        insert_values.append(None) # Let DB default for these
                    else:
                        insert_values.append(None) # Fallback for other missing columns
                        
                new_rows.append(tuple(insert_values))
            
            tgt_cursor.execute("DELETE FROM products")
            cols_str = ",".join(tgt_col_names)
            placeholders = ",".join(["?"] * len(tgt_col_names))
            tgt_cursor.executemany(f"INSERT INTO products ({cols_str}) VALUES ({placeholders})", new_rows)
            print(f"  Inserted {len(new_rows)} records into products with mapped fields.")

        elif table == 'product_images':
            # Specific handling for product_images
            src_cursor.execute("SELECT product_id, image_url, is_primary, alt_text FROM product_images ORDER BY product_id, image_id")
            rows = src_cursor.fetchall()
            
            new_image_records = []
            primary_image_set_for_product = set() # To track which product already has a primary image

            for row in rows:
                product_id = row['product_id']
                original_image_url = row['image_url']
                
                # Transform URL: /uploads/images/ -> /static/uploads/
                if original_image_url and '/uploads/images/' in original_image_url:
                    transformed_image_url = original_image_url.replace('/uploads/images/', '/static/uploads/')
                elif original_image_url and '/uploads/' in original_image_url:
                     transformed_image_url = original_image_url.replace('/uploads/', '/static/uploads/')
                else:
                    transformed_image_url = original_image_url

                # Determine is_primary: first image for a product gets is_primary = 1
                is_primary = 0
                if product_id not in primary_image_set_for_product:
                    is_primary = 1
                    primary_image_set_for_product.add(product_id)

                # Collect values for insertion into target's product_images
                new_image_records.append((
                    product_id, 
                    transformed_image_url, 
                    is_primary, 
                    row['alt_text'] if 'alt_text' in row.keys() else None
                ))

            # insert_cols: product_id, image_url, is_primary, alt_text
            insert_cols = ['product_id', 'image_url', 'is_primary', 'alt_text']
            insert_cols_str = ",".join(insert_cols)
            placeholders = ",".join(["?"] * len(insert_cols))

            tgt_cursor.execute("DELETE FROM product_images")
            tgt_cursor.executemany(f"INSERT INTO product_images ({insert_cols_str}) VALUES ({placeholders})", new_image_records)
            print(f"  Inserted {len(new_image_records)} records into product_images.")
    
    # --- Copy physical image files ---
    print(f"\nCopying image files from '{SOURCE_UPLOADS_BASE}' to '{TARGET_UPLOADS_BASE}'...")
    try:
        # Create target directory if it doesn't exist
        os.makedirs(TARGET_UPLOADS_BASE, exist_ok=True)
        # Copy contents (subdirectories and files)
        if os.path.exists(SOURCE_UPLOADS_BASE):
            for item in os.listdir(SOURCE_UPLOADS_BASE):
                s = os.path.join(SOURCE_UPLOADS_BASE, item)
                d = os.path.join(TARGET_UPLOADS_BASE, item)
                if os.path.isdir(s):
                    shutil.copytree(s, d, dirs_exist_ok=True)
                else:
                    shutil.copy2(s, d)
            print("  Image files copied successfully.")
        else:
            print(f"  Source uploads directory not found: {SOURCE_UPLOADS_BASE}")
    except Exception as e:
        print(f"  Error copying image files: {e}")

    tgt_conn.commit()
    tgt_cursor.execute('PRAGMA foreign_keys = ON;')
    src_conn.close()
    tgt_conn.close()
    print("Data synchronization completed.")

if __name__ == "__main__":
    sync_data()
