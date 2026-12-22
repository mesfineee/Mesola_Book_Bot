import asyncio
import json
import os
import sqlite3
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "bot_data.db"

BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_TELEGRAM_BOT_TOKEN")
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "0"))

BRAND_NAME = "Mesola Technology"
CURRENCY = "ETB"
CHANNELS_TEXT = "@mesolatech | @Mesola_Tech"

COURSES = {
    "capcut": {
        "title_am": "CapCut ቪዲዮ ኤዲቲንግ",
        "title_en": "CapCut Video Editing",
        "price": 350,
        "file": "CAPCUT FULL COARSE.pdf",
        "summary_am": "ታይምላይን ኤዲቲንግ፣ ካፕሽን፣ ትራንዚሽን፣ የድምጽ ማመጣጠን እና ኤክስፖርት።",
    },
    "mobile_sw": {
        "title_am": "ሞባይል ሶፍትዌር (Mobile Software)",
        "title_en": "Mobile Software",
        "price": 300,
        "file": "MOBILE SOFTWARE FULL COARSE IN AMHARIC.pdf",
        "summary_am": "ፍላሺንግ መሰረታዊያን፣ ዲያግኖስቲክስ፣ ባክአፕ እና ደህንነቱ የተጠበቀ አሰራር።",
    },
    "basic": {
        "title_am": "መሰረታዊ የኮምፒውተር ክህሎት (Basic)",
        "title_en": "Basic Computer Skills",
        "price": 300,
        "file": "BASIC COMPUTER SKILLS FULL COARSE.pdf",
        "summary_am": "ሃርድዌር፣ ዊንዶውስ፣ ታይፒንግ፣ Word፣ Excel፣ PowerPoint እና ደህንነት።",
    },
    "research": {
        "title_am": "የጥናት እና ፕሮፖዛል ጽሑፍ (Research)",
        "title_en": "Research & Proposal Writing",
        "price": 300,
        "file": "Research_and_Proposal_Writing_IN_Amharic.pdf",
        "summary_am": "ችግር መለየት፣ ናሙና፣ ስታቲስቲክስ፣ APA 7፣ Word ቅርጸት እና ፕሮፖዛል።",
    },
    "graphics": {
        "title_am": "ግራፊክስ ዲዛይን (Graphics Design)",
        "title_en": "Graphics Design",
        "price": 400,
        "file": "GRAPHICS DESIGN FULL COARSE_ADOBE PHOTOSHOP.pdf",
        "summary_am": "ሌይአውት፣ ታይፖግራፊ፣ ቀለም፣ ፍላየር፣ የሶሻል ሚዲያ ዲዛይን እና ብራንዲንግ።",
    },
}

BUNDLES = {
    "bundle_all": {
        "title_am": "ሙሉ የ5 ኮርሶች ጥቅል (Full 5-Course Bundle)",
        "price": 1500,
        "original": sum(c["price"] for c in COURSES.values()),  # 1750
        "items": list(COURSES.keys()),
    },
    "bundle_digital": {
        "title_am": "ዲጂታል እና ኮንቴንት ጥቅል (CapCut + Mobile SW + Graphics)",
        "price": 950,
        "original": 350 + 300 + 400,  # 1050
        "items": ["capcut", "mobile_sw", "graphics"],
    },
    "bundle_academic": {
        "title_am": "አካዳሚክ እና ቢሮ ጥቅል (Basic + Research)",
        "price": 550,
        "original": 300 + 300,  # 600
        "items": ["basic", "research"],
    },
}

USER_CARTS: dict[int, set[str]] = {}


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                username TEXT,
                courses_json TEXT NOT NULL,
                label TEXT NOT NULL,
                amount INTEGER NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS enrollments (
                user_id INTEGER NOT NULL,
                course_key TEXT NOT NULL,
                PRIMARY KEY (user_id, course_key)
            )
            """
        )
        conn.commit()


def save_order(order: dict) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO orders
            (order_id, user_id, username, courses_json, label, amount, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order["order_id"],
                order["user_id"],
                order["username"],
                json.dumps(order["courses"]),
                order["label"],
                order["amount"],
                order["status"],
            ),
        )
        conn.commit()


def get_order(order_id: str) -> dict | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT order_id, user_id, username, courses_json, label, amount, status
            FROM orders WHERE order_id = ?
            """,
            (order_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "order_id": row[0],
        "user_id": row[1],
        "username": row[2],
        "courses": json.loads(row[3]),
        "label": row[4],
        "amount": row[5],
        "status": row[6],
    }


