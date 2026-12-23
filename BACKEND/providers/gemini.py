"""Furnishes an empty-room photo and builds a 360 panorama with Gemini image models."""

from __future__ import annotations

import base64
import io

import httpx
from PIL import Image

from .base import GenerationProvider, GenerationResult, ProviderError

URL = "https://generativelanguage.googleapis.com/v1/models/{model}:generateContent"


class GeminiProvider(GenerationProvider):
    name = "gemini"
    display_name = "Gemini image model"

    def __init__(self, api_key: str, model: str, transport: httpx.BaseTransport | None = None):
        self.api_key = api_key
        self.model = model
        self.transport = transport

    def generate(self, request, progress, cancelled) -> GenerationResult:
        if not self.api_key:
            raise ProviderError("Set GEMINI_API_KEY and restart the server.")
        self.ensure_not_cancelled(cancelled)
        progress(10, "Adding furniture")
        furnished = self._edit(
            Image.open(request.source_path),
            "This is a photo of an empty room. Add furniture and decor to it. "
            "Keep the walls, windows, doors, floor plan and camera angle exactly as they are. "
            + request.prompt,
        )
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        furnished.save(request.output_path, "JPEG", quality=93)

        self.ensure_not_cancelled(cancelled)
        progress(55, "Building the 360 view")
        pano = self._edit(
            furnished,
            "Turn this furnished room into one seamless 360-degree equirectangular panorama taken "
            "from the middle of the same room. Keep the same furniture, materials and lighting. "
            "Invent the unseen walls consistently. The left and right edges must join.",
            aspect="21:9",
        )
        pano_path = request.output_path.with_name("panorama_ai.jpg")
        pano.resize((2048, 1024), Image.Resampling.LANCZOS).save(pano_path, "JPEG", quality=92)
        progress(100, "Ready")
        return GenerationResult(request.output_path, {"provider": self.name, "pano_source": str(pano_path)})

    def _edit(self, image: Image.Image, prompt: str, aspect: str = "") -> Image.Image:
        image = image.convert("RGB")
        image.thumbnail((2048, 2048))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=92)
        body: dict = {
            "contents": [{"parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buffer.getvalue()).decode()}},
            ]}],
        }
        if aspect:
            body["generationConfig"] = {"responseFormat": {"image": {"aspectRatio": aspect}}}
        with httpx.Client(timeout=300.0, transport=self.transport) as client:
            response = client.post(URL.format(model=self.model), json=body, headers={"x-goog-api-key": self.api_key})
        if response.status_code != 200:
            raise ProviderError(f"Gemini error {response.status_code}: {response.text[:300]}")
        for candidate in response.json().get("candidates", []):
            for part in candidate.get("content", {}).get("parts", []):
                data = part.get("inlineData") or part.get("inline_data")
                if data and not part.get("thought"):
                    return Image.open(io.BytesIO(base64.b64decode(data["data"]))).convert("RGB")
        raise ProviderError("Gemini returned no image. Try another photo.")
