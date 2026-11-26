"""Automated API and Knowledge Base Engine tests."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from main import DATA_PATH, create_app


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Create an isolated TestClient using a temporary copy of knowledge_base.json."""
    temp_kb = tmp_path / "knowledge_base.json"
    shutil.copyfile(DATA_PATH, temp_kb)
    app = create_app(kb_path=temp_kb)
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_frontend_served(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["status"] == "ok"
    assert payload["product_count"] >= 10
    assert payload["faq_count"] >= 7

    home = client.get("/")
    assert home.status_code == 200
    assert "YM-Tech Store" in home.text


def test_greeting_and_catalog_overview(client: TestClient) -> None:
    greet = client.post("/api/chat", json={"session_id": "s1", "message": "Halo min!"})
    assert greet.status_code == 200
    assert "YM-Tech Store" in greet.json()["reply"]
    assert greet.json()["is_fallback"] is False

    catalog = client.post(
        "/api/chat", json={"session_id": "s1", "message": "Produk apa saja yang tersedia?"}
    )
    assert catalog.status_code == 200
    data = catalog.json()
    assert "AeroBook Pro 14" in data["reply"]
    assert len(data["citations"]) >= 1


def test_product_query_and_multiturn_followup(client: TestClient) -> None:
    first = client.post(
        "/api/chat",
        json={"session_id": "s-multi", "message": "Berapa harga AeroBook Pro 14?"},
    )
    assert first.status_code == 200
    d1 = first.json()
    assert "12.499.000" in d1["reply"]
    assert d1["citations"][0]["id"] == "prod-laptop-01"

    followup = client.post(
        "/api/chat",
        json={"session_id": "s-multi", "message": "Stoknya masih ada?"},
    )
    assert followup.status_code == 200
    d2 = followup.json()
    assert "AeroBook Pro 14" in d2["reply"]
    assert "8 unit" in d2["reply"]


def test_price_filter_and_faq_query(client: TestClient) -> None:
    budget = client.post(
        "/api/chat",
        json={"session_id": "s-budget", "message": "Apakah ada headphone di bawah 1 juta?"},
    )
    assert budget.status_code == 200
    b_data = budget.json()
    assert "SoundPulse ANC Headphones" in b_data["reply"]
    assert all(c["price"] <= 1_000_000 for c in b_data["citations"])

    faq = client.post(
        "/api/chat",
        json={"session_id": "s-faq", "message": "Bagaimana kebijakan pengiriman dan ongkir?"},
    )
    assert faq.status_code == 200
    f_data = faq.json()
    assert "GRATIS ONGKIR" in f_data["reply"]
    assert len(f_data["faq_citations"]) >= 1


def test_out_of_scope_safe_fallback(client: TestClient) -> None:
    res = client.post(
        "/api/chat",
        json={"session_id": "s-oos", "message": "Apakah kalian menjual tiket pesawat ke Bali?"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["is_fallback"] is True
    assert "belum menemukan informasi" in data["reply"]


def test_kb_crud_and_live_reindexing(client: TestClient) -> None:
    new_product = {
        "name": "PixelTab Slate 11",
        "category": "Tablet",
        "price": 6299000,
        "stock": 12,
        "variants": ["Silver 128GB"],
        "specs": {"Layar": "11 inci 120Hz", "Baterai": "8500mAh"},
        "warranty": "Garansi Resmi 1 Tahun",
        "tags": ["tablet", "stylus", "gambar"],
        "description": "Tablet produktivitas ringan dengan dukungan stylus presisi.",
    }
    created = client.post("/api/kb/products", json=new_product)
    assert created.status_code == 201
    prod_id = created.json()["id"]

    # Immediately searchable by chatbot after creation
    chat_res = client.post(
        "/api/chat",
        json={"session_id": "s-crud", "message": "Berapa harga PixelTab Slate 11?"},
    )
    assert chat_res.status_code == 200
    assert "6.299.000" in chat_res.json()["reply"]

    # Update stock & price
    updated = client.put(
        f"/api/kb/products/{prod_id}", json={"price": 5999000, "stock": 5}
    )
    assert updated.status_code == 200
    assert updated.json()["price"] == 5999000

    # Delete product
    deleted = client.delete(f"/api/kb/products/{prod_id}")
    assert deleted.status_code == 200

    # FAQ create & delete
    new_faq = {
        "category": "Member",
        "question": "Apakah ada program poin member?",
        "answer": "Setiap pembelian Rp 100.000 mendapatkan 10 poin NovaClub.",
        "tags": ["member", "poin"],
    }
    faq_res = client.post("/api/kb/faqs", json=new_faq)
    assert faq_res.status_code == 201
    faq_id = faq_res.json()["id"]

    faq_del = client.delete(f"/api/kb/faqs/{faq_id}")
    assert faq_del.status_code == 200


def test_validation_and_not_found_errors(client: TestClient) -> None:
    empty_msg = client.post("/api/chat", json={"session_id": "s1", "message": "   "})
    assert empty_msg.status_code == 422

    missing_prod = client.put("/api/kb/products/does-not-exist", json={"stock": 1})
    assert missing_prod.status_code == 404

    bad_id = client.post(
        "/api/kb/products",
        json={
            "id": "../bad-id",
            "name": "Test Item",
            "category": "Laptop",
            "price": 100000,
            "stock": 1,
            "description": "Valid description here.",
        },
    )
    assert bad_id.status_code == 422


def test_specific_product_with_category_word_not_hijacked(client: TestClient) -> None:
    res = client.post(
        "/api/chat",
        json={"session_id": "s-cat", "message": "Laptop AeroBook stoknya berapa?"},
    )
    assert res.status_code == 200
    data = res.json()
    assert "AeroBook Pro 14" in data["reply"]
    assert "8 unit" in data["reply"]
