import html
import json
import logging

import httpx

from app.config import Settings
from app.models import App, Release

logger = logging.getLogger(__name__)


def publish_app(settings: Settings, app: App, release: Release) -> None:
    if not settings.telegram_bot_token or not settings.telegram_channel_id:
        return
    base = settings.public_base_url.rstrip("/")
    app_url = f"{base}/app/{app.slug}"
    caption = (
        f"🤖 <b>NOVA FORGE Store</b> — منشور تلقائي\n\n"
        f"📱 <b>{html.escape(app.name)}</b>\n"
        f"📦 الإصدار: <b>{html.escape(release.version_name)}</b>\n"
        f"💾 الحجم: {release.size_bytes / (1024 * 1024):.1f} MB\n"
        f"📄 الترخيص: {html.escape(app.license or 'غير محددة')}\n"
        f"🔓 مفتوح المصدر: {'نعم' if app.is_open_source else 'لا'}\n\n"
        f"📝 هل تريد تعديل هذا التطبيق أو إنشاء تطبيق مشابه؟ اضغط الزر بالأسفل."
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "⬇️ تحميل التطبيق", "url": app_url}],
            [{"text": "📝 اطلب تعديل أو أنشئ تطبيق", "url": settings.telegram_request_url}],
        ]
    }
    if app.source_url:
        keyboard["inline_keyboard"].append([{"text": "🌐 المصدر المفتوح", "url": app.source_url}])

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    payload = {
        "chat_id": settings.telegram_channel_id,
        "text": caption,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
        "reply_markup": json.dumps(keyboard, ensure_ascii=False),
    }
    try:
        response = httpx.post(url, data=payload, timeout=30)
        response.raise_for_status()
    except Exception:
        logger.exception("Telegram publish failed for %s", app.slug)
