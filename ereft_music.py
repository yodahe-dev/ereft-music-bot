import os
import sqlite3
import random
import telebot
from telebot import types

# Your verified active Telegram token string
BOT_TOKEN = "8904150467:AAHaGUY6B2HBkgZWEG_9dv33WrM4USydJT0"
MEDIA_DIR = "./ereft_music_vault"
DB_FILE = "ereft_music.db"

# Create storage directory on your PC hard drive if it doesn't exist
if not os.path.exists(MEDIA_DIR):
    os.makedirs(MEDIA_DIR)

bot = telebot.TeleBot(BOT_TOKEN)

# --- SQLite Local Storage Management Initialization ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('CREATE TABLE IF NOT EXISTS folders (id TEXT PRIMARY KEY, name TEXT UNIQUE)')
    c.execute('CREATE TABLE IF NOT EXISTS tracks (file_id TEXT PRIMARY KEY, title TEXT, duration INTEGER, folder_id TEXT, FOREIGN KEY(folder_id) REFERENCES folders(id))')
    
    # Pre-seed your exact customized core folder directories
    defaults = [
        ('mezmur', '⛪ Orthodox Mezmure'),
        ('gym-motivation', '🔥 Motivational Gym'),
        ('gym-sad', '😢 Sad Gym Music'),
        ('podcasts', '🎙️ Podcasts'),
        ('books', '📚 Book Reviews')
    ]
    c.executemany('INSERT OR IGNORE INTO folders VALUES (?, ?)', defaults)
    conn.commit()
    conn.close()

def db_query(query, args=(), fetch=False, fetch_one=False):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(query, args)
    conn.commit()
    res = c.fetchone() if fetch_one else (c.fetchall() if fetch else None)
    conn.close()
    return res

# --- Main Dashboard Matrix Navigation Menu ---
def get_dashboard_markup():
    markup = types.InlineKeyboardMarkup()
    folders = db_query("SELECT id, name FROM folders", fetch=True)
    
    for f_id, f_name in folders:
        count = db_query("SELECT COUNT(*) FROM tracks WHERE folder_id = ?", (f_id,), fetch_one=True)[0]
        markup.add(types.InlineKeyboardButton(text=f"{f_name} ({count} tracks)", callback_data=f"view_pl:{f_id}"))
        
    markup.add(types.InlineKeyboardButton(text="✨ ➕ Create Custom Playlist", callback_data="trigger_create"))
    return markup

@bot.message_handler(commands=['start', 'menu'])
def send_welcome(message):
    msg_text = "🍊 *Welcome to Ereft Music Desktop Engine*\n\nForward or upload your audio tracks here directly to save them to your PC library, or choose a playlist directory folder to play your saved music:"
    bot.send_message(message.chat.id, msg_text, parse_mode="Markdown", reply_markup=get_dashboard_markup())

# --- Custom Playlist Folder Creation Workflow ---
@bot.callback_query_handler(func=lambda call: call.data == "trigger_create")
def prompt_folder_creation(call):
    bot.answer_callback_query(call.id)
    sent_msg = bot.send_message(call.message.chat.id, "✏️ *Type the exact title for your new playlist folder below:*", parse_mode="Markdown")
    bot.register_next_step_handler(sent_msg, process_folder_name)

def process_folder_name(message):
    folder_name = message.text.strip()
    folder_id = f"custom_{random.randint(10000, 99999)}"
    
    try:
        db_query("INSERT INTO folders VALUES (?, ?)", (folder_id, folder_name))
        bot.send_message(message.chat.id, f"🎉 Playlist folder *{folder_name}* created and logged locally!", parse_mode="Markdown")
    except sqlite3.IntegrityError:
        bot.send_message(message.chat.id, "❌ That playlist name already exists.")
        
    # Re-display main application control hub dashboard
    bot.send_message(message.chat.id, "🍊 Select an action item:", reply_markup=get_dashboard_markup())

