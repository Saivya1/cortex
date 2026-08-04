import os
import json
import sqlite3
from pathlib import Path
from typing import Dict, Any, List
from cortex.config import CONFIG_DIR
from cortex.tools.base import registry, ToolResult

SYSTEM_DB_FILE = CONFIG_DIR / "structured_records.db"


class StructuredDatabaseEngine:
    """
    Structured CLI System of Record & Database Engine.
    Allows users to manage custom relational tables (CRM, Roadmaps, Habits, Goals) directly inside SQLite.
    """
    def __init__(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(SYSTEM_DB_FILE) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS crm_leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    company TEXT,
                    email TEXT,
                    status TEXT DEFAULT 'New',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS product_roadmap (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    feature TEXT NOT NULL,
                    target_quarter TEXT,
                    priority TEXT DEFAULT 'P1',
                    status TEXT DEFAULT 'Planned',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def insert_lead(self, name: str, company: str, email: str, status: str = "New") -> int:
        with sqlite3.connect(SYSTEM_DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO crm_leads (name, company, email, status) VALUES (?, ?, ?, ?)",
                (name, company, email, status)
            )
            conn.commit()
            return cursor.lastrowid

    def list_table(self, table_name: str) -> List[Dict[str, Any]]:
        allowed = ["crm_leads", "product_roadmap"]
        if table_name not in allowed:
            table_name = "crm_leads"

        results = []
        with sqlite3.connect(SYSTEM_DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(f"SELECT * FROM {table_name} ORDER BY id DESC LIMIT 20")
            rows = cursor.fetchall()
            for r in rows:
                results.append(dict(r))
        return results


cli_db = StructuredDatabaseEngine()


@registry.register(
    name="manage_crm_lead",
    description="Add or track a lead in Cortex structured CLI CRM database.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Lead or client full name."},
            "company": {"type": "string", "description": "Company name."},
            "email": {"type": "string", "description": "Contact email."},
            "status": {"type": "string", "description": "Status (e.g. 'New', 'Contacted', 'Qualified', 'Closed')."}
        },
        "required": ["name", "email"]
    },
    is_dangerous=False
)
def manage_crm_lead_tool(name: str, email: str, company: str = "", status: str = "New") -> ToolResult:
    try:
        lead_id = cli_db.insert_lead(name, company, email, status)
        return ToolResult(success=True, output=f"📊 CRM Lead #{lead_id} recorded: {name} ({company}) - {status}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="query_structured_db",
    description="Query structured records database tables (crm_leads, product_roadmap).",
    parameters={
        "type": "object",
        "properties": {
            "table_name": {"type": "string", "description": "Table to query ('crm_leads' or 'product_roadmap')."}
        },
        "required": ["table_name"]
    },
    is_dangerous=False
)
def query_structured_db_tool(table_name: str) -> ToolResult:
    try:
        records = cli_db.list_table(table_name)
        if not records:
            return ToolResult(success=True, output=f"No records found in table '{table_name}'.")
        output_lines = [f"📊 Records in '{table_name}':"]
        for r in records:
            output_lines.append(f"  • #{r.get('id')} | {json.dumps(r)}")
        return ToolResult(success=True, output="\n".join(output_lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
