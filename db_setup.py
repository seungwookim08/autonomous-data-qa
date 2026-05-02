import sqlite3
import random
from datetime import datetime, timedelta

def setup_db(db_path="sandbox.db"):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create users table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        department TEXT,
        join_date DATE
    )
    ''')

    # Create sales table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_name TEXT NOT NULL,
        amount DECIMAL(10, 2) NOT NULL,
        sale_date DATE NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')

    # Clear existing data
    cursor.execute('DELETE FROM sales')
    cursor.execute('DELETE FROM users')

    # Insert dummy users
    departments = ['Engineering', 'Sales', 'Marketing', 'Support']
    users = [
        ('Alice Smith', 'alice@example.com'),
        ('Bob Jones', 'bob@example.com'),
        ('Charlie Brown', 'charlie@example.com'),
        ('Diana Prince', 'diana@example.com'),
        ('Evan Wright', 'evan@example.com')
    ]

    for name, email in users:
        dept = random.choice(departments)
        join_date = (datetime.now() - timedelta(days=random.randint(100, 1000))).strftime('%Y-%m-%d')
        cursor.execute(
            'INSERT INTO users (name, email, department, join_date) VALUES (?, ?, ?, ?)',
            (name, email, dept, join_date)
        )

    # Insert dummy sales
    products = ['Enterprise License', 'Cloud Storage', 'Support Package', 'Consulting']
    for _ in range(50):
        user_id = random.randint(1, len(users))
        product = random.choice(products)
        amount = round(random.uniform(100.0, 5000.0), 2)
        sale_date = (datetime.now() - timedelta(days=random.randint(1, 365))).strftime('%Y-%m-%d')
        cursor.execute(
            'INSERT INTO sales (user_id, product_name, amount, sale_date) VALUES (?, ?, ?, ?)',
            (user_id, product, amount, sale_date)
        )

    conn.commit()
    conn.close()
    print(f"Database successfully created and populated at {db_path}")

if __name__ == "__main__":
    setup_db()
