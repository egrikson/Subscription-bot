import logging
from datetime import timedelta

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.models import Transaction, User
from app.tariffs import get_tariff
from app.utils import utcnow

router = APIRouter()
logger = logging.getLogger(__name__)

TOKEN_TTL = timedelta(minutes=50)  # confirmation_token живёт ~1 час — обновляем чуть раньше


@router.get("/pay/{transaction_id}", response_class=HTMLResponse)
async def pay_page(transaction_id: str, request: Request) -> HTMLResponse:
    state = request.app.state
    session_factory = state.session_factory

    async with session_factory() as session:
        tx = await session.get(Transaction, transaction_id)
        if tx is None:
            raise HTTPException(status_code=404, detail="Платёж не найден")

        tariff = get_tariff(tx.tariff_code)

        if tx.status == "succeeded":
            return HTMLResponse(_simple_page("Оплата уже прошла", "Спасибо! Возвращайтесь в бот — там уже ждёт ссылка на канал."))
        if tx.status == "canceled":
            return HTMLResponse(_simple_page("Платёж отменён", "Вернитесь в бот и создайте новый платёж."))

        needs_new_token = (
            tx.confirmation_token is None
            or tx.token_issued_at is None
            or utcnow() - tx.token_issued_at > TOKEN_TTL
        )
        if needs_new_token:
            user = await session.get(User, tx.user_id)
            receipt = {
                "customer": {"email": user.email},
                "items": [
                    {
                        "description": f"Подписка: {tariff.label}",
                        "quantity": "1.00",
                        "amount": {"value": f"{tx.amount_rub:.2f}", "currency": "RUB"},
                        # vat_code=1 — без НДС (УСН). Поменяйте под свою систему налогообложения.
                        "vat_code": 1,
                        "payment_subject": "service",
                        "payment_mode": "full_payment",
                    }
                ],
            }
            try:
                payment = await state.yookassa.create_payment(
                    amount=tx.amount_rub,
                    description=f"Подписка «{tariff.label}»",
                    metadata={"transaction_id": tx.id, "tg_user_id": str(tx.user_id)},
                    receipt=receipt,
                )
            except httpx.HTTPError:
                logger.exception("Failed to create YooKassa payment for tx=%s", tx.id)
                return HTMLResponse(
                    _simple_page("Ошибка", "Не удалось создать платёж. Попробуйте обновить страницу чуть позже."),
                    status_code=502,
                )

            tx.yookassa_payment_id = payment["id"]
            tx.confirmation_token = payment["confirmation"]["confirmation_token"]
            tx.token_issued_at = utcnow()
            await session.commit()

        confirmation_token = tx.confirmation_token
        amount = tx.amount_rub

    return state.templates.TemplateResponse(
        request,
        "pay.html",
        {
            "tariff_label": tariff.label,
            "amount": f"{amount:.0f}",
            "confirmation_token": confirmation_token,
            "return_url": f"https://t.me/{state.bot_username}",
        },
    )


def _simple_page(title: str, text: str) -> str:
    return (
        "<!doctype html><html lang='ru'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{title}</title></head>"
        "<body style='font-family:sans-serif;max-width:480px;margin:48px auto;padding:0 16px;'>"
        f"<h1>{title}</h1><p>{text}</p></body></html>"
    )
