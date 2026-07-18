import logging

import httpx
from aiogram.exceptions import TelegramForbiddenError
from fastapi import APIRouter, Request, Response
from sqlalchemy import select, update

from app.keyboards import home_keyboard
from app.models import Transaction, User
from app.services.invites import create_one_time_invite
from app.services.subscriptions import extend_subscription
from app.tariffs import get_tariff
from app.utils import utcnow

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/yookassa/webhook")
async def yookassa_webhook(request: Request) -> Response:
    state = request.app.state

    try:
        body = await request.json()
    except ValueError:
        return Response(status_code=200)  # мусор — подтверждаем, чтобы не ретраили

    payment_id = (body.get("object") or {}).get("id")
    if not payment_id:
        return Response(status_code=200)

    # Вебхук ЮKassa не подписан — используем его только как триггер и
    # перепроверяем реальный статус платежа напрямую через API.
    try:
        payment = await state.yookassa.get_payment(payment_id)
    except httpx.HTTPError:
        logger.exception("Failed to verify payment %s from webhook", payment_id)
        return Response(status_code=500)  # ЮKassa повторит доставку в течение 24ч

    session_factory = state.session_factory
    async with session_factory() as session:
        tx = await session.scalar(select(Transaction).where(Transaction.yookassa_payment_id == payment_id))
        if tx is None:
            return Response(status_code=200)

        if payment["status"] == "succeeded" and payment.get("paid"):
            # Атомарный апдейт как защита от повторной доставки вебхука:
            # тело if выполняется только той доставкой, которая реально сменила статус.
            result = await session.execute(
                update(Transaction)
                .where(Transaction.id == tx.id, Transaction.status == "pending")
                .values(status="succeeded", paid_at=utcnow())
            )
            await session.commit()

            if result.rowcount == 1:
                user = await session.get(User, tx.user_id)
                tariff = get_tariff(tx.tariff_code)
                await extend_subscription(session, user, tariff.months)

                invite_url = await create_one_time_invite(
                    state.bot, state.settings.channel_id, name=f"tx:{tx.id[:8]}"
                )
                try:
                    await state.bot.send_message(
                        user.tg_id,
                        f"Оплата получена, спасибо!\n\n"
                        f"Ваша одноразовая ссылка для входа в канал (действует один раз):\n{invite_url}",
                        reply_markup=home_keyboard(),
                    )
                except TelegramForbiddenError:
                    logger.warning("User %s blocked the bot, could not deliver invite link", user.tg_id)

        elif payment["status"] == "canceled":
            await session.execute(
                update(Transaction)
                .where(Transaction.id == tx.id, Transaction.status == "pending")
                .values(status="canceled")
            )
            await session.commit()

    return Response(status_code=200)
