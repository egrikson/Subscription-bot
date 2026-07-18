from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Tariff:
    code: str
    label: str
    months: int
    price_rub: Decimal


# Цены — заглушки, отредактируйте под свои. Порядок словаря = порядок кнопок.
TARIFFS: dict[str, Tariff] = {
    "1m": Tariff(code="1m", label="1 месяц", months=1, price_rub=Decimal("499.00")),
    "3m": Tariff(code="3m", label="3 месяца", months=3, price_rub=Decimal("1299.00")),
    "12m": Tariff(code="12m", label="12 месяцев", months=12, price_rub=Decimal("3999.00")),
}


def get_tariff(code: str) -> Tariff:
    tariff = TARIFFS.get(code)
    if tariff is None:
        raise KeyError(f"Unknown tariff code: {code}")
    return tariff
