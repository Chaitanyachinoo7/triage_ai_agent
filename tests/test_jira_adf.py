from app.integrations.jira_client import adf_to_text


def test_adf_to_text_simple() -> None:
    adf = {
        "type": "doc",
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "Hello"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": "World"}]},
        ],
    }
    assert adf_to_text(adf) == "Hello\nWorld"

