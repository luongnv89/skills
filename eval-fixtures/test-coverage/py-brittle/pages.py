"""HTML fragments of the shop page."""
from html import escape


def price(cents: int) -> str:
    """Format cents as euros: 1250 -> 12.50 €."""
    return f"{cents // 100}.{cents % 100:02d} €"


def badge(text: str) -> str:
    """Small label shown on a product card."""
    return f'<span class="badge badge-sm px-2 rounded">{escape(text)}</span>'


def buy_button(in_stock: bool) -> str:
    """The buy button. It cannot be pressed when the product is sold out."""
    if in_stock:
        return '<button class="btn btn-primary">Buy</button>'
    return '<button class="btn btn-muted" disabled>Sold out</button>'


def product_card(name: str, cents: int, in_stock: bool) -> str:
    """One product: name, price and buy button."""
    return (
        '<article class="card shadow p-4">'
        f'<h3 class="title">{escape(name)}</h3>'
        f'<p class="price text-lg">{price(cents)}</p>'
        f"{buy_button(in_stock)}"
        "</article>"
    )