def grant_courses(user_id: int, course_keys: list[str]) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        for key in course_keys:
            conn.execute(
                "INSERT OR IGNORE INTO enrollments (user_id, course_key) VALUES (?, ?)",
                (user_id, key),
            )
        conn.commit()


def get_enrolled_courses(user_id: int) -> list[str]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT course_key FROM enrollments WHERE user_id = ? ORDER BY course_key",
            (user_id,),
        ).fetchall()
    return [r[0] for r in rows]


def get_cart(user_id: int) -> set[str]:
    return USER_CARTS.setdefault(user_id, set())


def compute_cart_total(selected: set[str]) -> tuple[int, str]:
    if set(COURSES.keys()).issubset(selected):
        return BUNDLES["bundle_all"]["price"], BUNDLES["bundle_all"]["title_am"]
    if {"capcut", "mobile_sw", "graphics"}.issubset(selected) and len(selected) == 3:
        return BUNDLES["bundle_digital"]["price"], BUNDLES["bundle_digital"]["title_am"]
    if {"basic", "research"}.issubset(selected) and len(selected) == 2:
        return BUNDLES["bundle_academic"]["price"], BUNDLES["bundle_academic"]["title_am"]
    total = sum(COURSES[k]["price"] for k in selected if k in COURSES)
    return total, "የተመረጡ ኮርሶች (Individual)"


def format_catalog_text() -> str:
    lines = [f"*{BRAND_NAME} — የኮርሶች የዋጋ ዝርዝር ({CURRENCY})*\n"]
    for c in COURSES.values():
        lines.append(f"• *{c['title_am']}* — `{c['price']} {CURRENCY}`\n  _{c['summary_am']}_")
    total = sum(c["price"] for c in COURSES.values())
    lines.append(f"\n*ድምር (ለብቻ):* `{total} {CURRENCY}`")
    lines.append("\n*የጥቅል ቅናሾች (Bundles):*")
    for b in BUNDLES.values():
        lines.append(
            f"• *{b['title_am']}* — `{b['price']} {CURRENCY}` (ቀድሞ `{b['original']} {CURRENCY}`)"
        )
    lines.append(f"\n{CHANNELS_TEXT}")
    return "\n".join(lines)


def main_menu_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(f"CapCut ({COURSES['capcut']['price']})", callback_data="toggle:capcut"),
            InlineKeyboardButton(f"Mobile SW ({COURSES['mobile_sw']['price']})", callback_data="toggle:mobile_sw"),
        ],
        [
            InlineKeyboardButton(f"Basic ({COURSES['basic']['price']})", callback_data="toggle:basic"),
            InlineKeyboardButton(f"Research ({COURSES['research']['price']})", callback_data="toggle:research"),
        ],
        [
            InlineKeyboardButton(f"Graphics ({COURSES['graphics']['price']})", callback_data="toggle:graphics"),
        ],
        [
            InlineKeyboardButton(f"ሙሉ ጥቅል ({BUNDLES['bundle_all']['price']})", callback_data="bundle:bundle_all"),
        ],
        [
            InlineKeyboardButton(f"ዲጂታል ({BUNDLES['bundle_digital']['price']})", callback_data="bundle:bundle_digital"),
            InlineKeyboardButton(f"አካዳሚክ ({BUNDLES['bundle_academic']['price']})", callback_data="bundle:bundle_academic"),
        ],
        [
            InlineKeyboardButton("ክፍያ / Checkout", callback_data="checkout"),
            InlineKeyboardButton("አጽዳ / Clear", callback_data="clear_cart"),
        ],
    ]
    return InlineKeyboardMarkup(rows)


