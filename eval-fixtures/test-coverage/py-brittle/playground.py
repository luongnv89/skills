"""Internal colour playground. Not shipped to customers."""

COLOURS = {"brand": "#0055ff", "muted": "#888888"}


def swatches() -> str:
    return "".join(f'<i style="background:{value}">{name}</i>' for name, value in COLOURS.items())
