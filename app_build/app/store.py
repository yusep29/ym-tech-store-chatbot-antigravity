"""Thread-safe JSON persistence layer for the product and FAQ knowledge base."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Callable, Optional

from app.models import (
    FAQ,
    FAQCreate,
    FAQUpdate,
    KnowledgeBaseData,
    Product,
    ProductCreate,
    ProductUpdate,
)


def _slugify(text: str, prefix: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    short = slug[:28] if slug else prefix
    suffix = uuid.uuid4().hex[:6]
    return f"{prefix}-{short}-{suffix}"


class KnowledgeBaseStore:
    """Manages reading, validating, and atomically saving knowledge_base.json."""

    def __init__(
        self,
        file_path: Path,
        on_change: Optional[Callable[[KnowledgeBaseData], None]] = None,
    ) -> None:
        self._file_path = Path(file_path)
        self._lock = threading.RLock()
        self._on_change = on_change
        self._data = self._load_from_disk()

    def set_on_change(self, callback: Callable[[KnowledgeBaseData], None]) -> None:
        """Register a callback invoked whenever knowledge base data mutates."""
        with self._lock:
            self._on_change = callback

    def _load_from_disk(self) -> KnowledgeBaseData:
        if not self._file_path.exists():
            self._file_path.parent.mkdir(parents=True, exist_ok=True)
            empty = KnowledgeBaseData()
            self._atomic_write(empty)
            return empty

        with self._file_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
        return KnowledgeBaseData.model_validate(raw)

    def _atomic_write(self, data: KnowledgeBaseData) -> None:
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data.model_dump(), ensure_ascii=False, indent=2)
        fd, tmp_path = tempfile.mkstemp(
            dir=str(self._file_path.parent), prefix=".kb_", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
            os.replace(tmp_path, self._file_path)
        except Exception:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise

    def _commit(self, updated: KnowledgeBaseData) -> None:
        self._atomic_write(updated)
        self._data = updated
        if self._on_change is not None:
            self._on_change(updated)

    def get_all(self) -> KnowledgeBaseData:
        """Return a deep copy of the current knowledge base."""
        with self._lock:
            return self._data.model_copy(deep=True)

    def get_product(self, product_id: str) -> Optional[Product]:
        """Look up a single product by ID."""
        with self._lock:
            for item in self._data.products:
                if item.id == product_id:
                    return item.model_copy(deep=True)
            return None

    def add_product(self, payload: ProductCreate) -> Product:
        """Create and persist a new product."""
        with self._lock:
            new_id = (payload.id or "").strip() or _slugify(payload.name, "prod")
            if any(p.id == new_id for p in self._data.products):
                raise ValueError(f"Produk dengan ID '{new_id}' sudah ada.")

            product = Product(
                id=new_id,
                name=payload.name,
                category=payload.category,
                price=payload.price,
                stock=payload.stock,
                variants=payload.variants,
                specs=payload.specs,
                warranty=payload.warranty,
                tags=payload.tags,
                description=payload.description,
            )
            updated = self._data.model_copy(deep=True)
            updated.products.append(product)
            self._commit(updated)
            return product

    def update_product(self, product_id: str, payload: ProductUpdate) -> Optional[Product]:
        """Update an existing product by ID; returns None if not found."""
        with self._lock:
            updated = self._data.model_copy(deep=True)
            patch = payload.model_dump(exclude_unset=True, exclude_none=True)
            for idx, item in enumerate(updated.products):
                if item.id == product_id:
                    merged = item.model_copy(update=patch)
                    updated.products[idx] = merged
                    self._commit(updated)
                    return merged
            return None

    def delete_product(self, product_id: str) -> bool:
        """Delete a product by ID; returns True if deleted."""
        with self._lock:
            updated = self._data.model_copy(deep=True)
            remaining = [p for p in updated.products if p.id != product_id]
            if len(remaining) == len(updated.products):
                return False
            updated.products = remaining
            self._commit(updated)
            return True

    def add_faq(self, payload: FAQCreate) -> FAQ:
        """Create and persist a new FAQ entry."""
        with self._lock:
            new_id = (payload.id or "").strip() or _slugify(payload.category, "faq")
            if any(f.id == new_id for f in self._data.faqs):
                raise ValueError(f"FAQ dengan ID '{new_id}' sudah ada.")

            faq = FAQ(
                id=new_id,
                category=payload.category,
                question=payload.question,
                answer=payload.answer,
                tags=payload.tags,
            )
            updated = self._data.model_copy(deep=True)
            updated.faqs.append(faq)
            self._commit(updated)
            return faq

    def update_faq(self, faq_id: str, payload: FAQUpdate) -> Optional[FAQ]:
        """Update an existing FAQ by ID; returns None if not found."""
        with self._lock:
            updated = self._data.model_copy(deep=True)
            patch = payload.model_dump(exclude_unset=True, exclude_none=True)
            for idx, item in enumerate(updated.faqs):
                if item.id == faq_id:
                    merged = item.model_copy(update=patch)
                    updated.faqs[idx] = merged
                    self._commit(updated)
                    return merged
            return None

    def delete_faq(self, faq_id: str) -> bool:
        """Delete an FAQ by ID; returns True if deleted."""
        with self._lock:
            updated = self._data.model_copy(deep=True)
            remaining = [f for f in updated.faqs if f.id != faq_id]
            if len(remaining) == len(updated.faqs):
                return False
            updated.faqs = remaining
            self._commit(updated)
            return True