async def send_course_files(bot, chat_id: int, course_keys: list[str]) -> None:
    for key in course_keys:
        course = COURSES.get(key)
        if not course:
            continue
        file_path = BASE_DIR / course["file"]
        if file_path.exists():
            with file_path.open("rb") as f:
                await bot.send_document(
                    chat_id=chat_id,
                    document=f,
                    filename=course["file"],
                    caption=f"📘 {course['title_am']} — {BRAND_NAME}",
                )
        else:
            await bot.send_message(
                chat_id=chat_id,
                text=f"⚠️ የ *{course['title_am']}* ፋይል (`{course['file']}`) በሰርቨሩ ላይ አልተገኘም። እባክዎ {CHANNELS_TEXT} ያነጋግሩ።",
                parse_mode="Markdown",
            )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        format_catalog_text() + "\n\nየሚፈልጉትን ኮርስ ወይም ጥቅል ይምረጡ፣ ከዚያ *ክፍያ / Checkout* ይጫኑ።",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def prices_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        format_catalog_text(),
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def my_courses_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    owned = get_enrolled_courses(uid)
    if not owned:
        await update.message.reply_text("እስካሁን የተፈቀደልዎት ኮርስ የለም። /prices ይጠቀሙ።")
        return
    names = "\n".join(f"• {COURSES[k]['title_am']}" for k in owned if k in COURSES)
    await update.message.reply_text(f"*የተመዘገቡባቸው ኮርሶች:*\n{names}", parse_mode="Markdown")
    await send_course_files(context.bot, uid, owned)


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    data = query.data

    if data.startswith("toggle:"):
        course_key = data.split(":", 1)[1]
        cart = get_cart(uid)
        if course_key in cart:
            cart.remove(course_key)
        else:
            cart.add(course_key)
        total, label = compute_cart_total(cart)
        selected_names = ", ".join(COURSES[k]["title_am"] for k in sorted(cart)) or "ምንም አልተመረጠም"
        await query.edit_message_text(
            f"{format_catalog_text()}\n\n*የተመረጡ:* {selected_names}\n*ዓይነት:* {label}\n*ድምር:* `{total} {CURRENCY}`",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )

    elif data.startswith("bundle:"):
        b_key = data.split(":", 1)[1]
        bundle = BUNDLES[b_key]
        USER_CARTS[uid] = set(bundle["items"])
        await query.edit_message_text(
            f"{format_catalog_text()}\n\n*የተመረጠ ጥቅል:* {bundle['title_am']}\n*ድምር:* `{bundle['price']} {CURRENCY}`",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )

    elif data == "clear_cart":
        USER_CARTS[uid] = set()
        await query.edit_message_text(
            format_catalog_text() + "\n\nምርጫው ተጸድቷል።",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )

    elif data == "checkout":
        cart = get_cart(uid)
        if not cart:
            await query.edit_message_text(
                "እባክዎ መጀመሪያ ቢያንስ አንድ ኮርስ ወይም ጥቅል ይምረጡ።",
                reply_markup=main_menu_keyboard(),
            )
            return
        total, label = compute_cart_total(cart)
        order_id = f"ORD-{uid}-{int(asyncio.get_running_loop().time())}"
        order = {
            "order_id": order_id,
            "user_id": uid,
            "username": query.from_user.username or query.from_user.full_name,
            "courses": sorted(cart),
            "label": label,
            "amount": total,
            "status": "awaiting_proof",
        }
        save_order(order)
        context.user_data["active_order_id"] = order_id
        items_text = "\n".join(
            f"• {COURSES[k]['title_am']} ({COURSES[k]['price']} {CURRENCY})" for k in sorted(cart)
        )
        await query.edit_message_text(
            f"*የትዕዛዝ ማጠቃለያ — `{order_id}`*\n"
            f"{items_text}\n"
            f"*ዓይነት:* {label}\n"
            f"*የሚከፈል ገንዘብ:* `{total} {CURRENCY}`\n\n"
            "ክፍያ ከፈጸሙ በኋላ የክፍያ ደረሰኝ (Screenshot) ወይም የማረጋገጫ ቁጥር በቀጣዩ መልዕክት ይላኩ።",
            parse_mode="Markdown",
        )

    elif data.startswith("approve:") or data.startswith("reject:"):
        if uid != ADMIN_CHAT_ID:
            await query.edit_message_text("ይህ ትዕዛዝ ለአስተዳዳሪ ብቻ ነው።")
            return
        action, order_id = data.split(":", 1)
        order = get_order(order_id)
        if not order:
            await query.edit_message_text(f"ትዕዛዝ `{order_id}` አልተገኘም።", parse_mode="Markdown")
            return

        target_uid = order["user_id"]
        if action == "approve":
            order["status"] = "approved"
            save_order(order)
            grant_courses(target_uid, order["courses"])
            await query.edit_message_text(f"✅ ትዕዛዝ `{order_id}` ተቀባይነት አግኝቷል።", parse_mode="Markdown")
            await context.bot.send_message(
                chat_id=target_uid,
                text=f"✅ ክፍያዎት ተረጋግጧል (`{order_id}`)! የኮርስ ፋይሎችዎትን እየላክን ነው።",
                parse_mode="Markdown",
            )
            await send_course_files(context.bot, target_uid, order["courses"])
        else:
            order["status"] = "rejected"
            save_order(order)
            await query.edit_message_text(f"❌ ትዕዛዝ `{order_id}` ውድቅ ተደርጓል።", parse_mode="Markdown")
            await context.bot.send_message(
                chat_id=target_uid,
                text=f"❌ የ `{order_id}` ክፍያ ማረጋገጫ አልተሳካም። እባክዎ እንደገና ይላኩ ወይም {CHANNELS_TEXT} ያነጋግሩ።",
                parse_mode="Markdown",
            )


