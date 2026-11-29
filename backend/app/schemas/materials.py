from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class MaterialRecord(BaseModel):
    id: str
    name: str
    category: str
    tags: list[str] = Field(default_factory=list)
    source: str | None = None
    notes: str | None = None
    favorite: bool = False
    custom: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class MaterialCreateRequest(BaseModel):
    name: str
    category: str
    tags: list[str] = Field(default_factory=list)
    source: str | None = None
    notes: str | None = None
    favorite: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class MaterialCompareResponse(BaseModel):
    materials: list[MaterialRecord]
    shared_keys: list[str]
    differing_keys: list[str]

