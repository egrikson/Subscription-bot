from aiogram.types import User as TgUser
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


async def get_or_create_user(session: AsyncSession, tg_user: TgUser) -> User:
    user = await session.get(User, tg_user.id)
    if user is None:
        user = User(
            tg_id=tg_user.id,
            username=tg_user.username,
            full_name=tg_user.full_name,
        )
        session.add(user)
        await session.flush()
        return user

    # Держим username/full_name в актуальном состоянии на случай их смены.
    if user.username != tg_user.username or user.full_name != tg_user.full_name:
        user.username = tg_user.username
        user.full_name = tg_user.full_name
    return user
