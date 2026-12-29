import pytest

from safari_ui import plain


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("plain “text” — é", "plain “text” — é"),
        ("Done 🎉🎉!", "Done :party popper: :party popper:!"),
        ("so🔥hot", "so :fire: hot"),
        ("👍🏽 ok", ":thumbs up: ok"),
        ("👩‍💻", ":woman: :personal computer:"),
        ("𝓯𝓪𝓷𝓬𝔂", "fancy"),
        ("e\u0301", "é"),
        ("🇫🇷", "FR"),
        ("안녕 하세요 friend", "[Korean text] friend"),
        ("漢字とカナ", "[Japanese text]"),
        ("a\nb 🎉", "a\nb :party popper:"),
        ("Vraiment\u202f?\u3000Oui\u2028!", "Vraiment ? Oui\n!"),
        ("", ""),
    ],
)
def test_plain(text, shown):
    assert plain(text) == shown
