from pages import badge, buy_button, price, product_card


def test_price_shows_two_decimals():
    assert price(1205) == "12.05 €"


def test_badge_has_small_rounded_style():
    assert 'class="badge badge-sm px-2 rounded"' in badge("New")


def test_sold_out_button_markup():
    assert buy_button(False) == '<button class="btn btn-muted" disabled>Sold out</button>'


def test_card_price_paragraph():
    assert '<p class="price text-lg">12.50 €</p>' in product_card("Mug", 1250, True)


def test_card_layout_classes():
    assert product_card("Mug", 1250, True).startswith('<article class="card shadow p-4">')


def test_card_shows_name():
    assert "Mug" in product_card("Mug", 1250, True)
