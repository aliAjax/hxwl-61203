from contextlib import contextmanager
import sqlite3
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

DB_PATH = "book_cards.db"

app = FastAPI(title="Bookstore Recommendation Cards", version="0.1.0")


@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                shelf_code TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL,
                recommender TEXT NOT NULL,
                content TEXT NOT NULL,
                is_displayed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(book_id) REFERENCES books(id)
            );
            """
        )


def row_to_dict(row: sqlite3.Row) -> dict:
    item = dict(row)
    if "is_displayed" in item:
        item["is_displayed"] = bool(item["is_displayed"])
    return item


class BookCreate(BaseModel):
    title: str
    author: str
    shelf_code: str = ""


class CardCreate(BaseModel):
    recommender: str
    content: str
    is_displayed: bool = False


class DisplayUpdate(BaseModel):
    is_displayed: bool


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "port": 61203}


@app.post("/books", status_code=201)
def create_book(payload: BookCreate) -> dict:
    with db() as conn:
        cursor = conn.execute(
            "INSERT INTO books (title, author, shelf_code) VALUES (?, ?, ?)",
            (payload.title, payload.author, payload.shelf_code),
        )
        row = conn.execute("SELECT * FROM books WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return row_to_dict(row)


@app.get("/books")
def list_books() -> list[dict]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM books ORDER BY id DESC").fetchall()
        return [row_to_dict(row) for row in rows]


@app.post("/books/{book_id}/cards", status_code=201)
def create_card(book_id: int, payload: CardCreate) -> dict:
    with db() as conn:
        book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if book is None:
            raise HTTPException(status_code=404, detail="Book not found")
        cursor = conn.execute(
            """
            INSERT INTO cards (book_id, recommender, content, is_displayed)
            VALUES (?, ?, ?, ?)
            """,
            (book_id, payload.recommender, payload.content, int(payload.is_displayed)),
        )
        row = conn.execute(
            """
            SELECT c.*, b.title, b.author
            FROM cards c
            JOIN books b ON b.id = c.book_id
            WHERE c.id = ?
            """,
            (cursor.lastrowid,),
        ).fetchone()
        return row_to_dict(row)


@app.get("/cards")
def list_cards(
    recommender: Optional[str] = Query(None),
    is_displayed: Optional[bool] = Query(None),
) -> list[dict]:
    clauses = []
    values: list[object] = []
    if recommender:
        clauses.append("c.recommender = ?")
        values.append(recommender)
    if is_displayed is not None:
        clauses.append("c.is_displayed = ?")
        values.append(int(is_displayed))
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    with db() as conn:
        rows = conn.execute(
            f"""
            SELECT c.*, b.title, b.author
            FROM cards c
            JOIN books b ON b.id = c.book_id
            {where}
            ORDER BY c.created_at DESC, c.id DESC
            """,
            values,
        ).fetchall()
        return [row_to_dict(row) for row in rows]


@app.patch("/cards/{card_id}/display")
def update_display(card_id: int, payload: DisplayUpdate) -> dict:
    with db() as conn:
        cursor = conn.execute(
            "UPDATE cards SET is_displayed = ? WHERE id = ?",
            (int(payload.is_displayed), card_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Card not found")
        row = conn.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()
        return row_to_dict(row)
