from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.keyboards import CB_HOME, main_menu_keyboard
from app.models import User
from app.services.users import get_or_create_user
from app.utils import utcnow

router = Router(name="start")

WELCOME_TEXT = (
    "Привет! Это бот подписки на закрытый канал.\n\n"
    "💳 Оплата — оформить подписку\n"
    "📜 Прошлые транзакции — история платежей\n"
    "🔄 Продлить — продлить текущую подписку\n\n"
    "{status}"
)


def _status_text(user: User) -> str:
    if user.subscription_end is None:
        return "Подписка пока не активна."
    end = user.subscription_end
    if end > utcnow():
        return f"Подписка активна до {end:%d.%m.%Y %H:%M} (UTC)."
    return f"Подписка закончилась {end:%d.%m.%Y %H:%M} (UTC)."


async def _menu_text(session: AsyncSession, tg_user) -> str:
    user = await get_or_create_user(session, tg_user)
    await session.commit()
    return WELCOME_TEXT.format(status=_status_text(user))


@router.message(CommandStart())
async def cmd_start(message: Message, session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session:
        text = await _menu_text(session, message.from_user)
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.callback_query(F.data == CB_HOME)
async def cb_home(callback: CallbackQuery, session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session:
        text = await _menu_text(session, callback.from_user)
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
    await callback.answer()
