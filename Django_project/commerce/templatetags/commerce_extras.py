from decimal import Decimal, InvalidOperation

from django import template


register = template.Library()


@register.filter
def money(value):
    try:
        amount = Decimal(value or 0)
    except (InvalidOperation, TypeError, ValueError):
        return value
    formatted = f'{amount:,.2f}'.replace(',', ' ').replace('.', ',')
    return f'{formatted} FCFA'


@register.filter
def percent_width(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = 0
    return max(0, min(number, 100))
