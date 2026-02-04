from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import List, Optional
import os
import sqlite3
from ai_to_sql import AIToSQLService, create_sample_database


class QueryRequest(BaseModel):
    question: str
    fix_errors: bool = True


class QueryResponse(BaseModel):
    success: bool
    question: str
    sql: Optional[str] = None
    result: Optional[List[dict]] = None
    columns: Optional[List[str]] = None
    row_count: Optional[int] = None
    error: Optional[str] = None
    attempts: Optional[int] = None


class SchemaResponse(BaseModel):
    tables: dict


app = FastAPI(title="AI Prompt-to-SQL API", version="1.0.0")

db_path = 'sample_database.db'
service = None


@app.on_event("startup")
async def startup_event():
    global service
    
    if not os.path.exists(db_path):
        create_sample_database(db_path)
    
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY environment variable is required")
    
    service = AIToSQLService(db_path, api_key)


@app.on_event("shutdown")
async def shutdown_event():
    if service:
        service.close()


@app.get("/", response_class=HTMLResponse)
async def get_ui():
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>AI Prompt-to-SQL</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                max-width: 1200px;
                margin: 0 auto;
                padding: 20px;
                background-color: #f5f5f5;
            }
            .container {
                background: white;
                padding: 30px;
                border-radius: 10px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            h1 {
                color: #333;
                text-align: center;
                margin-bottom: 30px;
            }
            .chat-container {
                display: flex;
                flex-direction: column;
                gap: 20px;
            }
            .query-input {
                display: flex;
                gap: 10px;
            }
            input[type="text"] {
                flex: 1;
                padding: 12px;
                border: 2px solid #ddd;
                border-radius: 5px;
                font-size: 16px;
            }
            button {
                padding: 12px 20px;
                background: #007bff;
                color: white;
                border: none;
                border-radius: 5px;
                cursor: pointer;
                font-size: 16px;
            }
            button:hover {
                background: #0056b3;
            }
            button:disabled {
                background: #ccc;
                cursor: not-allowed;
            }
            .response {
                background: #f8f9fa;
                border-left: 4px solid #007bff;
                padding: 15px;
                border-radius: 5px;
                margin-top: 10px;
            }
            .error {
                border-left-color: #dc3545;
                background: #f8d7da;
            }
            .sql-code {
                background: #282c34;
                color: #abb2bf;
                padding: 15px;
                border-radius: 5px;
                font-family: 'Courier New', monospace;
                margin: 10px 0;
                overflow-x: auto;
            }
            .results-table {
                width: 100%;
                border-collapse: collapse;
                margin-top: 10px;
            }
            .results-table th,
            .results-table td {
                border: 1px solid #ddd;
                padding: 8px;
                text-align: left;
            }
            .results-table th {
                background: #f2f2f2;
                font-weight: bold;
            }
            .history {
                max-height: 400px;
                overflow-y: auto;
                border: 1px solid #ddd;
                border-radius: 5px;
                padding: 10px;
            }
            .schema-btn {
                background: #6c757d;
                margin-bottom: 20px;
            }
            .schema-modal {
                display: none;
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0,0,0,0.5);
                z-index: 1000;
            }
            .schema-content {
                background: white;
                margin: 50px auto;
                padding: 20px;
                width: 80%;
                max-width: 800px;
                border-radius: 10px;
                max-height: 80vh;
                overflow-y: auto;
            }
            .close {
                float: right;
                font-size: 28px;
                cursor: pointer;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🤖 AI Prompt-to-SQL</h1>
            <p>Ask questions about the database in natural language and get SQL queries and results!</p>
            
            <button class="schema-btn" onclick="showSchema()">📊 View Database Schema</button>
            
            <div class="chat-container">
                <div id="history" class="history"></div>
                
                <div class="query-input">
                    <input type="text" id="questionInput" placeholder="Ask something like: Who are the top 5 customers?" onkeypress="handleKeyPress(event)">
                    <button onclick="askQuestion()" id="askBtn">Ask</button>
                    <button onclick="clearHistory()" style="background: #dc3545;">Clear</button>
                </div>
            </div>
        </div>
        
        <div id="schemaModal" class="schema-modal">
            <div class="schema-content">
                <span class="close" onclick="closeSchema()">&times;</span>
                <h2>Database Schema</h2>
                <div id="schemaContent"></div>
            </div>
        </div>
        
        <script>
            let queryCount = 0;
            
            async function askQuestion() {
                const input = document.getElementById('questionInput');
                const question = input.value.trim();
                
                if (!question) return;
                
                const btn = document.getElementById('askBtn');
                btn.disabled = true;
                btn.textContent = 'Thinking...';
                
                queryCount++;
                const queryId = 'query-' + queryCount;
                
                addQueryToHistory(question, queryId);
                input.value = '';
                
                try {
                    const response = await fetch('/ask', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({ question: question })
                    });
                    
                    const result = await response.json();
                    addResultToHistory(result, queryId);
                    
                } catch (error) {
                    addErrorToHistory('Network error: ' + error.message, queryId);
                } finally {
                    btn.disabled = false;
                    btn.textContent = 'Ask';
                }
            }
            
            function addQueryToHistory(question, queryId) {
                const history = document.getElementById('history');
                const queryDiv = document.createElement('div');
                queryDiv.id = queryId;
                queryDiv.className = 'response';
                queryDiv.innerHTML = `
                    <strong>🤔 You asked:</strong> ${question}
                    <div id="result-${queryId}" style="margin-top: 10px;"></div>
                `;
                history.appendChild(queryDiv);
                history.scrollTop = history.scrollHeight;
            }
            
            function addResultToHistory(result, queryId) {
                const resultDiv = document.getElementById('result-' + queryId);
                
                let html = '';
                
                if (result.success) {
                    html += `
                        <div class="sql-code">
                            <strong>🔍 Generated SQL (${result.attempts} ${result.attempts > 1 ? 'attempts' : 'attempt'}):</strong><br>
                            ${result.sql}
                        </div>
                        <strong>📊 Results (${result.row_count} rows):</strong>
                    `;
                    
                    if (result.row_count > 0) {
                        html += `
                            <table class="results-table">
                                <thead>
                                    <tr>
                                        ${result.columns.map(col => `<th>${col}</th>`).join('')}
                                    </tr>
                                </thead>
                                <tbody>
                                    ${result.result.slice(0, 10).map(row => 
                                        `<tr>${result.columns.map(col => `<td>${row[col] || ''}</td>`).join('')}</tr>`
                                    ).join('')}
                                </tbody>
                            </table>
                        `;
                        
                        if (result.row_count > 10) {
                            html += `<p><em>... and ${result.row_count - 10} more rows</em></p>`;
                        }
                    } else {
                        html += '<p><em>No results found</em></p>';
                    }
                } else {
                    resultDiv.classList.add('error');
                    html = `
                        <div class="sql-code">
                            <strong>🔍 Attempted SQL:</strong><br>
                            ${result.sql}
                        </div>
                        <strong>❌ Error:</strong> ${result.error}
                    `;
                }
                
                resultDiv.innerHTML = html;
            }
            
            function addErrorToHistory(error, queryId) {
                const resultDiv = document.getElementById('result-' + queryId);
                resultDiv.classList.add('error');
                resultDiv.innerHTML = `<strong>❌ Error:</strong> ${error}`;
            }
            
            function clearHistory() {
                document.getElementById('history').innerHTML = '';
                queryCount = 0;
            }
            
            function handleKeyPress(event) {
                if (event.key === 'Enter') {
                    askQuestion();
                }
            }
            
            async function showSchema() {
                try {
                    const response = await fetch('/schema');
                    const schema = await response.json();
                    
                    let html = '';
                    for (const [table, info] of Object.entries(schema)) {
                        html += `
                            <h3>📋 ${table}</h3>
                            <table class="results-table">
                                <thead>
                                    <tr>
                                        <th>Column</th>
                                        <th>Type</th>
                                        <th>Nullable</th>
                                        <th>Default</th>
                                        <th>Sample Values</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${info.columns.map(col => `
                                        <tr>
                                            <td>${col.name}</td>
                                            <td>${col.type}</td>
                                            <td>${col.nullable ? 'Yes' : 'No'}</td>
                                            <td>${col.default || ''}</td>
                                            <td>${(info.sample_data[col.name] || []).filter(v => v !== null).slice(0, 3).join(', ') || ''}</td>
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        `;
                    }
                    
                    document.getElementById('schemaContent').innerHTML = html;
                    document.getElementById('schemaModal').style.display = 'block';
                    
                } catch (error) {
                    alert('Error loading schema: ' + error.message);
                }
            }
            
            function closeSchema() {
                document.getElementById('schemaModal').style.display = 'none';
            }
            
            // Close modal when clicking outside
            window.onclick = function(event) {
                const modal = document.getElementById('schemaModal');
                if (event.target == modal) {
                    modal.style.display = 'none';
                }
            }
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@app.post("/ask", response_model=QueryResponse)
async def ask_question(request: QueryRequest):
    try:
        result = service.ask(request.question, request.fix_errors)
        return QueryResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/schema", response_model=SchemaResponse)
async def get_schema():
    try:
        schema = service.get_schema()
        return SchemaResponse(tables=schema)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/clear-history")
async def clear_history():
    try:
        service.clear_history()
        return {"message": "History cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    return {"status": "healthy", "database": os.path.exists(db_path)}


if __name__ == "__main__":
    import uvicorn
    
    if not os.getenv('OPENAI_API_KEY'):
        print("Error: Set OPENAI_API_KEY environment variable")
        exit(1)
    
    print("🚀 Starting AI Prompt-to-SQL server...")
    print("📊 Database will be created automatically")
    print("🌐 Open http://localhost:8000 in your browser")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)