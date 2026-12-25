# NOVA FORGE Store

متجر تطبيقات أندرويد مفتوح المصدر، بواجهة عربية أولاً، API موحّد، ولوحة إدارة لرفع APK ونشره.

> هذا المستودع مستقل عن `tempmail-pro`، ويمكن ربطه بنفس السيرفر وقناة تيليجرام لاحقاً.

## ما يعمل الآن

- كتالوج ويب متجاوب (هاتف/تابلت/حاسوب) بواجهة RTL.
- بحث بالاسم أو الحزمة أو الوصف، فئات، وسوم، وفلتر «مفتوح المصدر».
- صفحة تطبيق: الأيقونة، الوصف، الإصدار، الحجم، الحزمة، الترخيص، المصدر، الصلاحيات، لقطات الشاشة، وسجل الإصدارات.
- رفع APK من لوحة الإدارة، مع استخراج تلقائي للحزمة والإصدار والصلاحيات والأيقونة.
- تقييمات ومراجعات عامة مع تحديث متوسط التقييم تلقائياً.
- حساب SHA-256 لكل ملف، وتنزيل مباشر مع ترويسة البصمة.
- نشر/إخفاء التطبيقات، وإضافة إصدارات جديدة مع تعطيل الإصدار السابق.
- نشر تلقائي اختياري إلى قناة تيليجرام عند النشر.
- API جاهز لتطبيق Android المستقبلي.
- Docker Compose مع PostgreSQL.

## التشغيل السريع

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
cp .env.example .env
# عدّل ADMIN_TOKEN في .env
.venv/bin/uvicorn app.main:app --reload
```

افتح:

- الموقع: <http://127.0.0.1:8000>
- لوحة الإدارة: <http://127.0.0.1:8000/admin>
- توثيق API: <http://127.0.0.1:8000/docs>

## Docker

```bash
cp .env.example .env
# عدّل ADMIN_TOKEN و POSTGRES_PASSWORD
docker compose up --build -d
```

ثم افتح <http://127.0.0.1:8080>.

## إعداد لوحة الإدارة

1. ضع قيمة قوية في `ADMIN_TOKEN`.
2. افتح `/admin`.
3. أدخل المفتاح واضغط «حفظ».
4. ارفع APK واملأ البيانات، ثم اختر «نشر مباشرة بعد الرفع».

كل رفع يمر عبر:

```text
APK → حفظ مؤقت → قراءة AndroidManifest → SHA-256 → حفظ دائم → إصدار جديد
```

## واجهة API

| الطريقة | المسار | الوصف |
|---|---|---|
| GET | `/api/v1/health` | حالة الخدمة |
| GET | `/api/v1/categories` | الفئات |
| GET | `/api/v1/apps?q=&category=&open_source=&sort=&page=` | كتالوج التطبيقات |
| GET | `/api/v1/apps/{slug}` | تفاصيل تطبيق |
| GET | `/api/v1/apps/{slug}/versions` | الإصدارات |
| GET | `/api/v1/apps/{slug}/reviews` | المراجعات |
| POST | `/api/v1/apps/{slug}/reviews` | إضافة تقييم (JSON) |
| GET | `/api/v1/apps/{slug}/download` | تحميل APK |
| GET | `/api/v1/stats` | إحصاءات |
| GET | `/api/v1/admin/apps` | كل التطبيقات (يتطلب مفتاحاً) |
| POST | `/api/v1/admin/apps` | رفع تطبيق جديد (multipart) |
| POST | `/api/v1/admin/apps/{slug}/releases` | إضافة إصدار |
| PATCH | `/api/v1/admin/apps/{slug}` | تعديل البيانات |
| POST | `/api/v1/admin/apps/{slug}/publish` | نشر |
| POST | `/api/v1/admin/apps/{slug}/unpublish` | إخفاء |
| DELETE | `/api/v1/admin/apps/{slug}` | حذف |

إدارة API تحتاج الترويسة:

```http
X-Admin-Token: <ADMIN_TOKEN>
```

مثال رفع:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/admin/apps \
  -H "X-Admin-Token: $ADMIN_TOKEN" \
  -F "name=Torus TV Browser" \
  -F "category_slug=tv" \
  -F "description=متصفح تلفاز مفتوح المصدر" \
  -F "source_url=https://github.com/..." \
  -F "license=GPL-3.0" \
  -F "apk=@app.apk" \
  -F "publish=true"
```

## الإعدادات

| المتغير | الافتراضي | الوظيفة |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/store.db` | قاعدة البيانات |
| `STORAGE_DIR` | `./data` | تخزين APK والأيقونات والصور |
| `ADMIN_TOKEN` | `change-me-now` | مفتاح لوحة الإدارة |
| `PUBLIC_BASE_URL` | `http://127.0.0.1:8000` | رابط الموقع في المنشورات |
| `TELEGRAM_BOT_TOKEN` | فارغ | نشر تلقائي اختياري |
| `TELEGRAM_CHANNEL_ID` | فارغ | القناة |
| `TELEGRAM_REQUEST_URL` | رابط البوت | زر طلب تعديل/إنشاء تطبيق |
| `MAX_APK_MB` | `80` | حد حجم الرفع |

## HTTPS والنطاق

شغّل الخدمة خلف reverse proxy مثل Caddy أو Nginx. مثال Caddy:

```caddyfile
store.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Caddy يتولى شهادة HTTPS تلقائياً. لا تفتح `/admin` للعامة دون حماية إضافية مثل VPN أو Basic Auth.

## الأمان والتراخيص

- المتجر مخصص للتطبيقات **مفتوحة المصدر** فقط.
- لا ترفع تطبيقات مقرصنة أو معدّلة دون إذن.
- احتفظ برابط المصدر والترخيص لكل تطبيق.
- تحقق من توقيع APK وبصمة SHA-256 قبل النشر.
- راجع الصلاحيات قبل اعتماد أي تطبيق.
- لا تضع `ADMIN_TOKEN` في الكود أو المستودع.

## البنية

```text
app/
  main.py          تشغيل FastAPI
  models.py        App / Release / Category
  apk.py           قراءة APK والأيقونة
  storage.py       تخزين آمن + SHA-256
  routers/public.py
  routers/admin.py
  web.py           صفحات الموقع
  templates/       واجهة RTL
  static/
tests/
```

## الخطوات التالية

- تطبيق Android (Kotlin + Compose) يستهلك نفس API.
- تقييمات ومراجعات.
- حسابات مطوّرين ولوحة رفع مستقلة.
- فحص أمني أعمق للـ APK.
- إشعارات التحديثات.
- مستودع F-Droid اختياري.

## الترخيص

MIT — راجع `LICENSE`.
