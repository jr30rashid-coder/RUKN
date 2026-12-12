#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
المرحلة 2: نشر أدوات قاعدة البيانات على قناة تلجرام — على دفعات متمهّلة.

ينشر الأدوات «النشطة» فقط (بعد التحقق)، مرتبة من الأعلى تقييماً،
وبإيقاع بطيء ومدروس: دفعة محدودة الحجم، وفاصل زمني بين الرسائل،
مع ملف حالة يمنع إعادة نشر أي أداة مرتين.

الإعداد (مرة واحدة):
  1. انسخ config.example.json إلى config.json واملأ bot_token و channel_id
  2. أنشئ بوتاً عبر @BotFather واحصل على التوكن
  3. أضف البوت كمسؤول في قناتك (صلاحية النشر) ثم أرسل رسالة تجريبية

الاستخدام:
  python3 pipeline/publish_telegram.py --dry-run        # معاينة الرسائل بدون إرسال
  python3 pipeline/publish_telegram.py --limit 5        # نشر 5 أدوات فقط
  python3 pipeline/publish_telegram.py                  # نشر دفعة كاملة (حسب الإعداد)

لجدولة النشر تلقائياً (دفعة يومياً مثلاً) استخدم cron أو Task Scheduler:
  0 9 * * * cd /path/to/RUKN && python3 pipeline/publish_telegram.py >> pipeline/publish.log 2>&1
