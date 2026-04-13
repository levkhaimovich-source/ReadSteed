import sqlite3
import hashlib
import random
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

DB_PATH = os.path.join(os.path.dirname(__file__), "rsvp_app.db")

# ==========================================
# EMAIL CONFIGURATION
# You must fill these in with your real credentials!
# We recommend using Gmail and creating an "App Password" 
# ==========================================
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "your-email@gmail.com"
SENDER_PASSWORD = "your-app-password"

def send_verification_email(receiver_email: str, code: str):
    """Sends the 6-digit code to the user's email."""
    if SENDER_EMAIL == "your-email@gmail.com":
        raise ValueError("Please configure your email credentials in database.py")
        
    msg = MIMEMultipart()
    msg['From'] = SENDER_EMAIL
    msg['To'] = receiver_email
    msg['Subject'] = "RSVP Reader - Verification Code"

    body = f"Welcome to RSVP Reader!\n\nYour 6-digit verification code is: {code}\n\nHave a great reading session!"
    msg.attach(MIMEText(body, 'plain'))

    server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
    server.starttls()
    server.login(SENDER_EMAIL, SENDER_PASSWORD)
    server.send_message(msg)
    server.quit()

# In-memory session state
current_user = {
    "is_logged_in": False,
    "is_guest": True,
    "user_id": None,
    "username": "Guest",
    "email": None,
    "is_premium": False
}

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            username TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            verification_code TEXT,
            is_verified BOOLEAN DEFAULT 0,
            is_premium BOOLEAN DEFAULT 0,
            saved_text TEXT DEFAULT '',
            saved_index INTEGER DEFAULT 0
        )
    ''')
    # Try to add columns if table already existed without them
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN saved_text TEXT DEFAULT ''")
        cursor.execute("ALTER TABLE users ADD COLUMN saved_index INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass # Column might already exist
        
    conn.commit()
    conn.close()

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def create_user(email: str, username: str, password: str) -> bool:
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check if email exists
        cursor.execute("SELECT id FROM users WHERE email=?", (email,))
        if cursor.fetchone():
            conn.close()
            return False # User already exists
            
        code = str(random.randint(100000, 999999))
        
        try:
            send_verification_email(email, code)
        except Exception as e:
            print(f"Failed to send email (Did you configure database.py?): {e}")
            print(f"\n[{email}] FALLBACK - Mock Verification Code: {code}\n")
        
        cursor.execute(
            "INSERT INTO users (email, username, password_hash, verification_code) VALUES (?, ?, ?, ?)",
            (email, username, hash_password(password), code)
        )
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error creating user: {e}")
        return False

def verify_code(email: str, code: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE email=? AND verification_code=?", (email, code))
    user = cursor.fetchone()
    
    if user:
        cursor.execute("UPDATE users SET is_verified=1, verification_code=NULL WHERE id=?", (user[0],))
        conn.commit()
        conn.close()
        return True
    conn.close()
    return False

def login(email: str, password: str) -> tuple[bool, str]:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, is_verified, is_premium FROM users WHERE email=? AND password_hash=?", 
                   (email, hash_password(password)))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        if not user[2]:  # is_verified
            return False, "Not verified"
            
        current_user.update({
            "is_logged_in": True,
            "is_guest": False,
            "user_id": user[0],
            "username": user[1],
            "email": email,
            "is_premium": bool(user[3])
        })
        return True, "Success"
    return False, "Invalid credentials"

def login_guest():
    current_user.update({
        "is_logged_in": True,
        "is_guest": True,
        "user_id": None,
        "username": "Guest",
        "email": None,
        "is_premium": False
    })

def logout():
    current_user.update({
        "is_logged_in": False,
        "is_guest": True,
        "user_id": None,
        "username": "Guest",
        "email": None,
        "is_premium": False
    })

def upgrade_to_premium():
    if current_user["is_guest"] or not current_user["user_id"]:
        return False
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET is_premium=1 WHERE id=?", (current_user["user_id"],))
    conn.commit()
    conn.close()
    
    current_user["is_premium"] = True
    return True

def save_progress(text: str, index: int) -> bool:
    if current_user["is_guest"] or not current_user["user_id"]:
        return False
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET saved_text=?, saved_index=? WHERE id=?", 
                   (text, index, current_user["user_id"]))
    conn.commit()
    conn.close()
    return True

def load_progress() -> tuple[str, int]:
    if current_user["is_guest"] or not current_user["user_id"]:
        return "", 0
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT saved_text, saved_index FROM users WHERE id=?", 
                   (current_user["user_id"],))
    row = cursor.fetchone()
    conn.close()
    
    if row and row[0]:
        return row[0], row[1]
    return "", 0