async def proof_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    order_id = context.user_data.get("active_order_id")
    order = get_order(order_id) if order_id else None
    if not order:
        await update.message.reply_text("ንቁ ትዕዛዝ የለም። እባክዎ /prices ይጠቀሙ።")
        return

    order["status"] = "pending_review"
    save_order(order)
    proof_note = update.message.caption or update.message.text or "[የክፍያ ምስል ተልኳል]"

    admin_kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ አጽድቅ (Approve)", callback_data=f"approve:{order_id}"),
                InlineKeyboardButton("❌ ውድቅ አድርግ (Reject)", callback_data=f"reject:{order_id}"),
            ]
        ]
    )

    summary = (
        f"*የክፍያ ማረጋገጫ ደርሷል*\n"
        f"Order: `{order_id}`\n"
        f"User: `{uid}` (@{order['username']})\n"
        f"Amount: `{order['amount']} {CURRENCY}` ({order['label']})\n"
        f"Courses: {', '.join(order['courses'])}\n"
        f"Note: {proof_note}"
    )

    if ADMIN_CHAT_ID:
        if update.message.photo:
            await context.bot.send_photo(
                chat_id=ADMIN_CHAT_ID,
                photo=update.message.photo[-1].file_id,
                caption=summary,
                parse_mode="Markdown",
                reply_markup=admin_kb,
            )
        else:
            await context.bot.send_message(
                chat_id=ADMIN_CHAT_ID,
                text=summary,
                parse_mode="Markdown",
                reply_markup=admin_kb,
            )

    await update.message.reply_text(
        f"የክፍያ ማረጋገጫዎት ለ `{order_id}` ተልኳል። አስተዳዳሪው ሲያረጋግጥ ፋይሎቹ ይደርሰዎታል።",
        parse_mode="Markdown",
    )


def main() -> None:
    init_db()
    # Python 3.15+ compatibility fix for python-telegram-bot run_polling()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("prices", prices_cmd))
    app.add_handler(CommandHandler("mycourses", my_courses_cmd))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO | (filters.TEXT & ~filters.COMMAND), proof_handler))
    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()