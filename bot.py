import asyncio
import json
import os
import re
import sqlite3
import threading
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TimedOut
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from telegram.request import HTTPXRequest

BOT_TOKEN = (os.environ.get("BOT_TOKEN") or "9065330592:AAEZFMQo4pyfV9n2EgIWDv1rQFFAGaXsSfI").strip()
ADMIN_CHAT_ID = int(os.environ.get("ADMIN_CHAT_ID", "5107100947"))
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

CATALOG_FILE = "catalog.json"
LOCAL_PDF_ROOT = "ORIGINAL EXIT EXAM"
SQLITE_FILE = "bot_data.db"
FREE_LIMIT = 5
PRICE_ETB = 250
YEARS = ["2015", "2016", "2017", "2018"]

OFFICIAL_TG = "Official Telegram\n👇👇👇👇\n@mesolatech @Mesola_Tech"

START_TEXT = (
    "-------------------\n"
    "<b>🌟 እንኳን ወደ ETHIOPIA ORIGINAL EXIT EXAM ጥያቄዎች በሰላም መጡ! 🌟</b>\n\n"
    "እባክዎት Department ይምረጡ።\n"
    "------------------------"
)

PAY_METHODS = (
    "<b>የክፍያ መንገድ</b>\n"
    "👇👇👇\n"
    "• CBE - <code>1000303969547</code> :- <b>Mesfin Tobe</b>\n"
    "• Telebirr - <code>0944629576</code> :- <b>Mesfin</b>\n\n"
    f"{OFFICIAL_TG}"
)

PAY_REQ_TEXT = (
    "<b>🎉 በዚህ Department የነፃ 5 ጥያቄዎች ገደብ ተጠናቋል!</b>\n\n"
    "የ4ቱን ዓመት PDFs ለማግኘት <b>250 ብር</b> ከፍለው Screen shot እዚህ ይላኩ።\n\n"
    f"{PAY_METHODS}\n\n"
    "እንደገና ለመጀመር <b>/start</b> ይጫኑ።"
)

REJECT_TEXT = (
    "❌ <b>ክፍያዎ አልተረጋገጠም።</b>\n"
    "እባክዎ <b>250 ብር</b> በትክክለኛው አካውንት ከፍለው ግልጽ Screen shot እንደገና ይላኩ።\n\n"
    f"{PAY_METHODS}\n\n"
    "አዲስ ለመጀመር <b>/start</b> ይጫኑ።"
)

