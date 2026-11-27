import os
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row

DB_URL = os.environ["DATABASE_URL"]


class ItemIn(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    quantity: int = Field(ge=0)


class ItemPatch(BaseModel):
    quantity: int = Field(ge=0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with psycopg.connect(DB_URL) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity >= 0)
            )
            """
        )
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/healthz")
def healthz():
    with psycopg.connect(DB_URL) as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/items")
def list_items(min_quantity: Optional[int] = Query(default=None, ge=0)):
    with psycopg.connect(DB_URL, row_factory=dict_row) as conn:
        if min_quantity is not None:
            return conn.execute(
                "SELECT id, name, quantity FROM items WHERE quantity >= %s ORDER BY id",
                (min_quantity,),
            ).fetchall()
        return conn.execute(
            "SELECT id, name, quantity FROM items ORDER BY id"
        ).fetchall()


@app.post("/items", status_code=201)
def create_item(item: ItemIn):
    with psycopg.connect(DB_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "INSERT INTO items (name, quantity) VALUES (%s, %s) "
            "RETURNING id, name, quantity",
            (item.name, item.quantity),
        ).fetchone()


@app.patch("/items/{item_id}")
def patch_item_quantity(item_id: int, patch: ItemPatch):
    if item_id <= 0:
        raise HTTPException(status_code=404, detail="Объект не найден")
    with psycopg.connect(DB_URL, row_factory=dict_row) as conn:
        row = conn.execute(
            "UPDATE items SET quantity = %s WHERE id = %s "
            "RETURNING id, name, quantity",
            (patch.quantity, item_id),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Объект не найден")
    return row