#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
المرحلة 1: التحقق المباشر من حالة كل أداة في قاعدة البيانات.

يفحص الرابط الرسمي لكل أداة (official_url) عبر طلب HTTP حقيقي،
ثم يحدّث عمود «حالة النشاط» في قاعدة البيانات ويضيف عمود «تاريخ التحقق».

التصنيف:
  - الرابط يعمل (2xx/3xx)        -> نشطة (تحقق آلي YYYY-MM-DD)
  - الرابط ميت (404/410)         -> متوقفة؟ (رابط ميت — تحقق آلي YYYY-MM-DD)
  - تعذر الوصول (مهلة/DNS/حظر)   -> تحتاج مراجعة (تعذر الوصول — تحقق آلي YYYY-MM-DD)

ملاحظة: هذا الفحص الآلي يغطي «هل الموقع حي؟». للتحقق العميق
(هل ما زالت الأداة موجودة؟ هل تغيّر سعرها؟) تتم مراجعة الأدوات
ذات الأولوية عبر بحث ويب مباشر في جلسات العمل.

الاستخدام:
  python3 pipeline/verify_tools.py                 # فحص كل الأدوات غير المفحوصة
  python3 pipeline/verify_tools.py --limit 50      # فحص 50 أداة فقط
  python3 pipeline/verify_tools.py --dry-run       # معاينة بدون حفظ
  python3 pipeline/verify_tools.py --workers 15    # سرعة الفحص (افتراضي 10)
"""

import argparse
import csv
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date

DB_PATH = os.path.join(os.path.dirname(__file__), "file1_processed_FINAL2_RECLASS.csv")
STATE_PATH = os.path.join(os.path.dirname(__file__), "verification_state.json")
BACKUP_PATH = DB_PATH + ".bak"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

COL_STATUS = "حالة النشاط"
COL_DATE = "تاريخ التحقق"
COL_URL = "official_url"
COL_NAME = "name"
COL_ID = "Tool_ID"


def check_url(url: str, timeout: int = 12) -> str:
    """يفحص رابطاً واحداً ويعيد: alive / dead / unreachable"""
    if not url or not url.startswith("http"):
        return "unreachable"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = resp.getcode()
            if 200 <= code < 400:
                return "alive"
            if code in (404, 410):
                return "dead"
            return "unreachable"
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return "dead"
        if e.code in (401, 403, 429):
            # الموقع موجود لكنه يحظر البوتات — يُعامل كحيّ يحتاج مراجعة بشرية
            return "alive"
        return "unreachable"
    except Exception:
        return "unreachable"


def load_state() -> dict:
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_state(state: dict) -> None:
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def main() -> int:
    parser = argparse.ArgumentParser(description="التحقق المباشر من حالة أدوات قاعدة البيانات")
    parser.add_argument("--limit", type=int, default=0, help="عدد الأدوات المراد فحصها (0 = الكل)")
    parser.add_argument("--workers", type=int, default=10, help="عدد الطلبات المتوازية")
    parser.add_argument("--dry-run", action="store_true", help="معاينة بدون حفظ التغييرات")
    parser.add_argument("--recheck", action="store_true", help="إعادة فحص الأدوات المفحوصة سابقاً")
    args = parser.parse_args()

    if not os.path.exists(DB_PATH):
        print(f"خطأ: قاعدة البيانات غير موجودة: {DB_PATH}", file=sys.stderr)
        return 1

    today = date.today().isoformat()
    state = load_state()

    with open(DB_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if COL_DATE not in fieldnames:
        fieldnames.append(COL_DATE)

    # تحديد الأدوات التي تحتاج فحصاً
    to_check = []
    for row in rows:
        tid = (row.get(COL_ID) or row.get(COL_NAME) or "").strip()
        if not args.recheck and state.get(tid, {}).get("date") == today:
            continue
        to_check.append(row)

    if args.limit:
        to_check = to_check[: args.limit]

    print(f"إجمالي الأدوات: {len(rows)} | بانتظار الفحص: {len(to_check)}")
    if not to_check:
        print("لا توجد أدوات جديدة للفحص اليوم.")
        return 0

    results = {}  # tid -> (classification, http_note)
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(check_url, (r.get(COL_URL) or "").strip()): r for r in to_check
        }
        for fut in as_completed(futures):
            row = futures[fut]
            tid = (row.get(COL_ID) or row.get(COL_NAME) or "").strip()
            results[tid] = fut.result()
            done += 1
            if done % 100 == 0 or done == len(to_check):
                print(f"  تم فحص {done}/{len(to_check)}...")

    # تطبيق النتائج على الصفوف
    counts = {"alive": 0, "dead": 0, "unreachable": 0}
    for row in rows:
        tid = (row.get(COL_ID) or row.get(COL_NAME) or "").strip()
        if tid not in results:
            continue
        cls = results[tid]
        counts[cls] += 1
        if cls == "alive":
            row[COL_STATUS] = f"نشطة (تحقق آلي {today})"
        elif cls == "dead":
            row[COL_STATUS] = f"متوقفة؟ (رابط ميت — تحقق آلي {today})"
        else:
            row[COL_STATUS] = f"تحتاج مراجعة (تعذر الوصول — تحقق آلي {today})"
        row[COL_DATE] = today
        state[tid] = {"date": today, "result": cls}

    print("\n=== ملخص الفحص ===")
    print(f"  نشطة:            {counts['alive']}")
    print(f"  متوقفة؟ (رابط ميت): {counts['dead']}")
    print(f"  تحتاج مراجعة:   {counts['unreachable']}")

    if args.dry_run:
        print("\n[وضع المعاينة] لم يتم حفظ أي تغييرات.")
        return 0

    if os.path.exists(DB_PATH):
        shutil.copy2(DB_PATH, BACKUP_PATH)
        print(f"تم إنشاء نسخة احتياطية: {BACKUP_PATH}")

    with open(DB_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    save_state(state)
    print(f"تم حفظ قاعدة البيانات المحدّثة: {DB_PATH}")
    print(f"تم حفظ حالة الفحص: {STATE_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
