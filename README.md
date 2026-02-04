# AI-Prompt-to-SQL: Natural Language Database Queries
**An intelligent utility that converts human language into executable SQL statements.**

## Project Philosophy
**AI-Prompt-to-SQL** democratizes data access by allowing non-technical users to query databases using plain English. It showcases the power of **LLM Prompt Engineering** and the integration of AI within traditional backend architectures to automate complex coding tasks.

## Key Features
- **Prompt Translation**: Converts vague natural language into precise, optimized SQL.
- **Schema Awareness**: Intelligently maps column names and table structures from provided schema metadata.
- **Multi-Interface**: Access via a RESTful API server or a direct CLI tool.
- **Safe Execution**: Provides a "dry run" mode to preview SQL before running it against a target database.

## Tech Stack
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

- **Python**: NLP logic and database abstraction.
- **OpenAI/Anthropic APIs**: Powering the language-to-SQL engine.
- **FastAPI**: Providing a high-performance web endpoint for integrations.

## How I Built This / Challenges

### Schema Mapping Logic
The hardest part was ensuring the AI didn't hallucinate column names. I implemented a schema-injection layer that feeds the exact database structure into the prompt context.

### SQL Sanitization
Bridging AI and databases requires strict security. I implemented basic validation layers to ensure generated SQL follows read-only or safe-execution patterns where necessary.

## Quick Start

### Prerequisites
- Python 3.8+
- Docker (optional)

### Installation & Run
```bash
# Clone the repository
git clone https://github.com/yourusername/antigravity-opencode.git
cd ai-prompt-to-sql

# Install dependencies
pip install -r requirements.txt

# Run the server
python server.py
```

### Usage
1. Send a POST request to `/query` with a natural language prompt.
2. Receive the generated SQL and optional execution results.
3. Or use `python cli.py --prompt "Show me all users from London"`

## Project Structure
```
ai-prompt-to-sql/
├── ai_to_sql.py     # Core translation logic
├── server.py        # API server
├── cli.py           # command-line interface
└── Dockerfile       # Containerization setup
```

## Contributing
Pull requests for supporting more SQL dialects (PostgreSQL, MySQL) are welcome.

---