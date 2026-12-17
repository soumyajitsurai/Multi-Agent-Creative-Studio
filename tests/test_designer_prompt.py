from agents.designer.graph import image_prompt


def test_image_prompt_names_the_product_and_bans_faces_logos_and_text(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = image_prompt(
        {
            "brief": {
                "product": "Morning beans",
                "audience": "a quiet kitchen",
                "voice": "Warm",
            },
            "captions": ["One quiet cup.", "Beans, not a rush.", "Warm, and unhurried."],
        }
    )
    prompt = result["prompt"]
    assert "Morning beans" in prompt
    assert "For: a quiet kitchen." in prompt
    assert "The picture should feel Warm." in prompt
    assert "Setting:" not in prompt
    assert "Mood:" not in prompt
    assert "One quiet cup." in prompt
    assert "No real faces." in prompt
    assert "No other brands' logos." in prompt
    assert "No text in the picture." in prompt
