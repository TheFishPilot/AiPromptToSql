import os
import sys
from ai_to_sql import AIToSQLService, create_sample_database


def interactive_cli():
    """Interactive command-line interface for testing"""
    
    if not os.getenv('OPENAI_API_KEY'):
        print("❌ Error: OPENAI_API_KEY environment variable is required")
        print("   Set it with: export OPENAI_API_KEY=your_key_here")
        return
    
    db_path = 'sample_database.db'
    
    print("🔧 Setting up database...")
    create_sample_database(db_path)
    
    print("🤖 Initializing AI-to-SQL service...")
    service = AIToSQLService(db_path, os.getenv('OPENAI_API_KEY'))
    
    print("\n" + "="*60)
    print("🎯 AI Prompt-to-SQL Interactive CLI")
    print("="*60)
    print("\n💡 Example questions you can ask:")
    print("  • Who are the top 5 customers by order amount?")
    print("  • What are the most expensive products?")
    print("  • Show me all orders from New York")
    print("  • How many products are in each category?")
    print("  • What is the average order value?")
    print("  • Find customers who ordered laptops")
    print("  • Show orders by status")
    print("  • Which customers placed multiple orders?")
    print("\n📊 Type 'schema' to see database schema")
    print("📝 Type 'history' to see conversation history")
    print("🗑️  Type 'clear' to clear history")
    print("❌ Type 'quit' or 'exit' to exit")
    print("="*60 + "\n")
    
    try:
        while True:
            try:
                question = input("🤔 Ask a question: ").strip()
                
                if not question:
                    continue
                
                if question.lower() in ['quit', 'exit', 'q']:
                    print("\n👋 Goodbye!")
                    break
                
                if question.lower() == 'schema':
                    print_schema(service.get_schema())
                    continue
                
                if question.lower() == 'history':
                    show_history(service.conversation_history)
                    continue
                
                if question.lower() == 'clear':
                    service.clear_history()
                    print("🗑️  History cleared!")
                    continue
                
                print(f"\n🔍 Processing: {question}")
                print("⏳ Thinking...")
                
                result = service.ask(question)
                
                if result['success']:
                    print(f"\n✅ Success! (Attempt {result['attempts']})")
                    print(f"\n📝 Generated SQL:")
                    print(f"   {result['sql']}")
                    
                    print(f"\n📊 Results ({result['row_count']} rows):")
                    
                    if result['row_count'] > 0:
                        headers = result['columns']
                        print("   " + " | ".join(f"{h:<15}" for h in headers))
                        print("   " + "-" * (len(headers) * 16 - 1))
                        
                        for row in result['result'][:10]:
                            values = [str(row.get(h, ''))[:15] for h in headers]
                            print("   " + " | ".join(f"{v:<15}" for v in values))
                        
                        if result['row_count'] > 10:
                            print(f"   ... and {result['row_count'] - 10} more rows")
                    else:
                        print("   (No results found)")
                    
                else:
                    print(f"\n❌ Error after {result['attempts']} attempt(s):")
                    print(f"   {result['error']}")
                    if result.get('sql'):
                        print(f"\n📝 Attempted SQL:")
                        print(f"   {result['sql']}")
                
                print("\n" + "-"*60 + "\n")
                
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye!")
                break
            except EOFError:
                print("\n\n👋 Goodbye!")
                break
                
    finally:
        service.close()
        if os.path.exists(db_path):
            os.remove(db_path)


def print_schema(schema):
    """Pretty print database schema"""
    print("\n📊 Database Schema:")
    print("="*50)
    
    for table_name, table_info in schema.items():
        print(f"\n📋 Table: {table_name}")
        print("-" * 30)
        print(f"{'Column':<20} {'Type':<15} {'Nullable':<8} {'Default':<15} {'Sample Values'}")
        print("-" * 80)
        
        for col in table_info['columns']:
            nullable = "Yes" if col['nullable'] else "No"
            default_val = str(col['default']) if col['default'] else ""
            samples = table_info['sample_data'][col['name']]
            sample_str = ", ".join(str(s) if s is not None else "NULL" for s in samples[:3])
            
            print(f"{col['name']:<20} {col['type']:<15} {nullable:<8} {default_val:<15} {sample_str}")
    
    print("\n" + "="*50 + "\n")


def show_history(history):
    """Display conversation history"""
    if not history:
        print("📝 No conversation history yet.")
        return
    
    print("\n📝 Conversation History:")
    print("="*60)
    
    for i, turn in enumerate(history, 1):
        print(f"\n{i}. ❓ Question: {turn['question']}")
        print(f"   📝 SQL: {turn['sql']}")
        
        if turn['result']:
            print(f"   📊 Sample results ({len(turn['result'])} shown):")
            for j, row in enumerate(turn['result'][:3], 1):
                print(f"      {j}. {dict(row)}")
    
    print("\n" + "="*60 + "\n")


def batch_test():
    """Run batch test with sample questions"""
    if not os.getenv('OPENAI_API_KEY'):
        print("❌ Error: OPENAI_API_KEY environment variable is required")
        return
    
    print("🧪 Running batch tests...")
    
    test_questions = [
        "Who are the top 5 customers by order amount?",
        "What are the most expensive products?",
        "Show me all orders from New York",
        "How many products are in each category?",
        "What is the average order value?",
        "Find customers who ordered laptops",
        "Show orders by status",
        "Which customers placed multiple orders?",
        "What is the total revenue?",
        "List all customers in the USA",
        "How many items are in each order?",
        "What products are out of stock?"
    ]
    
    db_path = 'sample_database.db'
    create_sample_database(db_path)
    
    service = AIToSQLService(db_path, os.getenv('OPENAI_API_KEY'))
    
    success_count = 0
    total_count = len(test_questions)
    
    for i, question in enumerate(test_questions, 1):
        print(f"\n{i}/{total_count}: {question}")
        print("-" * 40)
        
        result = service.ask(question)
        
        if result['success']:
            print(f"✅ Success (attempts: {result['attempts']})")
            print(f"📊 {result['row_count']} rows returned")
        else:
            print(f"❌ Failed: {result['error']}")
        
        success_count += result['success']
    
    print(f"\n📊 Test Results: {success_count}/{total_count} successful ({success_count/total_count*100:.1f}%)")
    
    service.close()
    if os.path.exists(db_path):
        os.remove(db_path)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='AI Prompt-to-SQL CLI')
    parser.add_argument('mode', choices=['interactive', 'batch', 'demo'], 
                       help='Run mode: interactive CLI, batch test, or demo')
    
    args = parser.parse_args()
    
    if args.mode == 'interactive':
        interactive_cli()
    elif args.mode == 'batch':
        batch_test()
    elif args.mode == 'demo':
        print("🌐 For the demo mode, run: python server.py")
        print("Then open http://localhost:8000 in your browser")


if __name__ == '__main__':
    main()