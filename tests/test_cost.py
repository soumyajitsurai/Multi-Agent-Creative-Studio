from common.cost import image_cost, text_cost


class Message:
    def __init__(self, usage):
        self.usage_metadata = usage


class Details:
    def __init__(self, image_tokens, text_tokens):
        self.image_tokens = image_tokens
        self.text_tokens = text_tokens


class Usage:
    def __init__(self, input_tokens, output_tokens, image_tokens=0, text_tokens=0):
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.input_tokens_details = Details(image_tokens, text_tokens)


class ImageResponse:
    def __init__(self, usage):
        self.usage = usage


def test_text_cost_uses_the_published_writing_rates():
    message = Message({"input_tokens": 1_000_000, "output_tokens": 1_000_000, "input_token_details": {}})
    assert text_cost(message) == 0.75


def test_cached_writing_is_priced_lower():
    message = Message(
        {
            "input_tokens": 1_000_000,
            "output_tokens": 0,
            "input_token_details": {"cache_read": 1_000_000},
        }
    )
    assert text_cost(message) == 0.075


def test_text_cost_is_zero_without_usage():
    assert text_cost(object()) == 0.0


def test_image_cost_uses_the_published_picture_rates():
    response = ImageResponse(Usage(2_000_000, 1_000_000, image_tokens=1_000_000, text_tokens=1_000_000))
    assert image_cost(response) == 43.0


def test_image_cost_is_zero_without_usage():
    assert image_cost(ImageResponse(None)) == 0.0
