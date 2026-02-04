import sqlite3
import json
import re
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import pandas as pd
from openai import OpenAI


class DatabaseSchema:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.schema = {}
        self._extract_schema()
    
    def _extract_schema(self):
        cursor = self.conn.cursor()
        
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        for table in tables:
            table_name = table[0]
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            
            self.schema[table_name] = {
                'columns': [],
                'sample_data': {}
            }
            
            for col in columns:
                col_name = col[1]
                col_type = col[2]
                nullable = not col[3]
                default_val = col[4]
                
                self.schema[table_name]['columns'].append({
                    'name': col_name,
                    'type': col_type,
                    'nullable': nullable,
                    'default': default_val
                })
                
                cursor.execute(f"SELECT {col_name} FROM {table_name} LIMIT 3")
                sample_values = cursor.fetchall()
                self.schema[table_name]['sample_data'][col_name] = [v[0] for v in sample_values]
        
        cursor.close()
    
    def get_schema_prompt(self) -> str:
        schema_text = "Database Schema:\n\n"
        
        for table_name, table_info in self.schema.items():
            schema_text += f"Table: {table_name}\n"
            schema_text += "Columns:\n"
            
            for col in table_info['columns']:
                schema_text += f"  - {col['name']} ({col['type']})"
                if not col['nullable']:
                    schema_text += " NOT NULL"
                if col['default']:
                    schema_text += f" DEFAULT {col['default']}"
                schema_text += "\n"
                
                samples = table_info['sample_data'][col['name']]
                if samples and any(s is not None for s in samples):
                    clean_samples = [str(s) if s is not None else 'NULL' for s in samples]
                    schema_text += f"    Sample values: {', '.join(clean_samples)}\n"
            
            schema_text += "\n"
        
        cursor = self.conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [t[0] for t in cursor.fetchall()]
        
        if len(tables) > 1:
            schema_text += "Foreign Key Relationships (based on column names):\n"
            for i, table1 in enumerate(tables):
                for table2 in tables[i+1:]:
                    cols1 = [col['name'] for col in self.schema[table1]['columns']]
                    cols2 = [col['name'] for col in self.schema[table2]['columns']]
                    
                    common_cols = set(cols1) & set(cols2)
                    if common_cols:
                        schema_text += f"  - {table1} and {table2} may be joined on: {', '.join(common_cols)}\n"
        
        cursor.close()
        return schema_text
    
    def close(self):
        self.conn.close()


class SQLSafetyChecker:
    DANGEROUS_KEYWORDS = [
        'DROP', 'DELETE', 'UPDATE', 'INSERT', 'CREATE', 'ALTER',
        'TRUNCATE', 'REPLACE', 'MERGE', 'GRANT', 'REVOKE', 'EXEC',
        'EXECUTE', 'UNION', 'ATTACH', 'DETACH', 'PRAGMA', 'VACUUM'
    ]
    
    WRITE_OPERATIONS = [
        'INSERT', 'UPDATE', 'DELETE', 'DROP', 'CREATE', 'ALTER',
        'TRUNCATE', 'REPLACE'
    ]
    
    def __init__(self, allow_joins: bool = True):
        self.allow_joins = allow_joins
    
    def is_safe_query(self, query: str) -> Tuple[bool, str]:
        query_upper = query.upper().strip()
        
        if not query_upper.startswith('SELECT') and not query_upper.startswith('WITH'):
            return False, "Query must start with SELECT or WITH"
        
        for keyword in self.DANGEROUS_KEYWORDS:
            if re.search(r'\b' + keyword + r'\b', query_upper):
                if keyword in self.WRITE_OPERATIONS:
                    return False, f"Write operation '{keyword}' is not allowed"
                elif not self.allow_joins and keyword == 'UNION':
                    return False, "UNION queries are not allowed"
        
        if '; --' in query_upper:
            return False, "Multiple statements are not allowed"
        
        if query.count(';') > 1:
            return False, "Multiple statements are not allowed"
        
        return True, "Query appears safe"
    
    def sanitize_query(self, query: str) -> str:
        query = query.strip()
        query = re.sub(r';\s*--.*$', '', query, flags=re.MULTILINE)
        query = query.rstrip(';')
        return query


