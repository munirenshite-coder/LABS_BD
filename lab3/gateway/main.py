import os
from typing import Optional
import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

CATALOG_URL = os.getenv("CATALOG_URL", "http://catalog:8000")
REQUEST_TIMEOUT = float(os.getenv("CATALOG_TIMEOUT", "3.0"))

app = FastAPI()


class ItemIn(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    quantity: int = Field(ge=0)


class ItemPatch(BaseModel):
    quantity: int = Field(ge=0)


async def forward(method: str, path: str, payload: dict | None = None, params: dict | None = None):
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.request(
                method,
                CATALOG_URL + path,
                json=payload,
                params=params,
            )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=503,
            detail="Сервис каталога не ответил вовремя (тайм-аут)",
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Сервис каталога временно недоступен",
        )

    try:
        content = response.json()
    except ValueError:
        raise HTTPException(
            status_code=503,
            detail="Сервис каталога вернул некорректный ответ",
        )

    return JSONResponse(status_code=response.status_code, content=content)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/api/status")
async def api_status():
    catalog_state = "ok"
    catalog_detail = "reachable"
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            resp = await client.get(CATALOG_URL + "/healthz")
            if resp.status_code != 200:
                catalog_state = "degraded"
                catalog_detail = f"healthz returned {resp.status_code}"
    except httpx.TimeoutException:
        catalog_state = "unavailable"
        catalog_detail = "timeout"
    except httpx.RequestError:
        catalog_state = "unavailable"
        catalog_detail = "connection error"

    overall_ok = catalog_state == "ok"
    payload = {
        "gateway": "ok",
        "catalog": catalog_state,
        "catalog_check": catalog_detail,
        "status": "ok" if overall_ok else "degraded",
    }
    return JSONResponse(
        status_code=200 if overall_ok else 503,
        content=payload,
    )


@app.get("/api/items")
async def items(min_quantity: Optional[int] = Query(default=None, ge=0)):
    params = {"min_quantity": min_quantity} if min_quantity is not None else None
    return await forward("GET", "/items", params=params)


@app.post("/api/items")
async def add_item(item: ItemIn):
    return await forward("POST", "/items", payload=item.model_dump())


@app.patch("/api/items/{item_id}")
async def update_item_quantity(item_id: int, patch: ItemPatch):
    return await forward("PATCH", f"/items/{item_id}", payload=patch.model_dump())