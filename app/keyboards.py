from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.tariffs import TARIFFS

# "Оплата" и "Продлить" ведут в один и тот же поток выбора тарифа/оплаты —
# extend_subscription() сам разберётся, продлевать ли действующую подписку
# или начинать новую с сегодняшнего дня.
CB_PAY = "menu:pay"
CB_HISTORY = "menu:history"
CB_HOME = "menu:home"
CB_TARIFF_PREFIX = "tariff:"


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💳 Оплата", callback_data=CB_PAY)],
            [InlineKeyboardButton(text="📜 Прошлые транзакции", callback_data=CB_HISTORY)],
            [InlineKeyboardButton(text="🔄 Продлить", callback_data=CB_PAY)],
        ]
    )


def tariff_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{tariff.label} — {tariff.price_rub:.0f} ₽",
                callback_data=f"{CB_TARIFF_PREFIX}{tariff.code}",
            )
        ]
        for tariff in TARIFFS.values()
    ]
    rows.append([InlineKeyboardButton(text="🏠 Главная", callback_data=CB_HOME)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pay_link_keyboard(pay_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Перейти к оплате", url=pay_url)],
            [InlineKeyboardButton(text="🏠 Главная", callback_data=CB_HOME)],
        ]
    )


def home_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🏠 Главная", callback_data=CB_HOME)]]
    )
