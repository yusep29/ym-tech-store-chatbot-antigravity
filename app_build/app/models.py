"""Pydantic schemas for chat, knowledge base entities, and API responses."""

from __future__ import annotations

import re
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def _clean_specs_dict(value: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
    if value is None:
        return None
    cleaned: Dict[str, str] = {}
    for k, v in value.items():
        if isinstance(k, str) and isinstance(v, str):
            ks, vs = k.strip(), v.strip()
            if ks and vs:
                cleaned[ks] = vs
    return cleaned


class ProductBase(BaseModel):
    """Shared fields for a store product in the knowledge base."""

    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=60)
    price: int = Field(..., ge=0, description="Price in IDR")
    stock: int = Field(..., ge=0, description="Available stock quantity")
    variants: List[str] = Field(default_factory=list)
    specs: Dict[str, str] = Field(default_factory=dict)
    warranty: str = Field(default="Garansi Resmi 1 Tahun", max_length=200)
    tags: List[str] = Field(default_factory=list)
    description: str = Field(..., min_length=5, max_length=1000)

    @field_validator("name", "category", "warranty", "description", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("variants", "tags", mode="before")
    @classmethod
    def clean_list_items(cls, value: Optional[List[str]]) -> List[str]:
        if not value:
            return []
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]

    @field_validator("specs", mode="before")
    @classmethod
    def clean_specs(cls, value: Optional[Dict[str, str]]) -> Dict[str, str]:
        return _clean_specs_dict(value) or {}


class ProductCreate(ProductBase):
    """Payload to create a new product."""

    id: Optional[str] = Field(default=None, max_length=64)

    @field_validator("id", mode="before")
    @classmethod
    def validate_custom_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not _ID_PATTERN.match(cleaned):
            raise ValueError("ID hanya boleh berisi huruf, angka, tanda hubung (-), atau garis bawah (_).")
        return cleaned


class ProductUpdate(BaseModel):
    """Payload to update an existing product."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    category: Optional[str] = Field(default=None, min_length=2, max_length=60)
    price: Optional[int] = Field(default=None, ge=0)
    stock: Optional[int] = Field(default=None, ge=0)
    variants: Optional[List[str]] = None
    specs: Optional[Dict[str, str]] = None
    warranty: Optional[str] = Field(default=None, max_length=200)
    tags: Optional[List[str]] = None
    description: Optional[str] = Field(default=None, min_length=5, max_length=1000)

    @field_validator("name", "category", "warranty", "description", mode="before")
    @classmethod
    def strip_optional_text(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("variants", "tags", mode="before")
    @classmethod
    def clean_optional_list_items(cls, value: Optional[List[str]]) -> Optional[List[str]]:
        if value is None:
            return None
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]

    @field_validator("specs", mode="before")
    @classmethod
    def clean_optional_specs(cls, value: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        return _clean_specs_dict(value)


class Product(ProductBase):
    """Persisted product entity."""

    id: str = Field(..., min_length=2, max_length=64)
    model_config = ConfigDict(from_attributes=True)


class FAQBase(BaseModel):
    """Shared fields for an FAQ / store policy entry."""

    category: str = Field(..., min_length=2, max_length=60)
    question: str = Field(..., min_length=5, max_length=300)
    answer: str = Field(..., min_length=5, max_length=2000)
    tags: List[str] = Field(default_factory=list)

    @field_validator("category", "question", "answer", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("tags", mode="before")
    @classmethod
    def clean_tags(cls, value: Optional[List[str]]) -> List[str]:
        if not value:
            return []
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]


class FAQCreate(FAQBase):
    """Payload to create a new FAQ."""

    id: Optional[str] = Field(default=None, max_length=64)

    @field_validator("id", mode="before")
    @classmethod
    def validate_custom_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not _ID_PATTERN.match(cleaned):
            raise ValueError("ID hanya boleh berisi huruf, angka, tanda hubung (-), atau garis bawah (_).")
        return cleaned


class FAQUpdate(BaseModel):
    """Payload to update an existing FAQ."""

    category: Optional[str] = Field(default=None, min_length=2, max_length=60)
    question: Optional[str] = Field(default=None, min_length=5, max_length=300)
    answer: Optional[str] = Field(default=None, min_length=5, max_length=2000)
    tags: Optional[List[str]] = None

    @field_validator("category", "question", "answer", mode="before")
    @classmethod
    def strip_optional_text(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("tags", mode="before")
    @classmethod
    def clean_optional_tags(cls, value: Optional[List[str]]) -> Optional[List[str]]:
        if value is None:
            return None
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]


class FAQ(FAQBase):
    """Persisted FAQ entity."""

    id: str = Field(..., min_length=2, max_length=64)
    model_config = ConfigDict(from_attributes=True)


class KnowledgeBaseData(BaseModel):
    """Full knowledge base payload."""

    store_name: str = "YM-Tech Store"
    products: List[Product] = Field(default_factory=list)
    faqs: List[FAQ] = Field(default_factory=list)


class ChatRequest(BaseModel):
    """Incoming chat message from customer."""

    session_id: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, max_length=1000)

    @field_validator("session_id", "message", mode="before")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                raise ValueError("Field cannot be empty or whitespace only.")
            return cleaned
        return value


class ProductCitation(BaseModel):
    """Compact product reference card attached to chatbot responses."""

    id: str
    name: str
    category: str
    price: int
    stock: int
    warranty: str
    variants: List[str] = Field(default_factory=list)
    specs: Dict[str, str] = Field(default_factory=dict)
    description: str


class FAQCitation(BaseModel):
    """FAQ reference attached when policy answers are cited."""

    id: str
    category: str
    question: str


class ChatResponse(BaseModel):
    """Chatbot response payload returned to the UI."""

    session_id: str
    reply: str
    citations: List[ProductCitation] = Field(default_factory=list)
    faq_citations: List[FAQCitation] = Field(default_factory=list)
    is_fallback: bool = False
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    suggested_followups: List[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Health check and knowledge base summary."""

    status: str
    store_name: str
    product_count: int
    faq_count: int
