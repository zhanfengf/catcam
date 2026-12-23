import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from .config import get_settings

log = logging.getLogger("catcam.notify")


def format_owner_message(title: str, when: datetime, pet_id: str,
                         details: list[str], clip_url: str | None = None,
                         recording: bool = False) -> str:
    """Keep existing owner alerts readable and consistent across both feeders."""
    if pet_id not in ("roll_roll", "peanut"):
        raise ValueError("invalid pet_id")
    location = "樓上｜花生機" if pet_id == "peanut" else "樓下｜Roll Roll 餵食機"
    local = when.astimezone(ZoneInfo("Asia/Hong_Kong"))
    lines = [title, f"🕐 時間：{local.strftime('%Y-%m-%d %H:%M')}（香港時間）",
             f"📍 位置：{location}", *details]
    if recording:
        lines.append(f"📹 錄影：{clip_url or '未能製作'}")
    return "\n".join(lines)


async def send(text: str) -> bool:
    """Push a short message to Telegram. No-op (and never raises) when the bot
    token / chat id aren't configured, so the rest of the app doesn't care
    whether notifications are turned on. Returns True only when Telegram
    accepts the message, so callers that de-duplicate alerts can persist their
    marker after a confirmed send."""
    s = get_settings()
    if not s.telegram_bot_token or not s.telegram_chat_id:
        return False
    url = f"https://api.telegram.org/bot{s.telegram_bot_token}/sendMessage"
    try:
        # CT 114 resolves api.telegram.org to an IPv6 address but has no IPv6
        # route, so a default client hangs until timeout. Binding the socket to
        # the IPv4 wildcard forces IPv4 (same effect as curl -4).
        transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
        async with httpx.AsyncClient(timeout=10.0, transport=transport) as client:
            resp = await client.post(url, json={
                "chat_id": s.telegram_chat_id,
                "text": text,
                "disable_web_page_preview": True,
            })
        if resp.status_code >= 400:
            log.warning("telegram sendMessage %s: %s",
                        resp.status_code, resp.text[:200])
            return False
        return True
    except httpx.RequestError as exc:
        log.warning("telegram notify failed (%s): %s", type(exc).__name__, exc)
        return False