"""

import argparse
import csv
import hashlib
import html
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "file1_processed_FINAL2_RECLASS.csv")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
STATE_PATH = os.path.join(BASE_DIR, "published_state.json")

COL_ID = "Tool_ID"
COL_NAME = "name"
COL_DESC = "description"
COL_URL = "official_url"
COL_RATING = "rating"
COL_PRICING = "pricing_model"
COL_CATS = "categories"
COL_STATUS = "حالة النشاط"
COL_SECTION = "القسم الرئيسي"
COL_VERIFIED_DATE = "تاريخ التحقق"


def load_config() -> dict:
    """يقرأ الإعداد من config.json، مع أولوية لمتغيرات البيئة (أسرار GitHub Actions)."""
    cfg = {}
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
    # متغيرات البيئة لها الأولوية (تُستخدم في GitHub Actions عبر Secrets)
    token = os.environ.get("TELEGRAM_BOT_TOKEN") or cfg.get("bot_token")
    channel = os.environ.get("TELEGRAM_CHANNEL_ID") or cfg.get("channel_id")
    if not token or token == "ضع_التوكن_هنا":
        print("خطأ: لم يتم ضبط توكن البوت (config.json أو متغير TELEGRAM_BOT_TOKEN)", file=sys.stderr)
        sys.exit(1)
    if not channel or channel == "ضع_معرف_القناة_هنا":
        print("خطأ: لم يتم ضبط معرف القناة (config.json أو متغير TELEGRAM_CHANNEL_ID)", file=sys.stderr)
        sys.exit(1)
    cfg["bot_token"] = token
    cfg["channel_id"] = channel
    return cfg


def load_state() -> dict:
    """ملف الحالة: {tool_id: {published_at, data_hash}} — يمنع التكرار إلا عند تحديث البيانات."""
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, encoding="utf-8") as f:
                data = json.load(f)
            # توافق مع الصيغة القديمة (قائمة معرفات)
            if isinstance(data, dict) and "published_ids" in data:
                return {tid: {"published_at": "", "data_hash": ""} for tid in data["published_ids"]}
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    return {}


def save_state(state: dict) -> None:
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def data_hash(row: dict) -> str:
    """بصمة بيانات الأداة — تتغير عند أي تحديث جوهري في بياناتها."""
    key_fields = [
        "name", "description", "official_url", "rating", "pricing_model",
        "pricing_details", "features", "use_cases", "pros", "cons",
        "categories", "القسم الرئيسي", "التصنيف الفرعي", "حالة النشاط",
        "ما_هي", "فائدتها", "لمن_تناسب", COL_VERIFIED_DATE,
    ]
    blob = "|".join((row.get(c) or "").strip() for c in key_fields)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def rating_value(row: dict) -> float:
    try:
        return float(row.get(COL_RATING) or 0)
    except ValueError:
        return 0.0


def is_publishable(row: dict, only_verified: bool) -> bool:
    status = (row.get(COL_STATUS) or "").strip()
    if not status.startswith("نشطة"):
        return False
    if only_verified:
        # لا يكفي وجود كلمة «تحقق» في الحالة القديمة؛ يجب أن تحمل الأداة
        # تاريخ تحقق صريحاً بعد مراجعة البيانات، وإلا تبقى خارج طابور النشر.
        if "تحقق" not in status:
            return False
        verified_on = (row.get(COL_VERIFIED_DATE) or "").strip()
        try:
            date.fromisoformat(verified_on)
        except ValueError:
            return False
    return True


def format_message(row: dict) -> str:
    """تنسيق رسالة الأداة بقالب تعليمي (لا ترويجي) بصيغة HTML لتلجرام."""
    name = html.escape((row.get(COL_NAME) or "").strip())
    what = html.escape((row.get("ما_هي") or "").strip())
    benefit = html.escape((row.get("فائدتها") or "").strip())
    who = html.escape((row.get("لمن_تناسب") or "").strip())
    pricing = html.escape((row.get(COL_PRICING) or "").strip())
    pricing_details = html.escape((row.get("pricing_details") or "").strip())
    rating = (row.get(COL_RATING) or "").strip()
    section = html.escape((row.get(COL_SECTION) or "").strip())
    verified_date = html.escape((row.get(COL_VERIFIED_DATE) or "").strip())

    # ماذا تفعل؟ — من عمود الميزات مقسمة إلى نقاط
    features_raw = (row.get("features") or "").strip()
    feature_items = [f.strip() for f in features_raw.replace("؛", ";").split(";") if f.strip()]
    feature_items = feature_items[:5]

    lines = [f"🎓 <b>أداة تعليمية: {name}</b>", ""]
    if what:
        lines += ["📌 <b>ما هي؟</b>", what, ""]
    if feature_items:
        lines += ["⚙️ <b>ماذا تفعل؟</b>"]
        lines += [f"• {html.escape(f)}" for f in feature_items]
        lines += [""]
    if benefit:
        lines += ["💡 <b>فائدتها:</b>", benefit, ""]
    if who:
        lines += ["👥 <b>لمن تناسب؟</b>", who, ""]
    meta = []
    if pricing:
        meta.append(f"💰 <b>السعر:</b> {pricing}")
    if pricing_details:
        meta.append(pricing_details)
    if rating and rating not in ("غير متوفر", "0", "0.0"):
        meta.append(f"⭐ <b>التقييم:</b> {rating}/5")
    if section:
        meta.append(f"📂 <b>المجال:</b> {section}")
    lines += meta
    if verified_date:
        lines += ["", f"✅ تم التحقق من البيانات بتاريخ {verified_date} من الموقع الرسمي"]
    lines += ["#ذكاء_اصطناعي #تعلم_الذكاء_الاصطناعي"]
    text = "\n".join(lines)
    # حد تلجرام 4096 حرفاً
    if len(text) > 4000:
        text = text[:4000].rsplit("\n", 1)[0]
    return text


def send_message(token: str, channel_id, text: str, url: str) -> dict:
    """إرسال رسالة واحدة عبر Telegram Bot API مع زر رابط."""
    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": str(channel_id),
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    }
    if url:
        payload["reply_markup"] = json.dumps(
            {"inline_keyboard": [[{"text": "🌐 زيارة الموقع الرسمي", "url": url}]]},
            ensure_ascii=False,
        )
    data = urllib.parse.urlencode(payload).encode("utf-8")
    req = urllib.request.Request(api_url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="نشر أدوات قاعدة البيانات على تلجرام على دفعات")
    parser.add_argument("--dry-run", action="store_true", help="معاينة الرسائل بدون إرسال")
    parser.add_argument("--limit", type=int, default=0, help="عدد الأدوات في هذه الدفعة (0 = حسب الإعداد)")
    parser.add_argument("--batch-size", type=int, default=0, help="تجاوز حجم الدفعة من الإعداد")
    args = parser.parse_args()

    cfg = load_config()
    token = cfg["bot_token"]
    channel_id = cfg["channel_id"]
    batch_size = args.batch_size or int(cfg.get("batch_size", 15))
    delay_between = float(
        os.environ.get("TELEGRAM_DELAY_BETWEEN_MESSAGES_SEC")
        or cfg.get("delay_between_messages_sec", 1800)
    )
    only_verified = bool(cfg.get("only_verified", True))

    if not os.path.exists(DB_PATH):
        print(f"خطأ: قاعدة البيانات غير موجودة: {DB_PATH}", file=sys.stderr)
        return 1

    with open(DB_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    published = load_state()

    candidates = []
    for row in rows:
        tid = (row.get(COL_ID) or row.get(COL_NAME) or "").strip()
        # لا يُعاد نشر الأداة إلا إذا تغيّرت بياناتها منذ آخر نشر (بصمة البيانات)
        if tid in published and published[tid].get("data_hash") == data_hash(row):
            continue
        if is_publishable(row, only_verified):
            candidates.append(row)

    # الأعلى تقييماً أولاً
    candidates.sort(key=rating_value, reverse=True)
    batch = candidates[:batch_size] if args.limit == 0 else candidates[: args.limit]

    print(f"الأدوات الجاهزة للنشر: {len(candidates)} | حجم هذه الدفعة: {len(batch)}")
    if not batch:
        print("لا توجد أدوات جديدة جاهزة للنشر.")
        return 0

    if args.dry_run:
        print("\n===== معاينة (لن يتم الإرسال) =====\n")
        for row in batch[:3]:
            print(format_message(row))
            print("\n" + "-" * 50 + "\n")
        print(f"سيتم إرسال {len(batch)} رسالة عند التشغيل الفعلي.")
        return 0

    sent = 0
    failed = 0
    for i, row in enumerate(batch, 1):
        tid = (row.get(COL_ID) or row.get(COL_NAME) or "").strip()
        text = format_message(row)
        url = (row.get(COL_URL) or "").strip()
        try:
            result = send_message(token, channel_id, text, url)
            if result.get("ok"):
                published[tid] = {
                    "published_at": datetime.now().isoformat(timespec="seconds"),
                    "data_hash": data_hash(row),
                }
                sent += 1
                print(f"[{i}/{len(batch)}] تم نشر: {row.get(COL_NAME)}")
            else:
                failed += 1
                print(f"[{i}/{len(batch)}] فشل: {row.get(COL_NAME)} -> {result.get('description')}")
        except urllib.error.HTTPError as e:
            failed += 1
            body = e.read().decode("utf-8", "ignore")[:200]
            print(f"[{i}/{len(batch)}] خطأ HTTP {e.code}: {row.get(COL_NAME)} -> {body}")
            if e.code == 429:
                # تجاوز حد المعدل — انتظر ثم تابع
                try:
                    wait = json.loads(body).get("parameters", {}).get("retry_after", 30)
                except Exception:
                    wait = 30
                print(f"  انتظار {wait} ثانية بسبب حد المعدل...")
                time.sleep(wait)
        except Exception as e:
            failed += 1
            print(f"[{i}/{len(batch)}] خطأ: {row.get(COL_NAME)} -> {e}")

        save_state(published)  # حفظ فوري بعد كل رسالة — آمن ضد الانقطاع
        if i < len(batch):
            time.sleep(delay_between)

    print(f"\n=== اكتملت الدفعة ===\n  تم النشر: {sent} | فشل: {failed} | المتبقي: {len(candidates) - sent}")
    # أعد رمز فشل لكي يعرض GitHub Actions إخفاق الإرسال بوضوح؛
    # تبقى الحالة محفوظة بعد كل رسالة ناجحة قبل الخروج.
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