DEPT_QUESTIONS = {
    "accounting_and_finance": [
        ("Insurance contracts without direct participation features are measured based on the:", ["A. General model", "B. Variable fee approach", "C. General model or Premium allocation approach", "D. Premium allocation approach"], "C", "Under IFRS 17, GMM or PAA applies."),
        ("Which of the following is FALSE about auditing?", ["A. It involves communicating results to users", "B. It involves the task of recording business transactions", "C. It involves the task evaluations of evidences", "D. It involves checking the information with established criteria"], "B", "Recording transactions is accounting/bookkeeping, not auditing."),
        ("The fair value of an asset at initial recognition is:", ["A. The book value of the asset acquired.", "B. The price paid to acquire the asset.", "C. The price paid to acquire the asset less transaction costs.", "D. The price paid to transfer or sell the asset."], "D", "IFRS 13 defines fair value as an exit price."),
        ("Some gains and losses arising on a revaluation of property, plant and equipment are to be included in other comprehensive income. When the asset is measured in a foreign currency, how would exchange differences be treated?", ["A. Included in other comprehensive income.", "B. As a reduction or increase in carrying cost.", "C. Included in income or loss for the year.", "D. As a contra account."], "A", "IAS 21 recognizes exchange differences on OCI-revalued items in OCI."),
        ("The main reason for the auditor to trace shipping documents to pre-numbered sales invoices is to determine that:", ["A. Shipments to customers were properly billed", "B. All pre-numbered sales invoices were recorded", "C. Recorded sales invoices are not fictitious", "D. All goods ordered by customers were shipped"], "A", "Tracing forward tests completeness of billing."),
    ],
    "computer_science": [
        ("A process is terminated by the operating system due to a reference to non-existing memory. Which one of the following best explains the process termination?", ["A. Error exit", "B. Fatal exit", "C. Normal exit", "D. Terminated by another process"], "B", "Invalid memory access triggers a fatal OS termination."),
        ("Size of large data files can be reduced to save storage disk space. Which algorithm is appropriate to reduce size of large files?", ["A. Merge sort algorithm", "B. Huffman encoding algorithm", "C. Heap sort algorithm", "D. Prim's algorithm"], "B", "Huffman encoding compresses files using variable-length codes."),
        ("Which one of the following is asynchronous in message communication?", ["A. Blocking send", "B. Blocking receive", "C. Direct message", "D. Non-block receive"], "D", "Non-blocking receive does not pause the receiver."),
        ("Which one of the following is true about functions in JavaScript?", ["A. Function names can begin with digits", "B. There is no limit to the number of function parameters that a function may contain", "C. Function names can contain spaces", "D. Function names are not case-sensitive"], "B", "JavaScript functions can accept any number of parameters."),
        ("Consider the following fragment of C++ code:\nconst int x = 8; const int y = 16; if(x > y) { int z = x + y; }\nFor codes like the above one, which technique of code optimization is appropriate?", ["A. Arithmetic simplification", "B. Compile time evaluation", "C. Code motion", "D. Dead code elimination"], "D", "Unreachable branches are removed by dead code elimination."),
    ],
    "economics": [
        ("A condition under which the market price of the commodity serves as a measure of what people are willing to pay?", ["A. There is no rationing of sales or price controls in the market for the good", "B. Intervention and failures in goods markets", "C. There is no consumer's surplus", "D. A monopsony buyer forces output below price"], "A", "Competitive markets without controls reflect willingness to pay."),
        ("Investment is defined as ______?", ["A. A flow of output used to maintain or increase capital stock in a given period", "B. A stock of output used to maintain or increase capital stock", "C. A stock of output used to decrease capital stock", "D. A flow of output used to decrease capital stock"], "A", "Investment is a flow that adds to or replaces capital stock."),
        ("The Mercantilists view on trade may be summarized by?", ["A. Enhancement of free trade", "B. Restricting gold and silver", "C. Advocacy of trade restriction", "D. Expansion of imports"], "C", "Mercantilism favored import restrictions and export surpluses."),
        ("Which one of the following statement is correct about cost?", ["A. TFC declines continuously", "B. Implicit costs are the costs of factors of production owned by the firm.", "C. Decreasing costs mean output rises less than inputs", "D. TC is zero when output is zero"], "B", "Implicit costs are opportunity costs of owned resources."),
        ("A change in government policies or other shocks often affects equilibrium price and quantity in more than one market. In economics, this topic is taken care of by ______?", ["A. Microeconomics (General Equilibrium Analysis)", "B. Partial equilibrium analysis", "C. Macroeconomics", "D. Welfare economics"], "A", "General equilibrium analyzes multi-market interactions."),
    ],
    "educational_planning_management": [
        ("An EdPM expert wants to ensure that a newly formulated school development plan aligns with ultimate societal goals. Which level should be prioritized?", ["A. Micro level planning", "B. Macro level planning", "C. Mega level planning", "D. Local level planning"], "C", "Mega-level planning targets societal outcomes."),
        ("Designing an educational roadmap from external societal demands and labor forecasts represents:", ["A. Inside-out planning approach", "B. Outside-in planning approach", "C. Reactive routine management", "D. Normative traditional planning"], "B", "Outside-in planning starts from external requirements."),
        ("Which data point is required for the numerator of Apparent Intake Rate (AIR)?", ["A. Net survivors", "B. New entrants of legal age", "C. Total enrollment", "D. Total new entrants in Grade 1, regardless of age"], "D", "AIR uses all Grade 1 new entrants regardless of age."),
        ("A Net Enrollment Rate (NER) of 100% for secondary education signifies:", ["A. Zero dropouts", "B. All school-aged children for that level are enrolled", "C. Full capacity", "D. Zero over-aged pupils"], "B", "NER measures official-age enrollment share."),
        ("An unconditional statement of the idealized future state of a school system is called:", ["A. Strategic Option", "B. Strategic Vision", "C. Operational Policy", "D. Tactical Target"], "B", "Vision statements describe the desired future state."),
    ],
    "management": [
        ("Which of the following is not the role of the state in labor relations?", ["A. Bargains only for employees", "B. Promulgates labor laws", "C. Establishes wage boards", "D. All"], "A", "The state regulates neutrally rather than bargaining only for workers."),
        ("Identify an item that is not the marketing stimuli in the model of buyers behavior.", ["A. Price", "B. Culture", "C. Promotion", "D. Product"], "B", "Culture is a buyer/environmental factor, not a 4P stimulus."),
        ("Research conducted to address a specific business decision for a specific firm is:", ["A. Inductive research", "B. Applied research", "C. Basic research", "D. Deductive research"], "B", "Applied research solves concrete organizational decisions."),
        ("Which one of the following precedes the others in the research process?", ["A. Planning a sample", "B. Planning a research design", "C. Defining the research objectives", "D. Collecting the data"], "C", "Objectives must be defined before design and sampling."),
        ("Defective rate p = 0.02, n = 400. Probability sample proportion is between 0.01 and 0.03:", ["A. 0.4826", "B. 0.8472", "C. 0.4236", "D. 0.7611"], "B", "z = +-1.43 => P = 0.8472."),
    ],
    "marketing_management": [
        ("Which segmentation level is appropriate when customers have clustered preferences like automobiles?", ["A. Micro marketing", "B. Segmentation marketing", "C. Mass marketing", "D. Niche marketing"], "B", "Clustered preferences fit segment marketing."),
        ("Adapting promotion to foreign legal restrictions while keeping global strategy is:", ["A. Standardized communication", "B. Big market", "C. Acts globally think locally", "D. Think globally act locally"], "D", "Think globally, act locally adapts to local rules."),
        ("The dominant method of distributing convenience products is:", ["A. Selective distribution", "B. Direct distribution", "C. Exclusive distribution", "D. Intensive distribution"], "D", "Convenience products need wide availability."),
        ("Which concept divides a market into smaller groups of buyers?", ["A. Market segmentation", "B. Market differentiation", "C. Market targeting", "D. Market positioning"], "A", "Segmentation divides markets into groups."),
        ("FD(t) = 18,000, AD(t) = 15,000, alpha = 0.70. What is FD(t+1)?", ["A. 15,900", "B. 15,890", "C. 15,750", "D. 15,100"], "A", "18,000 + 0.70*(15,000 - 18,000) = 15,900."),
    ],
    "natural_resources_and_management": [
        ("All are the purpose of EIA, except one:", ["A. Harmony between man & environment", "B. Prevent/eliminate damage", "C. Enrich ecological understanding", "D. Undermine sustainable development"], "D", "EIA supports sustainable development."),
        ("What is the role of public participation in land-use planning?", ["A. Rubber-stamp decisions", "B. Prevent awareness", "C. Allow residents to voice needs & concerns", "D. Not important"], "C", "Participation improves legitimacy and local fit."),
        ("Relationship between land-use planning and sustainability:", ["A. No connection", "B. Promotes sustainable development via environmental factors", "C. Always short-term profit", "D. Solely landowners"], "B", "It balances ecological and socioeconomic goals."),
        ("Environmental ethics and energy conservation primarily focus on:", ["A. Max economic profit", "B. Minimizing environmental impact of energy activities", "C. Universal access", "D. Political stability"], "B", "It reduces emissions and resource stress."),
        ("NOT a biological characteristic used in watershed characterization:", ["A. Vegetation types", "B. Soil composition", "C. Wildlife diversity", "D. Aquatic insect populations"], "B", "Soil composition is physical/edaphic."),
    ],
}