class AIQueryGenerator:
    def __init__(self, api_key: str, model: str = "gpt-4"):
        self.client = OpenAI(api_key=api_key)
        self.model = model
    
    def generate_sql(self, question: str, schema_prompt: str, previous_context: List[Dict] = None) -> str:
        system_prompt = """You are an expert SQL assistant. Convert natural language questions into SQL queries.

Rules:
1. Generate only valid SQLite SQL
2. Use proper table and column names from the schema
3. Only use SELECT queries - no modifications allowed
4. Handle JOINs properly when questions involve multiple tables
5. Use appropriate WHERE clauses for filtering
6. Use GROUP BY and HAVING for aggregations
7. Use ORDER BY for sorting results
8. Use LIMIT to restrict large result sets when appropriate
9. Handle NULL values properly with IS NULL / IS NOT NULL
10. Use proper date/time functions if needed
11. Always provide the SQL query only, no explanations

Return only the SQL query, nothing else."""

        context_info = ""
        if previous_context:
            context_info = "Previous conversation context:\n"
            for turn in previous_context[-3:]:
                context_info += f"Q: {turn['question']}\nSQL: {turn['sql']}\n\n"
            context_info += "\nNow answer:\n"
        
        user_prompt = f"""{context_info}{schema_prompt}

Question: {question}

Generate the SQL query for this question:"""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1,
            max_tokens=500
        )
        
        return response.choices[0].message.content.strip()
    
    def fix_sql_error(self, original_question: str, original_sql: str, error_message: str, schema_prompt: str) -> str:
        system_prompt = """You are a SQL expert. Fix SQL errors based on error messages.

Rules:
1. Analyze the error and fix the specific issue
2. Keep the original intent of the query
3. Ensure the fix addresses the reported error
4. Return only the corrected SQL query
5. Make sure it's still a valid SELECT query for SQLite"""

        user_prompt = f"""{schema_prompt}

Original Question: {original_question}
Original SQL: {original_sql}
Error Message: {error_message}

Provide the corrected SQL query:"""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1,
            max_tokens=500
        )
        
        return response.choices[0].message.content.strip()


class SQLExecutor:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.safety_checker = SQLSafetyChecker()
    
    def execute_query(self, query: str) -> Dict[str, Any]:
        is_safe, safety_message = self.safety_checker.is_safe_query(query)
        
        if not is_safe:
            return {
                'success': False,
                'error': f"Safety check failed: {safety_message}",
                'query': query
            }
        
        try:
            query = self.safety_checker.sanitize_query(query)
            
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            
            cursor = conn.cursor()
            cursor.execute(query)
            
            rows = cursor.fetchall()
            columns = [description[0] for description in cursor.description] if cursor.description else []
            
            results = []
            for row in rows:
                results.append(dict(row))
            
            cursor.close()
            conn.close()
            
            return {
                'success': True,
                'data': results,
                'columns': columns,
                'row_count': len(results),
                'query': query
            }
            
        except sqlite3.Error as e:
            return {
                'success': False,
                'error': str(e),
                'query': query,
                'error_type': 'sqlite_error'
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'query': query,
                'error_type': 'general_error'
            }
    
    def get_execution_plan(self, query: str) -> Dict[str, Any]:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(f"EXPLAIN QUERY PLAN {query}")
            plan = cursor.fetchall()
            cursor.close()
            conn.close()
            
            return {
                'success': True,
                'plan': [dict(row) for row in plan]
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }


class AIToSQLService:
    def __init__(self, db_path: str, openai_api_key: str, model: str = "gpt-4"):
        self.db_schema = DatabaseSchema(db_path)
        self.query_generator = AIQueryGenerator(openai_api_key, model)
        self.executor = SQLExecutor(db_path)
        self.conversation_history = []
    
    def ask(self, question: str, fix_errors: bool = True, max_retries: int = 2) -> Dict[str, Any]:
        try:
            schema_prompt = self.db_schema.get_schema_prompt()
            
            sql_query = self.query_generator.generate_sql(
                question, 
                schema_prompt, 
                self.conversation_history
            )
            
            for attempt in range(max_retries + 1):
                result = self.executor.execute_query(sql_query)
                
                if result['success']:
                    self.conversation_history.append({
                        'question': question,
                        'sql': sql_query,
                        'result': result['data'][:10]
                    })
                    
                    return {
                        'success': True,
                        'question': question,
                        'sql': sql_query,
                        'result': result['data'],
                        'columns': result['columns'],
                        'row_count': result['row_count'],
                        'attempts': attempt + 1
                    }
                
                if not fix_errors or attempt == max_retries:
                    return {
                        'success': False,
                        'question': question,
                        'sql': sql_query,
                        'error': result['error'],
                        'attempts': attempt + 1
                    }
                
                if result.get('error_type') == 'sqlite_error':
                    fixed_sql = self.query_generator.fix_sql_error(
                        question, 
                        sql_query, 
                        result['error'], 
                        schema_prompt
                    )
                    sql_query = fixed_sql
            
        except Exception as e:
            return {
                'success': False,
                'question': question,
                'error': str(e),
                'error_type': 'service_error'
            }
    
    def get_schema(self) -> Dict[str, Any]:
        return self.db_schema.schema
    
    def clear_history(self):
        self.conversation_history = []
    
    def close(self):
        self.db_schema.close()


