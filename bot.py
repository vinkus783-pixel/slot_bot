import asyncio
import random
import sqlite3
import datetime
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# ============================================
# НАСТРОЙКИ
# ============================================

# Токен читается из переменной окружения TOKEN
BOT_TOKEN = os.getenv("TOKEN")
if not BOT_TOKEN:
    raise ValueError("Токен не найден! Установите переменную окружения TOKEN.")

# Настройки добычи
MINE_INTERVAL = 7200  # 2 часа
MINE_MIN = 1
MINE_MAX = 5

# Порог джекпота
JACKPOT_THRESHOLD = 100000

# ============================================
# БАЗА ДАННЫХ
# ============================================

def init_db():
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    
    cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            coins INTEGER DEFAULT 100,
            last_mine TIMESTAMP,
            referrer_id INTEGER DEFAULT 0,
            total_spins INTEGER DEFAULT 0,
            total_wins INTEGER DEFAULT 0
        )
    ''')
    
    cur.execute('''
        CREATE TABLE IF NOT EXISTS jackpot (
            id INTEGER PRIMARY KEY CHECK (id=1),
            total_coins INTEGER DEFAULT 0
        )
    ''')
    cur.execute("INSERT OR IGNORE INTO jackpot (id, total_coins) VALUES (1, 0)")
    
    cur.execute('''
        CREATE TABLE IF NOT EXISTS admin_balance (
            id INTEGER PRIMARY KEY CHECK (id=1),
            commission_coins INTEGER DEFAULT 0
        )
    ''')
    cur.execute("INSERT OR IGNORE INTO admin_balance (id, commission_coins) VALUES (1, 0)")
    
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cur.fetchone()
    conn.close()
    
    if not user:
        conn = sqlite3.connect('slots.db')
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (user_id, coins, last_mine) VALUES (?, 100, ?)",
            (user_id, datetime.datetime.now())
        )
        conn.commit()
        conn.close()
        return get_user(user_id)
    
    return {
        'user_id': user[0],
        'coins': user[1],
        'last_mine': user[2],
        'referrer_id': user[3],
        'total_spins': user[4],
        'total_wins': user[5]
    }

def update_coins(user_id, amount):
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    cur.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

def update_stats(user_id, won):
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    if won:
        cur.execute("UPDATE users SET total_spins = total_spins + 1, total_wins = total_wins + 1 WHERE user_id = ?", (user_id,))
    else:
        cur.execute("UPDATE users SET total_spins = total_spins + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def update_last_mine(user_id):
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    cur.execute("UPDATE users SET last_mine = ? WHERE user_id = ?", (datetime.datetime.now(), user_id))
    conn.commit()
    conn.close()

def get_jackpot():
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    cur.execute("SELECT total_coins FROM jackpot WHERE id = 1")
    result = cur.fetchone()
    conn.close()
    return result[0] if result else 0

def add_to_jackpot(amount):
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    cur.execute("UPDATE jackpot SET total_coins = total_coins + ? WHERE id = 1", (amount,))
    conn.commit()
    conn.close()

def reset_jackpot():
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    cur.execute("UPDATE jackpot SET total_coins = 0 WHERE id = 1")
    conn.commit()
    conn.close()

def add_commission(amount):
    conn = sqlite3.connect('slots.db')
    cur = conn.cursor()
    cur.execute("UPDATE admin_balance SET commission_coins = commission_coins + ? WHERE id = 1", (amount,))
    conn.commit()
    conn.close()

# ============================================
# КЛАВИАТУРЫ
# ============================================

def main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎰 Крутить слот", callback_data="spin_menu")],
        [InlineKeyboardButton(text="⛏️ Добыть монеты", callback_data="mine")],
        [InlineKeyboardButton(text="🏆 Джекпот", callback_data="jackpot")],
        [InlineKeyboardButton(text="📊 Профиль", callback_data="profile")]
    ])

# ============================================
# СОЗДАНИЕ БОТА И ДИСПЕТЧЕРА
# ============================================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ============================================
# КОМАНДЫ
# ============================================

@dp.message(Command("start"))
async def start(message: types.Message):
    user = get_user(message.from_user.id)
    jackpot = get_jackpot()
    
    # Реферальная система
    args = message.text.split()
    if len(args) > 1 and args[1].isdigit():
        referrer_id = int(args[1])
        if referrer_id != message.from_user.id:
            ref_user = get_user(referrer_id)
            if ref_user:
                update_coins(referrer_id, 20)
                await bot.send_message(referrer_id, f"🎉 По вашему приглашению зашёл новый игрок! +20 монет")
    
    await message.answer(
        f"🎰 **Добро пожаловать в СлотоМанию!**\n\n"
        f"💰 Твой баланс: {user['coins']} монет\n"
        f"🏆 Джекпот: {jackpot} монет\n\n"
        f"Выбери действие:",
        reply_markup=main_keyboard(),
        parse_mode="Markdown"
    )

@dp.callback_query(F.data == "spin_menu")
async def spin_menu(callback: types.CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎰 10 монет", callback_data="spin_10")],
        [InlineKeyboardButton(text="🎰 50 монет", callback_data="spin_50")],
        [InlineKeyboardButton(text="🎰 100 монет", callback_data="spin_100")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back")]
    ])
    await callback.message.edit_text(
        f"🎰 Выбери ставку:",
        reply_markup=keyboard
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("spin_"))
async def spin_slot(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    bet = int(callback.data.split("_")[1])
    
    if user['coins'] < bet:
        await callback.answer(f"❌ Недостаточно монет! Нужно {bet}", show_alert=True)
        return
    
    update_coins(user_id, -bet)
    
    random.seed(datetime.datetime.now().timestamp() + user_id)
    roll = random.randint(1, 100)
    
    win_coins = 0
    is_win = False
    message_text = ""
    
    if roll <= 40:
        win_coins = bet * 2
        is_win = True
        message_text = f"🍒 x2! Выиграл {win_coins} монет!"
    elif roll <= 55:
        win_coins = bet * 5
        is_win = True
        message_text = f"💎 x5! Выиграл {win_coins} монет!"
    elif roll <= 60:
        jackpot = get_jackpot()
        win_coins = jackpot
        is_win = True
        reset_jackpot()
        message_text = f"🔥 ДЖЕКПОТ! {win_coins} монет! 🎉"
    else:
        to_jackpot = int(bet * 0.8)
        add_to_jackpot(to_jackpot)
        commission = bet - to_jackpot
        add_commission(commission)
        message_text = f"❌ Проигрыш! {to_jackpot} монет ушли в джекпот"
    
    if win_coins > 0:
        update_coins(user_id, win_coins)
    
    update_stats(user_id, is_win)
    
    user = get_user(user_id)
    jackpot = get_jackpot()
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎰 Крутить ещё", callback_data=f"spin_{bet}")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back")]
    ])
    
    await callback.message.edit_text(
        f"{message_text}\n\n"
        f"💰 Баланс: {user['coins']} монет\n"
        f"🏆 Джекпот: {jackpot} монет",
        reply_markup=keyboard
    )
    await callback.answer()

@dp.callback_query(F.data == "mine")
async def mine_coins(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    if user['last_mine']:
        last_mine = datetime.datetime.fromisoformat(user['last_mine'])
        time_diff = (datetime.datetime.now() - last_mine).total_seconds()
        if time_diff < MINE_INTERVAL:
            remaining = int(MINE_INTERVAL - time_diff)
            minutes = remaining // 60
            seconds = remaining % 60
            await callback.answer(
                f"⏳ Следующая добыча через {minutes} мин {seconds} сек",
                show_alert=True
            )
            return
    
    mined = random.randint(MINE_MIN, MINE_MAX)
    update_coins(user_id, mined)
    update_last_mine(user_id)
    
    user = get_user(user_id)
    await callback.message.edit_text(
        f"⛏️ Ты добыл {mined} монет!\n"
        f"💰 Баланс: {user['coins']} монет\n\n"
        f"Следующая добыча через 2 часа.",
        reply_markup=main_keyboard()
    )
    await callback.answer()

@dp.callback_query(F.data == "jackpot")
async def show_jackpot(callback: types.CallbackQuery):
    jackpot = get_jackpot()
    await callback.answer(f"🏆 Текущий джекпот: {jackpot} монет", show_alert=True)

@dp.callback_query(F.data == "profile")
async def profile(callback: types.CallbackQuery):
    user = get_user(callback.from_user.id)
    jackpot = get_jackpot()
    
    win_rate = round((user['total_wins'] / user['total_spins'] * 100) if user['total_spins'] > 0 else 0, 1)
    
    # Исправлено: получаем username бота через get_me()
    me = await bot.get_me()
    ref_link = f"https://t.me/{me.username}?start={user['user_id']}"
    
    await callback.message.edit_text(
        f"📊 **ТВОЙ ПРОФИЛЬ**\n\n"
        f"💰 Монет: {user['coins']}\n"
        f"🎰 Спинов: {user['total_spins']}\n"
        f"🏆 Побед: {user['total_wins']}\n"
        f"📈 Процент побед: {win_rate}%\n"
        f"🏆 Джекпот: {jackpot} монет\n\n"
        f"🔗 Твоя реферальная ссылка:\n{ref_link}\n"
        f"Приведи друга и получи 20 монет!",
        reply_markup=main_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()

@dp.callback_query(F.data == "back")
async def back(callback: types.CallbackQuery):
    user = get_user(callback.from_user.id)
    jackpot = get_jackpot()
    await callback.message.edit_text(
        f"🎰 **СлотоМания**\n\n"
        f"💰 Баланс: {user['coins']} монет\n"
        f"🏆 Джекпот: {jackpot} монет",
        reply_markup=main_keyboard(),
        parse_mode="Markdown"
    )

# ============================================
# ЗАПУСК
# ============================================

async def main():
    init_db()
    print("🚀 Бот запущен!")
    me = await bot.get_me()
    print(f"📱 Имя бота: @{me.username}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
