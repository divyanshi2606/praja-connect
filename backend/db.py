import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from backend.config import DB_PATH


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS complaints (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                category TEXT NOT NULL,
                subject_name TEXT NOT NULL,
                location TEXT NOT NULL,
                complainant_name TEXT,
                complainant_phone TEXT,
                description TEXT NOT NULL,
                evidence_summary TEXT,
                authority_key TEXT NOT NULL,
                authority_name TEXT NOT NULL,
                portal_url TEXT NOT NULL,
                helpline TEXT NOT NULL,
                sla_days INTEGER NOT NULL,
                sla_due_date TEXT NOT NULL,
                formal_text_en TEXT NOT NULL,
                summary_te TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'DRAFT_READY',
                qr_data_url TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                module TEXT NOT NULL,
                action TEXT NOT NULL,
                payload_json TEXT
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def log_audit(module: str, action: str, payload: Optional[Dict[str, Any]] = None) -> None:
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO audit_logs (created_at, module, action, payload_json) VALUES (?, ?, ?, ?)",
            (
                datetime.now(timezone.utc).isoformat(),
                module,
                action,
                json.dumps(payload or {}, ensure_ascii=False),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def save_complaint(record: Dict[str, Any]) -> None:
    conn = get_conn()
    try:
        conn.execute(
            """
            INSERT INTO complaints (
                id, created_at, category, subject_name, location,
                complainant_name, complainant_phone, description, evidence_summary,
                authority_key, authority_name, portal_url, helpline,
                sla_days, sla_due_date, formal_text_en, summary_te, status, qr_data_url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"],
                record["created_at"],
                record["category"],
                record["subject_name"],
                record["location"],
                record.get("complainant_name", ""),
                record.get("complainant_phone", ""),
                record["description"],
                record.get("evidence_summary", ""),
                record["authority_key"],
                record["authority_name"],
                record["portal_url"],
                record["helpline"],
                record["sla_days"],
                record["sla_due_date"],
                record["formal_text_en"],
                record["summary_te"],
                record.get("status", "DRAFT_READY"),
                record.get("qr_data_url", ""),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def list_complaints(limit: int = 30) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM complaints ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_complaint(complaint_id: str) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_recent_audits(limit: int = 20) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT id, created_at, module, action FROM audit_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