# --- Audio Ingestion and Local Drive Downloading Core Pipeline ---
@bot.message_handler(content_types=['audio'])
def handle_audio_upload(message):
    audio = message.audio
    file_id = audio.file_id
    title = audio.title or f"Track_{file_id[:6]}"
    duration = audio.duration
    
    status_msg = bot.send_message(message.chat.id, f"⏳ *Ereft Storage:* Downloading \"{title}\" straight to your PC hard drive...", parse_mode="Markdown")
    
    try:
        # Fetch file info directly from Telegram download edge servers
        file_info = bot.get_file(file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        # Write files into local physical vault directory matching file_id markers
        local_filename = os.path.join(MEDIA_DIR, f"{file_id}.mp3")
        with open(local_filename, 'wb') as new_file:
            new_file.write(downloaded_file)
            
        # Register audio profile details inside SQLite tracking catalog record rows
        db_query("INSERT OR REPLACE INTO tracks VALUES (?, ?, ?, NULL)", (file_id, title, duration))
        
        # Present choice array mappings
        markup = types.InlineKeyboardMarkup()
        folders = db_query("SELECT id, name FROM folders", fetch=True)
        for f_id, f_name in folders:
            markup.add(types.InlineKeyboardButton(text=f"📥 Move to: {f_name}", callback_data=f"assign:{f_id}:{file_id}"))
        markup.add(types.InlineKeyboardButton(text="❌ Keep Unassigned", callback_data="dismiss"))
        
        bot.delete_message(message.chat.id, status_msg.message_id)
        bot.send_message(message.chat.id, f"✅ *Successfully Cached:* \"{title}\"\nWhere should we sort it?", parse_mode="Markdown", reply_markup=markup)
    except Exception as e:
        bot.edit_message_text(f"❌ Storage error saving track data: {str(e)}", message.chat.id, status_msg.message_id)

# --- Track Sorting Callbacks ---
@bot.callback_query_handler(func=lambda call: call.data.startswith("assign:"))
def assign_track_callback(call):
    bot.answer_callback_query(call.id)
    _, folder_id, file_id = call.data.split(":")
    
    db_query("UPDATE tracks SET folder_id = ? WHERE file_id = ?", (folder_id, file_id))
    folder_name = db_query("SELECT name FROM folders WHERE id = ?", (folder_id,), fetch_one=True)[0]
    
    bot.edit_message_text(f"✅ Track successfully categorized into *{folder_name}* layout container folder!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    bot.send_message(call.message.chat.id, "🍊 Core Music Dashboard Window:", reply_markup=get_dashboard_markup())

# --- Playlist Content Inspection & Playback Navigation Control Layouts ---
@bot.callback_query_handler(func=lambda call: call.data.startswith("view_pl:"))
def view_playlist_folder(call):
    bot.answer_callback_query(call.id)
    _, folder_id = call.data.split(":")
    
    folder_name = db_query("SELECT name FROM folders WHERE id = ?", (folder_id,), fetch_one=True)[0]
    tracks = db_query("SELECT file_id, title FROM tracks WHERE folder_id = ?", (folder_id,), fetch=True)
    
    if not tracks:
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton(text="⬅️ Back to Dashboard Menu", callback_data="menu_home"))
        bot.edit_message_text(f"📁 Folder *{folder_name}* is currently empty.\nForward music tracks to populate it!", call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=markup)
        return
        
    display_text = f"🎵 *Active Playlist Folder: {folder_name}*\n\nTracks cached on PC:\n"
    for idx, (_, title) in enumerate(tracks, 1):
        display_text += f"*{idx}.* {title}\n"
        
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(text="▶️ Play In Order Sequence", callback_data=f"play:normal:{folder_id}"))
    markup.add(types.InlineKeyboardButton(text="🔀 Random Shuffle Play", callback_data=f"play:shuffle:{folder_id}"))
    markup.add(types.InlineKeyboardButton(text="⬅️ Back to Library Menu", callback_data="menu_home"))
    
    bot.edit_message_text(display_text, call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("play:"))
def fire_playlist_playback(call):
    bot.answer_callback_query(call.id)
    _, mode, folder_id = call.data.split(":")
    
    tracks = db_query("SELECT file_id FROM tracks WHERE folder_id = ?", (folder_id,), fetch=True)
    track_list = [t[0] for t in tracks]
    
    if mode == "shuffle":
        random.shuffle(track_list)
        
    bot.edit_message_text("⚡ *Ereft Media Server Playing...* Queue dispatched down to your chat container below!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    
    # Sequentially output and stream files down to user native interface blocks
    for file_id in track_list:
        try:
            bot.send_audio(call.message.chat.id, audio=file_id)
        except Exception:
            continue

@bot.callback_query_handler(func=lambda call: call.data in ["menu_home", "dismiss"])
def go_home_callback(call):
    bot.answer_callback_query(call.id)
    if call.data == "dismiss":
        bot.delete_message(call.message.chat.id, call.message.message_id)
    else:
        bot.edit_message_text("🍊 Core Music Dashboard Window:", call.message.chat.id, call.message.message_id, reply_markup=get_dashboard_markup())

if __name__ == '__main__':
    init_db()
    print("🚀 Ereft Music Client is running perfectly on your PC hardware.")
    print("Go to Telegram and click /start on your bot handle to begin listening!")
    bot.infinity_polling()