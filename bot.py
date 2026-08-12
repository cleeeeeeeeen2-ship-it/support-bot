import telebot
import sqlite3
from telebot import types

# ============ НАСТРОЙКИ (поменяй здесь) ============
BOT_TOKEN = "8682548642:AAFJNdHfPcX5ejjTlpBVVWZcGD5TrNk9oR8"        # Токен из @BotFather
ADMIN_IDS = [6545328028]            # Твой ID из @userinfobot]  # Главный админ (меняется только здесь)

# Загружаем дополнительных админов из файла
try:
    with open("admins.txt", "r") as f:
        for line in f:
            uid = line.strip()
            if uid.isdigit():
                ADMIN_IDS.append(int(uid))
except FileNotFoundError:
    pass
PROJECT_NAME = "Поддердка BEST RUSSIA"            # Название твоего проекта
PROJECT_INFO = "Всегда окажем поддержку."  # Информация о проекте
# ==================================================

bot = telebot.TeleBot(BOT_TOKEN)

# База данных
conn = sqlite3.connect("support.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS tickets (user_id INTEGER, username TEXT, status TEXT DEFAULT 'open')")
conn.commit()

# Здесь храним, кому админ отвечает
admin_reply_to = {}

# ============ АВТООТВЕТЧИК ============
def ai_answer(text):
    text = text.lower()
    if "привет" in text:
        return f"Здравствуйте! Я бот поддержки {PROJECT_NAME}. Чем помочь?"
    elif "доставка" in text:
        return "Доставка 2 дня. Отследить заказ можно в письме."
    elif "возврат" in text:
        return "Возврат возможен в течение 14 дней."
    elif "оператор" in text or "человек" in text:
        return "Сейчас позову живого оператора. Ожидайте..."
    else:
        return None

# ============ КЛАВИАТУРЫ ============
def admin_keyboard():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("📋 Открытые тикеты", callback_data="tickets"))
    return kb

def ticket_keyboard(user_id):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("💬 Ответить", callback_data=f"reply_{user_id}"))
    kb.add(types.InlineKeyboardButton("🔒 Закрыть", callback_data=f"close_{user_id}"))
    return kb

# ============ ДОБАВЛЕНИЕ АДМИНА ============
@bot.message_handler(commands=['addadmin'])
def add_admin(message):
    if message.from_user.id not in ADMIN_IDS:
        bot.send_message(message.chat.id, "⛔ У вас нет прав.")
        return

    # Получаем username из команды: /addadmin @username
    parts = message.text.split()
    if len(parts) < 2:
        bot.send_message(message.chat.id, "Использование: /addadmin @username")
        return

    username = parts[1].lstrip("@")
    
    # Ищем ID пользователя по username (он должен быть в БД тикетов или написать боту)
    cursor.execute("SELECT DISTINCT user_id FROM tickets WHERE username=?", (username,))
    row = cursor.fetchone()
    
    if row:
        new_admin_id = row[0]
    else:
        bot.send_message(message.chat.id, f"❌ Пользователь @{username} не найден. Он должен написать боту.")
        return

    if new_admin_id in ADMIN_IDS:
        bot.send_message(message.chat.id, f"⚠️ @{username} уже админ.")
        return

    ADMIN_IDS.append(new_admin_id)
    with open("admins.txt", "a") as f:
        f.write(str(new_admin_id) + "\n")

    bot.send_message(message.chat.id, f"✅ @{username} (ID: {new_admin_id}) добавлен в админы!")

# ============ КОМАНДА /start ============
@bot.message_handler(commands=['start'])
def start(message):
    if message.from_user.id in ADMIN_IDS:
        bot.send_message(message.chat.id, "🔧 Панель администратора", reply_markup=admin_keyboard())
        return

    cursor.execute("SELECT * FROM tickets WHERE user_id=? AND status='open'", (message.from_user.id,))
    if cursor.fetchone():
        bot.send_message(message.chat.id, "Вы уже в очереди. Ожидайте.")
        return

    username = message.from_user.username or f"user{message.from_user.id}"
    cursor.execute("INSERT INTO tickets VALUES (?, ?, 'open')", (message.from_user.id, username))
    conn.commit()

    bot.send_message(message.chat.id, f"👋 Добро пожаловать в поддержку {PROJECT_NAME}!\nЗадайте ваш вопрос.")

# ============ СООБЩЕНИЯ ПОЛЬЗОВАТЕЛЕЙ ============
@bot.message_handler(func=lambda m: m.from_user.id not in ADMIN_IDS and m.text != '/start')
def user_message(message):
    if message.from_user.id in admin_reply_to.values():
        return

    auto_reply = ai_answer(message.text)
    if auto_reply:
        bot.send_message(message.chat.id, auto_reply)
        if "оператор" in message.text.lower():
            for admin_id in ADMIN_IDS:
                bot.send_message(admin_id, f"📢 @{message.from_user.username} просит оператора: {message.text}", reply_markup=ticket_keyboard(message.from_user.id))
        return

    for admin_id in ADMIN_IDS:
        bot.send_message(admin_id, f"🎫 @{message.from_user.username} (ID: {message.from_user.id}): {message.text}", reply_markup=ticket_keyboard(message.from_user.id))

    bot.send_message(message.chat.id, "Передано оператору. Ожидайте.")

# ============ АДМИН ОТВЕЧАЕТ ============
@bot.message_handler(func=lambda m: m.from_user.id in ADMIN_IDS and m.from_user.id in admin_reply_to)
def admin_reply(message):
    user_id = admin_reply_to[message.from_user.id]
    try:
        bot.send_message(user_id, f"📨 Ответ поддержки:\n\n{message.text}")
        bot.send_message(message.chat.id, "✅ Отправлено!")
    except:
        bot.send_message(message.chat.id, "❌ Не удалось отправить.")
    del admin_reply_to[message.from_user.id]

# ============ КНОПКИ АДМИНА ============
@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    if call.data == "tickets":
        cursor.execute("SELECT * FROM tickets WHERE status='open'")
        tickets = cursor.fetchall()
        if not tickets:
            bot.answer_callback_query(call.id, "Нет тикетов", show_alert=True)
            return
        for user_id, username, _ in tickets:
            bot.send_message(call.message.chat.id, f"👤 @{username} (ID: {user_id})", reply_markup=ticket_keyboard(user_id))

    elif call.data.startswith("reply_"):
        user_id = int(call.data.split("_")[1])
        admin_reply_to[call.from_user.id] = user_id
        bot.send_message(call.message.chat.id, f"✏️ Напишите ответ для ID {user_id}:")

    elif call.data.startswith("close_"):
        user_id = int(call.data.split("_")[1])
        cursor.execute("UPDATE tickets SET status='closed' WHERE user_id=?", (user_id,))
        conn.commit()
        try:
            bot.send_message(user_id, "🔒 Тикет закрыт. Если остались вопросы — пишите снова!")
        except:
            pass
        bot.edit_message_text("🔒 Тикет закрыт", call.message.chat.id, call.message.message_id)

    bot.answer_callback_query(call.id)

# ============ ЗАПУСК ============
print("Бот запущен!")
bot.infinity_polling()
