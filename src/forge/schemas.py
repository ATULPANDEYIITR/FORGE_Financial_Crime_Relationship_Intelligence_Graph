"""Validated API request and response schemas."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EntityType = Literal["person", "organization", "account", "device", "merchant", "unknown"]
TransactionStatus = Literal["posted", "pending", "reversed"]
Identifier = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_.:-]+$")]
ShortText = Annotated[str, Field(min_length=1, max_length=120)]


class EntityCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_id: Identifier
    name: ShortText
    entity_type: EntityType = "unknown"
    jurisdiction: Annotated[str | None, Field(max_length=80)] = None

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value

    @field_validator("jurisdiction")
    @classmethod
    def trim_jurisdiction(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class EntityOut(BaseModel):
    entity_id: str
    name: str
    entity_type: EntityType
    jurisdiction: str | None
    created_at: datetime


class TransactionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: Identifier
    from_entity_id: Identifier
    to_entity_id: Identifier
    amount: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=4)]
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    occurred_at: datetime
    channel: Annotated[str, Field(min_length=1, max_length=40)] = "unknown"
    status: TransactionStatus = "posted"

    @field_validator("occurred_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)

    @field_validator("channel")
    @classmethod
    def trim_channel(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("channel must not be blank")
        return value

    @model_validator(mode="after")
    def distinct_parties(self) -> "TransactionCreate":
        if self.from_entity_id == self.to_entity_id:
            raise ValueError("from_entity_id and to_entity_id must be different")
        return self


class TransactionOut(BaseModel):
    transaction_id: str
    from_entity_id: str
    to_entity_id: str
    amount: Decimal
    currency: str
    occurred_at: datetime
    channel: str
    status: TransactionStatus
