import base64
import io

import httpx
from PIL import Image

from BACKEND.providers.base import GenerationRequest
from BACKEND.providers.gemini import GeminiProvider


def test_gemini_saves_furnished_room_and_panorama(tmp_path):
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), "red").save(buffer, "PNG")
    reply = {"candidates": [{"content": {"parts": [
        {"inlineData": {"data": base64.b64encode(buffer.getvalue()).decode()}}]}}]}
    source = tmp_path / "room.png"
    source.write_bytes(buffer.getvalue())
    provider = GeminiProvider("key", "model", httpx.MockTransport(lambda _: httpx.Response(200, json=reply)))

    result = provider.generate(
        GenerationRequest(source, tmp_path / "out.jpg", "modern", "", 1, "model"),
        lambda *_: None,
        lambda: False,
    )

    assert result.image_path.is_file()
    assert Image.open(result.metadata["pano_source"]).size == (2048, 1024)
