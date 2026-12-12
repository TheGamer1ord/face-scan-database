"""SQLite profiles, admin records, and stored portrait files."""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps

from auth import hash_password

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DIP_DATA_DIR", ROOT / "data")).resolve()
FACES = DATA_DIR / "faces"
DB_PATH = DATA_DIR / "archive.db"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


class Database:
    def __enter__(self) -> sqlite3.Connection:
        self.conn = connect()
        return self.conn

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc_type:
            self.conn.rollback()
        else:
            self.conn.commit()
        self.conn.close()


def as_dict(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    FACES.mkdir(parents=True, exist_ok=True)
    with Database() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY,
                full_name TEXT NOT NULL,
                person_code TEXT NOT NULL DEFAULT '',
                department TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                image_file TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        count = conn.execute("SELECT COUNT(*) AS n FROM admins").fetchone()["n"]
        if count == 0:
            conn.execute(
                "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
                ("admin", hash_password("admin123")),
            )


def load_secret() -> str:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / "secret.key"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    key = os.urandom(32).hex()
    path.write_text(key, encoding="utf-8")
    return key


def get_admin_by_username(username: str) -> dict | None:
    with Database() as conn:
        return as_dict(conn.execute(
            "SELECT * FROM admins WHERE username = ?",
            (username,),
        ).fetchone())


def get_admin_by_id(admin_id: int) -> dict | None:
    with Database() as conn:
        return as_dict(conn.execute(
            "SELECT * FROM admins WHERE id = ?",
            (admin_id,),
        ).fetchone())


def set_admin_password(admin_id: int, password_hash: str) -> None:
    with Database() as conn:
        conn.execute(
            "UPDATE admins SET password_hash = ? WHERE id = ?",
            (password_hash, admin_id),
        )


def list_profiles() -> list[dict]:
    with Database() as conn:
        rows = conn.execute("SELECT * FROM profiles ORDER BY id DESC").fetchall()
        return [as_dict(row) for row in rows]


def list_profiles_for_match() -> list[dict]:
    with Database() as conn:
        rows = conn.execute("SELECT * FROM profiles ORDER BY id").fetchall()
        return [as_dict(row) for row in rows]


def get_profile(profile_id: int) -> dict | None:
    with Database() as conn:
        return as_dict(conn.execute(
            "SELECT * FROM profiles WHERE id = ?",
            (profile_id,),
        ).fetchone())


def create_profile(person: dict[str, str], image_file: str) -> int:
    with Database() as conn:
        cursor = conn.execute(
            """
            INSERT INTO profiles (
                full_name, person_code, department, phone, notes, image_file, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                person["full_name"],
                person["person_code"],
                person["department"],
                person["phone"],
                person["notes"],
                image_file,
                datetime.now().isoformat(timespec="minutes"),
            ),
        )
        return int(cursor.lastrowid)


def update_profile(profile_id: int, person: dict[str, str], image_file: str) -> None:
    with Database() as conn:
        conn.execute(
            """
            UPDATE profiles
            SET full_name = ?, person_code = ?, department = ?, phone = ?, notes = ?, image_file = ?
            WHERE id = ?
            """,
            (
                person["full_name"],
                person["person_code"],
                person["department"],
                person["phone"],
                person["notes"],
                image_file,
                profile_id,
            ),
        )


def delete_profile(profile_id: int) -> None:
    with Database() as conn:
        conn.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))


def save_face(image: Image.Image) -> str:
    FACES.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex + ".jpg"
    image.save(FACES / name, "JPEG", quality=90)
    return name


def load_face(filename: str) -> Image.Image | None:
    path = FACES / filename
    if not path.is_file():
        return None
    with Image.open(path) as stored:
        return ImageOps.exif_transpose(stored).convert("RGB")


def remove_face(filename: str) -> None:
    path = FACES / filename
    if path.is_file():
        path.unlink()
