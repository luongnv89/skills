from playground import COLOURS, swatches


def test_swatches_lists_every_colour():
    assert all(name in swatches() for name in COLOURS)
