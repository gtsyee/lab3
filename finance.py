"""Финансовая модель и проверка исходных данных."""

import re
from decimal import Decimal
from fractions import Fraction
from typing import NamedTuple


CENT = Decimal('0.01')
MAX_AMOUNT = Decimal('1000000000')
AMOUNT_RANGE = 'от 0 до 1 000 000 000 ₽'
NUMBER = re.compile(r'-?(?:[0-9]+|[0-9]{1,3}(?: [0-9]{3})+)([.,][0-9]+)?')


class InputError(ValueError):
    """Ошибка ввода с именем поля для выделения в форме."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


class DepositResult(NamedTuple):
    balance: Decimal
    principal: Decimal
    interest: Decimal


class LoanResult(NamedTuple):
    payment: Decimal
    total: Decimal
    overpayment: Decimal


class SavingsResult(NamedTuple):
    balance: Decimal
    contributed: Decimal
    interest: Decimal


def _number(text: str, field: str, label: str, places: int) -> Decimal:
    text = text.strip().replace('\u00a0', ' ').replace('\u202f', ' ')
    if not text:
        raise InputError(field, f'Заполните поле «{label}».')
    match = NUMBER.fullmatch(text) if len(text) <= 40 else None
    if match is None:
        raise InputError(field, f'«{label}» — введите число.')
    fraction = match.group(1)
    if fraction and not places:
        raise InputError(field, f'«{label}» — введите целое число.')
    if fraction and len(fraction) - 1 > places:
        message = f'«{label}» — до {places} знаков дробной части.'
        raise InputError(field, message)
    return Decimal(text.replace(' ', '').replace(',', '.'))


def _amount(text: str, field: str, label: str, minimum: Decimal) -> Fraction:
    value = _number(text, field, label, 2)
    if not minimum <= value <= MAX_AMOUNT:
        interval = 'от 0,01 до 1 000 000 000 ₽' if minimum else AMOUNT_RANGE
        raise InputError(field, f'«{label}» — допустимая сумма {interval}.')
    return Fraction(value)


def _term_and_rate(months: str, rate: str) -> tuple[int, Fraction]:
    yearly = _number(rate, 'rate', 'Ставка', 4)
    if not 0 <= yearly <= 100:
        raise InputError('rate', 'Ставка должна быть от 0 до 100 % годовых.')
    term = _number(months, 'months', 'Срок', 0)
    if not 1 <= term <= 600:
        raise InputError('months', 'Срок должен быть от 1 до 600 месяцев.')
    return int(term), Fraction(yearly) / 1200


def _money(amount: Fraction) -> Decimal:
    # Все результаты неотрицательны. Прибавляем половину копейки точно.
    numerator, denominator = amount.numerator, amount.denominator
    cents = (200 * numerator + denominator) // (2 * denominator)
    rubles, remainder = divmod(cents, 100)
    return Decimal(f'{rubles}.{remainder:02d}')


def deposit(principal: str, rate: str, months: str) -> DepositResult:
    """Вклад с ежемесячной капитализацией и без пополнений."""
    initial = _amount(principal, 'principal', 'Сумма вклада', CENT)
    term, monthly = _term_and_rate(months, rate)
    balance = initial * (1 + monthly) ** term
    interest = balance - initial
    return DepositResult(_money(balance), _money(initial), _money(interest))


def loan(principal: str, rate: str, months: str) -> LoanResult:
    """Кредит с равными ежемесячными платежами."""
    initial = _amount(principal, 'principal', 'Сумма кредита', CENT)
    term, monthly = _term_and_rate(months, rate)
    if monthly:
        payment = initial * monthly / (1 - (1 + monthly) ** (-term))
    else:
        payment = initial / term
    # Общую выплату вычисляем до округления ежемесячного платежа.
    total = payment * term
    return LoanResult(_money(payment), _money(total), _money(total - initial))


def savings(
    initial: str, contribution: str, rate: str, months: str
) -> SavingsResult:
    """Накопления с капитализацией и взносами в конце месяца."""
    start = _amount(initial, 'initial', 'Начальная сумма', Decimal(0))
    top_up = _amount(contribution, 'contribution', 'Взнос в месяц', Decimal(0))
    if not start and not top_up:
        raise InputError(
            'contribution', 'Укажите начальную сумму или взнос больше нуля.'
        )
    term, monthly = _term_and_rate(months, rate)
    contributed = start + top_up * term
    if monthly:
        growth = (1 + monthly) ** term
        balance = start * growth + top_up * (growth - 1) / monthly
    else:
        balance = contributed
    interest = balance - contributed
    return SavingsResult(
        _money(balance), _money(contributed), _money(interest)
    )
