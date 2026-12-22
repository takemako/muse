#!/usr/bin/env python3
"""Local TTS server for Muse Gadgets (edge-tts -> MP3 stream)."""

import hmac
import logging
import os
import re
from aiohttp import web
import edge_tts

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("muse-tts")

TTS_KEY = os.environ.get("MUSE_TTS_KEY", "").strip()
TTS_VOICE = os.environ.get("MUSE_TTS_VOICE", "").strip() or "ja-JP-NanamiNeural"
TTS_RATE = os.environ.get("MUSE_TTS_RATE", "").strip() or "+0%"
PORT = int(os.environ.get("PORT", "8020"))


def clean_text(text: str) -> str:
    """Lightly strip Markdown syntax so edge-tts reads Japanese naturally."""
    text = re.sub(r"```[\s\S]*?```", " ", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[*_~#>]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


async def handle_health(request: web.Request) -> web.Response:
    return web.Response(text="ok\n")


async def handle_tts(request: web.Request) -> web.StreamResponse:
    if TTS_KEY:
        provided = request.headers.get("X-Key", "")
        if not hmac.compare_digest(provided, TTS_KEY):
            logger.warning("Unauthorized TTS request from %s", request.remote)
            return web.Response(status=401, text="Unauthorized\n")

    raw_text = ""
    try:
        if request.content_type == "application/json":
            data = await request.json()
            raw_text = str(data.get("text", ""))
        else:
            raw_text = await request.text()
    except Exception as exc:
        logger.warning("Invalid request body: %s", exc)
        return web.Response(status=400, text="Bad Request\n")

    text = clean_text(raw_text)
    if not text:
        return web.Response(status=400, text="Empty text\n")

    voice = request.headers.get("X-Voice", TTS_VOICE)
    logger.info("Synthesizing (%d chars, voice=%s): %s", len(text), voice, text[:60])

    communicate = edge_tts.Communicate(text, voice=voice, rate=TTS_RATE)
    response = web.StreamResponse(
        status=200,
        headers={"Content-Type": "audio/mpeg"},
    )
    prepared = False
    total_bytes = 0
    try:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                audio = chunk.get("data", b"")
                if not audio:
                    continue
                if not prepared:
                    await response.prepare(request)
                    prepared = True
                await response.write(audio)
                total_bytes += len(audio)
    except Exception as exc:
        logger.exception("TTS synthesis failed: %s", exc)
        if not prepared:
            return web.Response(status=502, text="TTS synthesis failed\n")
        return response

    if not prepared:
        logger.warning("edge-tts produced 0 audio bytes")
        return web.Response(status=502, text="No audio generated\n")

    await response.write_eof()
    logger.info("Streamed %d bytes MP3", total_bytes)
    return response


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/health", handle_health)
    app.router.add_post("/tts", handle_tts)
    return app


if __name__ == "__main__":
    if not TTS_KEY:
        logger.warning("MUSE_TTS_KEY is not set; requests are NOT authenticated!")
    logger.info("Starting muse-tts server on 0.0.0.0:%d (voice=%s)", PORT, TTS_VOICE)
    web.run_app(create_app(), host="0.0.0.0", port=PORT, print=None)
