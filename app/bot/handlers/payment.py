import re
import uuid

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.keyboards import CB_PAY, CB_TARIFF_PREFIX, pay_link_keyboard, tariff_keyboard
from app.models import Transaction
from app.services.users import get_or_create_user
from app.tariffs import get_tariff

router = Router(name="payment")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class PaymentStates(StatesGroup):
    waiting_email = State()


@router.callback_query(F.data == CB_PAY)
async def cb_pay_menu(callback: CallbackQuery) -> None:
    await callback.message.edit_text("Выберите тариф:", reply_markup=tariff_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith(CB_TARIFF_PREFIX))
async def cb_tariff_chosen(
    callback: CallbackQuery,
    state: FSMContext,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    tariff_code = callback.data.removeprefix(CB_TARIFF_PREFIX)
    try:
        get_tariff(tariff_code)
    except KeyError:
        await callback.answer("Неизвестный тариф", show_alert=True)
        return

    async with session_factory() as session:
        user = await get_or_create_user(session, callback.from_user)
        await session.commit()
        has_email = bool(user.email)

    if not has_email:
        await state.update_data(tariff_code=tariff_code)
        await state.set_state(PaymentStates.waiting_email)
        await callback.message.edit_text(
            "Для формирования чека укажите, пожалуйста, ваш e-mail "
            "(используется только для отправки чека об оплате):"
        )
        await callback.answer()
        return

    await callback.answer()
    await _create_pending_transaction(
        reply=callback.message,
        tg_user=callback.from_user,
        session_factory=session_factory,
        settings=settings,
        tariff_code=tariff_code,
    )


@router.message(PaymentStates.waiting_email)
async def on_email_entered(
    message: Message,
    state: FSMContext,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    email = (message.text or "").strip()
    if not EMAIL_RE.match(email):
        await message.answer("Похоже, это не e-mail. Попробуйте ещё раз, например: name@example.com")
        return

    data = await state.get_data()
    tariff_code = data.get("tariff_code")
    await state.clear()

    async with session_factory() as session:
        user = await get_or_create_user(session, message.from_user)
        user.email = email
        await session.commit()

    if not tariff_code:
        await message.answer("Что-то пошло не так, начните заново: /start")
        return

    await _create_pending_transaction(
        reply=message,
        tg_user=message.from_user,
        session_factory=session_factory,
        settings=settings,
        tariff_code=tariff_code,
    )


async def _create_pending_transaction(
    *,
    reply: Message,
    tg_user,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    tariff_code: str,
) -> None:
    """Создаёт запись о транзакции (status=pending) без обращения к ЮKassa —
    сам платёж и confirmation_token создаются на веб-странице /pay/{id} при её
    открытии (и обновляются там же, если токен устарел), см. app/web/routes/pay.py."""
    tariff = get_tariff(tariff_code)

    async with session_factory() as session:
        user = await get_or_create_user(session, tg_user)
        tx = Transaction(
            id=str(uuid.uuid4()),
            user_id=user.tg_id,
            tariff_code=tariff.code,
            amount_rub=tariff.price_rub,
            status="pending",
        )
        session.add(tx)
        await session.commit()
        tx_id = tx.id

    pay_url = f"{settings.public_base_url}/pay/{tx_id}"
    await reply.answer(
        f"Тариф: {tariff.label} — {tariff.price_rub:.0f} ₽\n\n"
        "Нажмите «Перейти к оплате» и выберите способ оплаты (СБП или карта).",
        reply_markup=pay_link_keyboard(pay_url),
    )
