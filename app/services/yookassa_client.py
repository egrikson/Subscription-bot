import uuid
from decimal import Decimal
from typing import Any

import httpx

YOOKASSA_API = "https://api.yookassa.ru/v3"


class YooKassaClient:
    """Тонкая обёртка над REST API ЮKassa (без официального SDK — он синхронный,
    а нам нужен нативный async; REST-контракт ниже проверен по официальной документации)."""

    def __init__(self, shop_id: str, secret_key: str) -> None:
        self._auth = (shop_id, secret_key)

    async def create_payment(
        self,
        *,
        amount: Decimal,
        description: str,
        metadata: dict[str, str],
        receipt: dict[str, Any] | None = None,
        idempotence_key: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "amount": {"value": f"{amount:.2f}", "currency": "RUB"},
            "confirmation": {"type": "embedded"},
            "capture": True,
            "description": description[:128],
            "metadata": metadata,
        }
        if receipt:
            payload["receipt"] = receipt

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{YOOKASSA_API}/payments",
                json=payload,
                auth=self._auth,
                headers={"Idempotence-Key": idempotence_key or str(uuid.uuid4())},
            )
        resp.raise_for_status()
        return resp.json()

    async def get_payment(self, payment_id: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{YOOKASSA_API}/payments/{payment_id}", auth=self._auth)
        resp.raise_for_status()
        return resp.json()