USE_PG = bool(DATABASE_URL)
if USE_PG:
    import psycopg  # type: ignore
    from psycopg.rows import dict_row  # type: ignore


def start_health_server():
    port = int(os.environ.get("PORT", "10000"))

    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

        def do_HEAD(self):
            self.send_response(200)
            self.end_headers()

        def log_message(self, format, *args):
            return

    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()


def get_db():
    if USE_PG:
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    conn = sqlite3.connect(SQLITE_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        if USE_PG:
            with conn.cursor() as cur:
                cur.execute("CREATE TABLE IF NOT EXISTS pending_orders (order_id TEXT PRIMARY KEY, user_id BIGINT NOT NULL, dept_key TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending')")
                cur.execute("CREATE TABLE IF NOT EXISTS approved_access (user_id BIGINT NOT NULL, dept_key TEXT NOT NULL, PRIMARY KEY (user_id, dept_key))")
        else:
            conn.execute("CREATE TABLE IF NOT EXISTS pending_orders (order_id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, dept_key TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending')")
            conn.execute("CREATE TABLE IF NOT EXISTS approved_access (user_id INTEGER NOT NULL, dept_key TEXT NOT NULL, PRIMARY KEY (user_id, dept_key))")
        conn.commit()


def canonical_key(name: str) -> str:
    k = re.sub(r"[^a-z0-9]+", "_", (name or "").lower()).strip("_")
    aliases = {
        "educationa_planing_management": "educational_planning_management",
        "edpm": "educational_planning_management",
        "natural_resources_and_managemment": "natural_resources_and_management",
        "natural_resource_management": "natural_resources_and_management",
    }
    return aliases.get(k, k)


def has_access(user_id: int, dept_key: str) -> bool:
    dept_key = canonical_key(dept_key)
    with get_db() as conn:
        if USE_PG:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM approved_access WHERE user_id=%s AND dept_key=%s", (user_id, dept_key))
                return cur.fetchone() is not None
        return conn.execute("SELECT 1 FROM approved_access WHERE user_id=? AND dept_key=?", (user_id, dept_key)).fetchone() is not None


def grant_access(user_id: int, dept_key: str):
    dept_key = canonical_key(dept_key)
    with get_db() as conn:
        if USE_PG:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO approved_access (user_id, dept_key) VALUES (%s,%s) ON CONFLICT DO NOTHING", (user_id, dept_key))
        else:
            conn.execute("INSERT OR IGNORE INTO approved_access (user_id, dept_key) VALUES (?,?)", (user_id, dept_key))
        conn.commit()


def create_order(order_id: str, user_id: int, dept_key: str):
    with get_db() as conn:
        if USE_PG:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO pending_orders (order_id, user_id, dept_key, status) VALUES (%s,%s,%s,'pending')", (order_id, user_id, dept_key))
        else:
            conn.execute("INSERT INTO pending_orders (order_id, user_id, dept_key, status) VALUES (?, ?, ?, 'pending')", (order_id, user_id, dept_key))
        conn.commit()


def get_order(order_id: str):
    with get_db() as conn:
        if USE_PG:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM pending_orders WHERE order_id=%s", (order_id,))
                return cur.fetchone()
        row = conn.execute("SELECT * FROM pending_orders WHERE order_id=?", (order_id,)).fetchone()
        return dict(row) if row else None


def set_order_status(order_id: str, status: str):
    with get_db() as conn:
        if USE_PG:
            with conn.cursor() as cur:
                cur.execute("UPDATE pending_orders SET status=%s WHERE order_id=%s", (status, order_id))
        else:
            conn.execute("UPDATE pending_orders SET status=? WHERE order_id=?", (status, order_id))
        conn.commit()


def load_catalog() -> dict:
    catalog = {}
    if os.path.exists(CATALOG_FILE):
        try:
            with open(CATALOG_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                for k, v in raw.items():
                    if isinstance(v, dict):
                        catalog[canonical_key(k)] = v
        except Exception:
            pass

    if os.path.isdir(LOCAL_PDF_ROOT):
        for entry in sorted(os.listdir(LOCAL_PDF_ROOT)):
            p = os.path.join(LOCAL_PDF_ROOT, entry)
            if os.path.isdir(p):
                ck = canonical_key(entry)
                catalog.setdefault(ck, {"title": entry.strip(), "pdfs": {}, "pdf_paths": {}})

    for ck in DEPT_QUESTIONS:
        catalog.setdefault(ck, {"title": ck.replace("_", " ").title(), "pdfs": {}, "pdf_paths": {}})
    return catalog


def dept_keyboard(catalog: dict) -> InlineKeyboardMarkup:
    rows = []
    for ck in DEPT_QUESTIONS:
        title = (catalog.get(ck) or {}).get("title") or ck.replace("_", " ").title()
        rows.append([InlineKeyboardButton(title, callback_data=f"dept:{ck}")])
    return InlineKeyboardMarkup(rows)


def years_keyboard(dept_key: str) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(f"Exit Exam {y}", callback_data=f"year:{dept_key}:{y}")] for y in YEARS]
    rows.append([InlineKeyboardButton("⬅️ Back to Department", callback_data="back:depts")])
    return InlineKeyboardMarkup(rows)


