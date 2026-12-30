"""Kho SQLite cục bộ nhẹ (projects, sources, chunks, slides, versions, ai_runs, cache, artifacts, glossaries) — SPEC 14."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import get_config_dir


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_db_path(db_path: Optional[Path] = None) -> Path:
    if db_path is not None:
        path = Path(db_path)
    else:
        override = os.environ.get("IRS_DB_PATH", "").strip()
        path = Path(override).expanduser() if override else (get_config_dir() / "studio.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    mode TEXT NOT NULL,
    template_id TEXT NOT NULL,
    optimization_mode TEXT NOT NULL,
    creativity_level TEXT NOT NULL DEFAULT 'balanced',
    updated_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources (
    source_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    role TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 2,
    enabled INTEGER NOT NULL DEFAULT 1,
    meta_json TEXT NOT NULL,
    PRIMARY KEY (project_id, source_id)
);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    locator TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL,
    chars INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS slides (
    slide_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    archetype TEXT NOT NULL,
    title TEXT NOT NULL,
    edited INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (project_id, slide_id)
);

CREATE TABLE IF NOT EXISTS versions (
    version_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    label TEXT NOT NULL,
    created_at TEXT NOT NULL,
    slides_count INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_runs (
    run_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    model TEXT NOT NULL,
    user_prompt TEXT NOT NULL DEFAULT '',
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    cached_tokens INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    summary_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cache_entries (
    cache_key TEXT PRIMARY KEY,
    tier TEXT NOT NULL,
    namespace TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    prompt_hash TEXT NOT NULL DEFAULT '',
    schema_version TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS artifacts (
    artifact_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    path TEXT NOT NULL,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    manifest_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS glossaries (
    scope_id TEXT PRIMARY KEY,
    entries_json TEXT NOT NULL,
    dnt_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


_SCHEMA_READY: set[str] = set()


class StudioDatabase:
    """Lớp truy cập SQLite chuẩn Python 3.11 (stdlib sqlite3, không thêm dependency ngoài)."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.path = get_db_path(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        # WAL + synchronous=NORMAL: ghi autosave không fsync toàn bộ mỗi lần
        # (chống đơ UI trên máy công ty/antivirus), vẫn an toàn dữ liệu local.
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
        except sqlite3.Error:
            pass
        return conn

    def _init_schema(self) -> None:
        # Schema chỉ cần tạo 1 lần/phiên cho mỗi file DB; trước đây mọi lần
        # mở DB (autosave, glossary...) đều chạy lại toàn bộ DDL.
        key = str(self.path)
        if key in _SCHEMA_READY and self.path.exists():
            return
        with self._connect() as conn:
            conn.executescript(_SCHEMA_SQL)
        _SCHEMA_READY.add(key)

    def upsert_project(self, project: dict[str, Any]) -> None:
        pid = str(project.get("id") or "")
        if not pid:
            return
        now = str(project.get("updated_at") or _utc_now_iso())
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO projects (id, name, mode, template_id, optimization_mode, creativity_level, updated_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    mode=excluded.mode,
                    template_id=excluded.template_id,
                    optimization_mode=excluded.optimization_mode,
                    creativity_level=excluded.creativity_level,
                    updated_at=excluded.updated_at,
                    payload_json=excluded.payload_json
                """,
                (
                    pid,
                    str(project.get("name") or "Báo cáo"),
                    str(project.get("mode") or "create_from_text"),
                    str(project.get("template_id") or "production"),
                    str(project.get("optimization_mode") or "balanced"),
                    str(project.get("creativity_level") or "balanced"),
                    now,
                    json.dumps(project, ensure_ascii=False),
                ),
            )

            # Đồng bộ danh sách sources & slides phục vụ truy vấn nhanh
            conn.execute("DELETE FROM sources WHERE project_id = ?", (pid,))
            for idx, ref in enumerate(project.get("references") or []):
                if not isinstance(ref, dict):
                    continue
                sid = str(ref.get("source_id") or f"src_{idx}")
                conn.execute(
                    """
                    INSERT OR REPLACE INTO sources (source_id, project_id, name, sha256, role, priority, enabled, meta_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sid,
                        pid,
                        str(ref.get("name") or f"Nguồn {idx + 1}"),
                        str(ref.get("sha256") or ""),
                        str(ref.get("role") or "primary"),
                        int(ref.get("priority") or 2),
                        1 if ref.get("enabled", True) is not False else 0,
                        json.dumps({k: v for k, v in ref.items() if k not in ("content", "text")}, ensure_ascii=False),
                    ),
                )

            conn.execute("DELETE FROM slides WHERE project_id = ?", (pid,))
            plan = project.get("slide_plan")
            if isinstance(plan, dict) and isinstance(plan.get("slides"), list):
                for pos, s in enumerate(plan["slides"]):
                    if not isinstance(s, dict):
                        continue
                    slide_id = str(s.get("slide_id") or f"sld_{pos}")
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO slides (slide_id, project_id, position, archetype, title, edited, payload_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            slide_id,
                            pid,
                            pos,
                            str(s.get("archetype") or s.get("layout") or "agenda"),
                            str(s.get("title") or f"Slide {pos + 1}"),
                            1 if s.get("edited") else 0,
                            json.dumps(s, ensure_ascii=False),
                        ),
                    )

    def delete_project(self, project_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            for tbl in ("sources", "chunks", "slides", "versions", "ai_runs", "artifacts"):
                conn.execute(f"DELETE FROM {tbl} WHERE project_id = ?", (project_id,))

    def record_version(self, project_id: str, snapshot: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO versions (version_id, project_id, label, created_at, slides_count, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(snapshot.get("id") or ""),
                    project_id,
                    str(snapshot.get("label") or ""),
                    str(snapshot.get("created_at") or _utc_now_iso()),
                    int(snapshot.get("slides_count") or 0),
                    json.dumps(snapshot, ensure_ascii=False),
                ),
            )

    def record_ai_run(
        self,
        project_id: str,
        *,
        run_id: str,
        mode: str,
        model: str,
        user_prompt: str,
        usage: dict[str, Any],
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO ai_runs
                (run_id, project_id, mode, model, user_prompt, prompt_tokens, completion_tokens, total_tokens, cached_tokens, created_at, summary_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    project_id,
                    mode,
                    model,
                    user_prompt or "",
                    int(usage.get("prompt_tokens") or 0),
                    int(usage.get("completion_tokens") or 0),
                    int(usage.get("total_tokens") or 0),
                    int(usage.get("cached_tokens") or 0),
                    _utc_now_iso(),
                    json.dumps(usage, ensure_ascii=False),
                ),
            )

    def list_ai_runs(self, project_id: str, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM ai_runs WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                (project_id, int(limit)),
            ).fetchall()
            return [dict(r) for r in rows]

    def record_artifact(
        self,
        artifact_id: str,
        project_id: str,
        *,
        kind: str,
        path: str,
        size_bytes: int,
        manifest: Optional[dict[str, Any]] = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO artifacts (artifact_id, project_id, kind, path, size_bytes, created_at, manifest_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    artifact_id,
                    project_id,
                    kind,
                    path,
                    int(size_bytes),
                    _utc_now_iso(),
                    json.dumps(manifest or {}, ensure_ascii=False),
                ),
            )

    def put_cache(
        self,
        *,
        cache_key: str,
        tier: str,
        namespace: str,
        input_hash: str,
        payload: dict[str, Any],
        prompt_hash: str = "",
        schema_version: str = "",
        model: str = "",
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO cache_entries
                (cache_key, tier, namespace, input_hash, prompt_hash, schema_version, model, created_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cache_key,
                    tier,
                    namespace,
                    input_hash,
                    prompt_hash,
                    schema_version,
                    model,
                    _utc_now_iso(),
                    json.dumps(payload, ensure_ascii=False),
                ),
            )

    def get_cache(self, cache_key: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM cache_entries WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
            if not row:
                return None
            try:
                return json.loads(row["payload_json"])
            except json.JSONDecodeError:
                return None

    def invalidate_cache(
        self,
        *,
        namespace: Optional[str] = None,
        input_hash: Optional[str] = None,
        model: Optional[str] = None,
    ) -> int:
        clauses: list[str] = []
        params: list[Any] = []
        if namespace:
            clauses.append("namespace = ?")
            params.append(namespace)
        if input_hash:
            clauses.append("input_hash = ?")
            params.append(input_hash)
        if model:
            clauses.append("model = ?")
            params.append(model)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._connect() as conn:
            cur = conn.execute(f"DELETE FROM cache_entries {where}", tuple(params))
            return int(cur.rowcount or 0)

    def save_glossary(self, scope_id: str, entries: dict[str, str], do_not_translate: list[str]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO glossaries (scope_id, entries_json, dnt_json, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    scope_id,
                    json.dumps(entries or {}, ensure_ascii=False),
                    json.dumps(list(do_not_translate or []), ensure_ascii=False),
                    _utc_now_iso(),
                ),
            )

    def load_glossary(self, scope_id: str) -> tuple[dict[str, str], list[str]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT entries_json, dnt_json FROM glossaries WHERE scope_id = ?",
                (scope_id,),
            ).fetchone()
            if not row:
                return {}, []
            try:
                return json.loads(row["entries_json"]) or {}, json.loads(row["dnt_json"]) or []
            except json.JSONDecodeError:
                return {}, []

    def get_stats(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        with self._connect() as conn:
            for tbl in ("projects", "sources", "slides", "versions", "ai_runs", "cache_entries", "artifacts"):
                row = conn.execute(f"SELECT COUNT(*) AS c FROM {tbl}").fetchone()
                counts[tbl] = int(row["c"]) if row else 0
        return {"db_path": str(self.path), "counts": counts}
