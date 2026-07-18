from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.keyboards import CB_HISTORY, home_keyboard
from app.models import Transaction
from app.tariffs import get_tariff

router = Router(name="history")

STATUS_LABELS = {
    "pending": "⏳ ожидает оплаты",
    "succeeded": "✅ оплачено",
    "canceled": "✖️ отменено",
}

HISTORY_LIMIT = 10


@router.callback_query(F.data == CB_HISTORY)
async def cb_history(
    callback: CallbackQuery, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    async with session_factory() as session:
        transactions = await session.scalars(
            select(Transaction)
            .where(Transaction.user_id == callback.from_user.id)
            .order_by(Transaction.created_at.desc())
            .limit(HISTORY_LIMIT)
        )
        transactions = list(transactions)

    if not transactions:
        text = "У вас пока нет транзакций."
    else:
        lines = ["Ваши последние транзакции:\n"]
        for tx in transactions:
            tariff_label = get_tariff(tx.tariff_code).label
            status = STATUS_LABELS.get(tx.status, tx.status)
            lines.append(
                f"{tx.created_at:%d.%m.%Y %H:%M} — {tariff_label}, {tx.amount_rub:.0f} ₽ — {status}"
            )
        text = "\n".join(lines)

    await callback.message.edit_text(text, reply_markup=home_keyboard())
    await callback.answer()
