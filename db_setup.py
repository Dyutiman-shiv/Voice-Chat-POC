import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

# Database connection parameters loaded from .env
conn_params = {
    'dbname': os.environ.get('DB_NAME'),
    'user': os.environ.get('DB_USER'),
    'password': os.environ.get('DB_PASSWORD'),
    'host': os.environ.get('DB_HOST'),
    'port': os.environ.get('DB_PORT', '5432')
}

# Sample tables and data for voice queries
sql_script = """
-- Create sample tables for voice querying (prefix with 'voice_' to distinguish)
CREATE TABLE IF NOT EXISTS voice_products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category VARCHAR(50) NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS voice_customers (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    city VARCHAR(50),
    state VARCHAR(2),
    registration_date DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS voice_orders (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER REFERENCES voice_customers(id),
    order_date DATE NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);

-- Clear existing data if any
TRUNCATE voice_products, voice_customers CASCADE;
TRUNCATE voice_orders;

-- Insert sample data into Products
INSERT INTO voice_products (name, category, price, stock_quantity, description) VALUES
('Laptop X1', 'Electronics', 1299.99, 45, 'High-performance laptop with 16GB RAM'),
('Smartphone Pro', 'Electronics', 899.99, 120, 'Latest model with 128GB storage'),
('Coffee Maker', 'Kitchen', 69.99, 30, 'Programmable coffee maker with timer'),
('Running Shoes', 'Sports', 89.99, 75, 'Lightweight running shoes'),
('Office Chair', 'Furniture', 199.99, 25, 'Ergonomic office chair with lumbar support');

-- Insert sample data into Customers
INSERT INTO voice_customers (first_name, last_name, email, city, state, registration_date) VALUES
('John', 'Smith', 'john.smith@example.com', 'Chicago', 'IL', '2023-01-15'),
('Emily', 'Johnson', 'emily.j@example.com', 'New York', 'NY', '2023-02-20'),
('Michael', 'Brown', 'michael.b@example.com', 'Los Angeles', 'CA', '2023-03-10');

-- Insert sample data into Orders
INSERT INTO voice_orders (customer_id, order_date, total_amount, status) VALUES
(1, '2023-06-15', 1299.99, 'Completed'),
(2, '2023-06-20', 129.98, 'Processing'),
(3, '2023-07-05', 699.97, 'Shipped');
"""

# Connect and execute
try:
    conn = psycopg2.connect(**conn_params)
    conn.autocommit = True
    with conn.cursor() as cursor:
        cursor.execute(sql_script)
    print("SQL script executed successfully!")
except Exception as e:
    print(f"Error executing SQL script: {e}")
finally:
    if conn:
        conn.close()