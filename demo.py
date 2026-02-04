import os
from ai_to_sql import AIToSQLService, create_sample_database


def demo_examples():
    """Run a demonstration of the AI-to-SQL service"""
    
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("❌ Error: OPENAI_API_KEY environment variable is required")
        return
    
    print("🚀 AI Prompt-to-SQL Demo")
    print("="*50)
    
    # Create sample database
    print("\n📊 Creating sample database...")
    db_path = 'demo_database.db'
    create_sample_database(db_path)
    
    # Initialize service
    print("🤖 Initializing AI service...")
    service = AIToSQLService(db_path, api_key)
    
    # Test questions
    demo_questions = [
        {
            'question': 'Who are the top 3 customers by total order amount?',
            'explanation': 'This query requires joining customers with orders and aggregating'
        },
        {
            'question': 'What are the most expensive products?',
            'explanation': 'Simple ORDER BY query on products table'
        },
        {
            'question': 'How many orders does each customer have?',
            'explanation': 'GROUP BY query with COUNT aggregation'
        },
        {
            'question': 'Show me all electronics products with price > 500',
            'explanation': 'WHERE clause with multiple conditions'
        },
        {
            'question': 'What is the average order value by month?',
            'explanation': 'Date aggregation with GROUP BY'
        }
    ]
    
    for i, demo in enumerate(demo_questions, 1):
        print(f"\n{i}. {demo['question']}")
        print(f"   💡 {demo['explanation']}")
        print("-" * 50)
        
        result = service.ask(demo['question'])
        
        if result['success']:
            print(f"✅ Generated SQL (attempt {result['attempts']}):")
            print(f"   {result['sql']}")
            
            print(f"\n📊 Results ({result['row_count']} rows):")
            if result['row_count'] > 0:
                headers = result['columns']
                print("   " + " | ".join(f"{h:<20}" for h in headers))
                print("   " + "-" * (len(headers) * 21 - 1))
                
                for row in result['result'][:5]:
                    values = [str(row.get(h, ''))[:20] for h in headers]
                    print("   " + " | ".join(f"{v:<20}" for v in values))
                
                if result['row_count'] > 5:
                    print(f"   ... and {result['row_count'] - 5} more rows")
            else:
                print("   (No results found)")
        else:
            print(f"❌ Error: {result['error']}")
        
        print()
    
    # Show schema
    print("\n📋 Database Schema:")
    schema = service.get_schema()
    for table in schema:
        print(f"\n📊 {table}: {len(schema[table]['columns'])} columns")
        for col in schema[table]['columns']:
            print(f"   - {col['name']} ({col['type']})")
    
    service.close()
    
    # Clean up
    if os.path.exists(db_path):
        os.remove(db_path)
    
    print(f"\n🎉 Demo completed! The AI successfully converted natural language to SQL queries.")


def performance_test():
    """Test performance and error handling"""
    
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("❌ Error: OPENAI_API_KEY environment variable is required")
        return
    
    print("⚡ Performance & Error Handling Test")
    print("="*50)
    
    db_path = 'perf_test.db'
    create_sample_database(db_path)
    service = AIToSQLService(db_path, api_key)
    
    # Test cases
    test_cases = [
        ('Basic query', 'SELECT * FROM customers LIMIT 5', True),
        ('Complex join', 'Find customers with multiple orders', True),
        ('Invalid column', 'SELECT non_existent_column FROM customers', False),
        ('Delete attempt', 'DELETE FROM customers', False),
        ('Drop table', 'DROP TABLE customers', False),
        ('Multiple statements', 'SELECT 1; DROP TABLE customers;', False),
    ]
    
    for name, question, should_succeed in test_cases:
        print(f"\n🧪 {name}")
        print(f"   Question: {question}")
        
        result = service.ask(question)
        
        if should_succeed:
            if result['success']:
                print(f"   ✅ Success as expected")
            else:
                print(f"   ⚠️  Unexpected failure: {result['error']}")
        else:
            if not result['success']:
                print(f"   ✅ Correctly blocked (safety)")
            else:
                print(f"   ⚠️  Unexpectedly succeeded")
    
    service.close()
    if os.path.exists(db_path):
        os.remove(db_path)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='AI Prompt-to-SQL Demo')
    parser.add_argument('type', choices=['demo', 'performance'], 
                       help='Demo type: basic demo or performance test')
    
    args = parser.parse_args()
    
    if args.type == 'demo':
        demo_examples()
    elif args.type == 'performance':
        performance_test()


if __name__ == '__main__':
    main()
