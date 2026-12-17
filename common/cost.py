"""Dollar estimate from a model reply. Not the provider's bill. Search is not included."""

PER_MILLION = 1_000_000

# Published standard rates, dollars per 1M tokens. December 16, 2026.
TEXT_INPUT = 0.15
TEXT_CACHED = 0.075
TEXT_OUTPUT = 0.60
IMAGE_INPUT = 8.00
IMAGE_TEXT_INPUT = 5.00
IMAGE_OUTPUT = 30.00


def _count(value) -> int:
    try:
        return max(int(value or 0), 0)
    except (TypeError, ValueError):
        return 0


def text_cost(message) -> float:
    usage = getattr(message, "usage_metadata", None) or {}
    if not isinstance(usage, dict):
        return 0.0
    details = usage.get("input_token_details") or {}
    if not isinstance(details, dict):
        details = {}
    incoming = _count(usage.get("input_tokens"))
    outgoing = _count(usage.get("output_tokens"))
    cached = min(_count(details.get("cache_read")), incoming)
    fresh = incoming - cached
    return (fresh * TEXT_INPUT + cached * TEXT_CACHED + outgoing * TEXT_OUTPUT) / PER_MILLION


def image_cost(response) -> float:
    usage = getattr(response, "usage", None)
    if usage is None:
        return 0.0
    details = getattr(usage, "input_tokens_details", None)
    image_in = _count(getattr(details, "image_tokens", 0))
    text_in = _count(getattr(details, "text_tokens", 0))
    incoming = _count(getattr(usage, "input_tokens", 0))
    outgoing = _count(getattr(usage, "output_tokens", 0))
    if image_in + text_in == 0:
        image_in = incoming
    return (image_in * IMAGE_INPUT + text_in * IMAGE_TEXT_INPUT + outgoing * IMAGE_OUTPUT) / PER_MILLION