def create_sample_database(db_path: str):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            city TEXT,
            country TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            stock_quantity INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            order_date DATETIME DEFAULT CURRENT_TIMESTAMP,
            total_amount REAL NOT NULL,
            status TEXT DEFAULT 'pending',
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        )
    """)
    
    cursor.execute("""
        CREATE TABLE order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            total_price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)
    
    customers_data = [
        ('John Doe', 'john@example.com', '555-1234', 'New York', 'USA'),
        ('Jane Smith', 'jane@example.com', '555-5678', 'Los Angeles', 'USA'),
        ('Bob Johnson', 'bob@example.com', '555-9012', 'Chicago', 'USA'),
        ('Alice Brown', 'alice@example.com', '555-3456', 'Houston', 'USA'),
        ('Charlie Wilson', 'charlie@example.com', '555-7890', 'Phoenix', 'USA')
    ]
    
    cursor.executemany(
        "INSERT INTO customers (name, email, phone, city, country) VALUES (?, ?, ?, ?, ?)",
        customers_data
    )
    
    products_data = [
        ('Laptop', 'Electronics', 999.99, 50),
        ('Smartphone', 'Electronics', 699.99, 100),
        ('Headphones', 'Electronics', 199.99, 75),
        ('Coffee Maker', 'Appliances', 79.99, 30),
        ('Desk Chair', 'Furniture', 299.99, 20),
        ('Book', 'Books', 14.99, 200),
        ('T-Shirt', 'Clothing', 24.99, 150),
        ('Running Shoes', 'Sports', 89.99, 60)
    ]
    
    cursor.executemany(
        "INSERT INTO products (name, category, price, stock_quantity) VALUES (?, ?, ?, ?)",
        products_data
    )
    
    orders_data = [
        (1, '2024-01-15 10:30:00', 1199.98, 'completed'),
        (2, '2024-01-16 14:20:00', 199.99, 'completed'),
        (3, '2024-01-17 09:15:00', 374.97, 'pending'),
        (1, '2024-01-18 16:45:00', 89.99, 'completed'),
        (4, '2024-01-19 11:00:00', 299.99, 'shipped'),
        (5, '2024-01-20 13:30:00', 149.98, 'pending')
    ]
    
    cursor.executemany(
        "INSERT INTO orders (customer_id, order_date, total_amount, status) VALUES (?, ?, ?, ?)",
        orders_data
    )
    
    order_items_data = [
        (1, 1, 1, 999.99, 999.99),
        (1, 2, 1, 199.99, 199.99),
        (2, 3, 2, 189.99, 379.97),
        (3, 1, 1, 89.99, 89.99),
        (4, 4, 1, 299.99, 299.99),
        (5, 5, 3, 24.99, 74.97),
        (6, 7, 2, 89.99, 179.98),
        (6, 8, 1, 14.99, 14.99)
    ]
    
    cursor.executemany(
        "INSERT INTO order_items (order_id, product_id, quantity, unit_price, total_price) VALUES (?, ?, ?, ?, ?)",
        order_items_data
    )
    
    conn.commit()
    conn.close()


def main():
    import os
    
    if not os.getenv('OPENAI_API_KEY'):
        print("Error: OPENAI_API_KEY environment variable is required")
        return
    
    db_path = 'sample_database.db'
    create_sample_database(db_path)
    
    service = AIToSQLService(db_path, os.getenv('OPENAI_API_KEY'))
    
    test_questions = [
        "Who are the top 5 customers by order amount?",
        "What are the most expensive products?",
        "Show me all orders from New York",
        "How many products are in each category?",
        "What is the average order value?",
        "Find customers who haven't ordered recently"
    ]
    
    for question in test_questions:
        print(f"\n{'='*60}")
        print(f"Question: {question}")
        print(f"{'='*60}")
        
        result = service.ask(question)
        
        if result['success']:
            print(f"SQL: {result['sql']}")
            print(f"Results ({result['row_count']} rows):")
            
            for row in result['result'][:5]:
                print(f"  {row}")
            
            if result['row_count'] > 5:
                print(f"  ... and {result['row_count'] - 5} more rows")
        else:
            print(f"Error: {result['error']}")
    
    service.close()
    
    if os.path.exists(db_path):
        os.remove(db_path)


if __name__ == '__main__':
    main()