def nav_keyboard(dept_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⬅️ Back to Department", callback_data="back:depts"),
            InlineKeyboardButton("⬅️ Back to Exam", callback_data=f"dept:{dept_key}"),
        ]
    ])


async def send_question(message, dept_key: str, year: str, idx: int):
    bank = DEPT_QUESTIONS.get(dept_key) or DEPT_QUESTIONS["computer_science"]
    q, opts, _, _ = bank[idx % len(bank)]
    buttons = [[
        InlineKeyboardButton("A", callback_data=f"ans:{dept_key}:{year}:{idx}:A"),
        InlineKeyboardButton("B", callback_data=f"ans:{dept_key}:{year}:{idx}:B"),
        InlineKeyboardButton("C", callback_data=f"ans:{dept_key}:{year}:{idx}:C"),
        InlineKeyboardButton("D", callback_data=f"ans:{dept_key}:{year}:{idx}:D"),
    ]]
    buttons.append(nav_keyboard(dept_key).inline_keyboard[0])
    await message.reply_text(
        f"<b>Exit Exam {year}</b>\n<blockquote><b>{idx + 1}.</b> {q}\n\n" + "\n".join(f"<b>{o}</b>" for o in opts) + "</blockquote>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(buttons),
    )


async def send_all_pdfs(context: ContextTypes.DEFAULT_TYPE, chat_id: int, dept_key: str, catalog: dict):
    dept = catalog.get(dept_key, {})
    title = dept.get("title", dept_key.replace("_", " ").title())
    files_to_send = []

    if os.path.isdir(LOCAL_PDF_ROOT):
        for entry in sorted(os.listdir(LOCAL_PDF_ROOT)):
            folder = os.path.join(LOCAL_PDF_ROOT, entry)
            if os.path.isdir(folder) and canonical_key(entry) == dept_key:
                for root, _, files in os.walk(folder):
                    for fn in sorted(files):
                        if fn.lower().endswith(".pdf"):
                            files_to_send.append(os.path.join(root, fn))

    sent = 0
    for path in files_to_send:
        for _ in range(2):
            try:
                with open(path, "rb") as f:
                    await context.bot.send_document(chat_id=chat_id, document=f, filename=os.path.basename(path), read_timeout=120, write_timeout=120)
                sent += 1
                break
            except Exception:
                await asyncio.sleep(1.5)
        await asyncio.sleep(1.0)

    await context.bot.send_message(
        chat_id=chat_id,
        text=f"🎉 <b>{title}</b> PDFs ({sent}/{len(files_to_send)}) ተልከዋል።\n\n{OFFICIAL_TG}\n\nእንደገና ለመጀመር <b>/start</b> ይጫኑ።",
        parse_mode="HTML",
    )


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    for k in list(context.user_data.keys()):
        if k.startswith(("used:", "score:")):
            dk = canonical_key(k.split(":", 1)[1])
            if not has_access(user_id, dk):
                context.user_data.pop(k, None)
    context.user_data.pop("selected_dept", None)
    context.user_data.pop("selected_year", None)
    catalog = load_catalog()
    await update.message.reply_text(START_TEXT, parse_mode="HTML", reply_markup=dept_keyboard(catalog))


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data or ""
    user_id = query.from_user.id
    catalog = load_catalog()

    if data == "back:depts":
        await query.answer()
        await query.edit_message_text(START_TEXT, parse_mode="HTML", reply_markup=dept_keyboard(catalog))
        return

    if data.startswith("dept:"):
        await query.answer()
        dk = canonical_key(data.split(":", 1)[1])
        context.user_data["selected_dept"] = dk
        title = (catalog.get(dk) or {}).get("title") or dk.replace("_", " ").title()
        used = int(context.user_data.get(f"used:{dk}", 0))
        rem = 0 if has_access(user_id, dk) else max(0, FREE_LIMIT - used)
        msg = f"<b>{title}</b>\nዓመት ይምረጡ" if has_access(user_id, dk) else f"<b>{title}</b>\nዓመት ይምረጡ (የቀሩ ነፃ ጥያቄዎች: <b>{rem}/{FREE_LIMIT}</b>)"
        await query.edit_message_text(msg, parse_mode="HTML", reply_markup=years_keyboard(dk))
        return

    if data.startswith("year:"):
        await query.answer()
        _, dk, year = data.split(":", 2)
        dk = canonical_key(dk)
        context.user_data["selected_dept"] = dk
        context.user_data["selected_year"] = year
        if has_access(user_id, dk):
            await send_all_pdfs(context, user_id, dk, catalog)
            return
        used = int(context.user_data.get(f"used:{dk}", 0))
        if used >= FREE_LIMIT:
            score = int(context.user_data.get(f"score:{dk}", 0))
            await query.message.reply_text(f"<b>ውጤት: {score}/{FREE_LIMIT}</b>\n\n{PAY_REQ_TEXT}", parse_mode="HTML", reply_markup=nav_keyboard(dk))
            return
        context.user_data[f"used:{dk}"] = used + 1
        await send_question(query.message, dk, year, used)
        return

    if data.startswith("ans:"):
        await query.answer()
        _, dk, year, idx_s, picked = data.split(":", 4)
        dk = canonical_key(dk)
        idx = int(idx_s)
        bank = DEPT_QUESTIONS.get(dk) or DEPT_QUESTIONS["computer_science"]
        _, _, correct, exp = bank[idx % len(bank)]
        score = int(context.user_data.get(f"score:{dk}", 0))
        if picked == correct:
            score += 1
            context.user_data[f"score:{dk}"] = score
            verdict = "✅ ትክክል"
        else:
            verdict = "❌ ስህተት"

        next_idx = idx + 1
        if next_idx < FREE_LIMIT:
            next_btn = InlineKeyboardButton(f"ቀጣይ ({next_idx + 1}/{FREE_LIMIT}) ➡️", callback_data=f"q:{dk}:{year}:{next_idx}")
        else:
            next_btn = InlineKeyboardButton("ቀጣይ (ክፍያ)", callback_data=f"pay:{dk}")

        kb = InlineKeyboardMarkup([[next_btn], nav_keyboard(dk).inline_keyboard[0]])
        await query.message.reply_text(
            f"<b>{verdict}</b> — ምርጫ: <b>{picked}</b> | መልስ: <b>{correct}</b>\n<b>ውጤት: {score}/{FREE_LIMIT}</b>\n<blockquote>{exp}</blockquote>",
            parse_mode="HTML",
            reply_markup=kb,
        )
        return

    if data.startswith("q:"):
        await query.answer()
        _, dk, year, idx_s = data.split(":", 3)
        dk = canonical_key(dk)
        idx = int(idx_s)
        used = int(context.user_data.get(f"used:{dk}", 0))
        if idx >= FREE_LIMIT or used >= FREE_LIMIT:
            score = int(context.user_data.get(f"score:{dk}", 0))
            await query.message.reply_text(f"<b>ውጤት: {score}/{FREE_LIMIT}</b>\n\n{PAY_REQ_TEXT}", parse_mode="HTML", reply_markup=nav_keyboard(dk))
            return
        context.user_data[f"used:{dk}"] = idx + 1
        await send_question(query.message, dk, year, idx)
        return

    if data.startswith("pay:"):
        await query.answer()
        dk = canonical_key(data.split(":", 1)[1])
        score = int(context.user_data.get(f"score:{dk}", 0))
        await query.message.reply_text(f"<b>ውጤት: {score}/{FREE_LIMIT}</b>\n\n{PAY_REQ_TEXT}", parse_mode="HTML", reply_markup=nav_keyboard(dk))
        return

    if data.startswith(("approve:", "reject:")):
        if user_id != ADMIN_CHAT_ID:
            await query.answer("Admin ብቻ", show_alert=True)
            return
        action, order_id = data.split(":", 1)
        order = get_order(order_id)
        if not order or order["status"] != "pending":
            await query.answer("ተጠናቋል", show_alert=True)
            return
        dk = canonical_key(order["dept_key"])
        if action == "approve":
            set_order_status(order_id, "approved")
            grant_access(order["user_id"], dk)
            await context.bot.send_message(chat_id=order["user_id"], text="✅ ክፍያዎ ተረጋግጧል። PDFs በመላክ ላይ...", parse_mode="HTML")
            await send_all_pdfs(context, order["user_id"], dk, catalog)
            await query.edit_message_caption(caption=(query.message.caption or "") + "\n\n<b>APPROVED ✅</b>", parse_mode="HTML")
            await query.answer("Approved")
        else:
            set_order_status(order_id, "rejected")
            await context.bot.send_message(chat_id=order["user_id"], text=REJECT_TEXT, parse_mode="HTML")
            await query.edit_message_caption(caption=(query.message.caption or "") + "\n\n<b>REJECTED ❌</b>", parse_mode="HTML")
            await query.answer("Rejected")


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    dk = context.user_data.get("selected_dept")
    if not dk:
        await update.message.reply_text("መጀመሪያ /start ብለው Department ይምረጡ።")
        return
    order_id = uuid.uuid4().hex[:8]
    create_order(order_id, user.id, dk)
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Approve", callback_data=f"approve:{order_id}"),
        InlineKeyboardButton("❌ Reject", callback_data=f"reject:{order_id}"),
    ]])
    await context.bot.send_photo(
        chat_id=ADMIN_CHAT_ID,
        photo=update.message.photo[-1].file_id,
        caption=f"<b>Receipt</b>\nOrder: <code>{order_id}</code>\nUser: <code>{user.id}</code>\nDept: <b>{dk}</b> ({PRICE_ETB} ETB)",
        parse_mode="HTML",
        reply_markup=kb,
    )
    await update.message.reply_text(f"✅ ደርሶናል (Order: <code>{order_id}</code>)\nAdmin ሲያጸድቅ PDFs ይላካሉ።\nለመመለስ <b>/start</b> ይጫኑ።", parse_mode="HTML")


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    if isinstance(context.error, TimedOut):
        return
    print(f"Bot error: {context.error}")


def main():
    start_health_server()
    load_catalog()
    init_db()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    request = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30.0,
        read_timeout=60.0,
        write_timeout=120.0,
        pool_timeout=30.0,
    )

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .request(request)
        .get_updates_request(request)
        .build()
    )
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_error_handler(on_error)
    app.run_polling(bootstrap_retries=5, timeout=30)


if __name__ == "__main__":
    main()