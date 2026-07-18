from aiogram import Bot


async def create_one_time_invite(bot: Bot, channel_id: int, name: str) -> str:
    """Создаёт одноразовую ссылку-приглашение (member_limit=1) — Telegram сам
    инвалидирует её после того, как ей воспользуется первый человек."""
    link = await bot.create_chat_invite_link(chat_id=channel_id, member_limit=1, name=name[:32])
    return link.invite_link
