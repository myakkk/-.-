import sqlite3
import json
from datetime import datetime

# Импорт вопросов из файла questions.py, если он существует
try:
    from questions import ALL_DATA
except ImportError:
    ALL_DATA = {}

DB_NAME = 'quiz_app_pro.db'

def get_db_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Создает таблицы и заполняет базу начальными данными"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        password TEXT NOT NULL,
        role TEXT DEFAULT 'student')''')
    
    # Таблица результатов
    cursor.execute('''CREATE TABLE IF NOT EXISTS results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        subject TEXT NOT NULL,
        score INTEGER NOT NULL,
        total INTEGER NOT NULL,
        date TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id))''')

    # Таблица вопросов
    cursor.execute('''CREATE TABLE IF NOT EXISTS questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT NOT NULL,
        question TEXT NOT NULL,
        options TEXT NOT NULL,
        answer TEXT NOT NULL,
        explanation TEXT DEFAULT '')''')

    # Загрузка вопросов из questions.py, если база пуста
    cursor.execute('SELECT count(*) FROM questions')
    if cursor.fetchone()[0] == 0 and ALL_DATA:
        mapping = {
            "history": "Қазақстан тарихы",
            "math": "Математикалық сауаттылық",
            "reading": "Оқу сауаттылығы"
        }
        for key, qs in ALL_DATA.items():
            subject_name = mapping.get(key, key)
            for q in qs:
                expl = q.get('explanation', 'Түсіндірме жоқ.')
                cursor.execute(
                    'INSERT INTO questions (subject, question, options, answer, explanation) VALUES (?, ?, ?, ?, ?)',
                    (subject_name, q['q'], json.dumps(q['opts']), q['a'], expl)
                )
    
    # Создание аккаунта учителя, если его нет
    cursor.execute("SELECT * FROM users WHERE role = 'teacher'")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (username, full_name, password, role) VALUES (?, ?, ?, ?)", 
                       ('admin', 'Ұстаз Сатбаев', 'admin123', 'teacher'))
    
    conn.commit()
    conn.close()

def login_user(username, password):
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password)).fetchone()
    conn.close()
    return user

def register_user(username, full_name, password):
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO users (username, full_name, password) VALUES (?, ?, ?)', (username, full_name, password))
        conn.commit()
        return True
    except: return False
    finally: conn.close()

def change_password(user_id, new_password):
    conn = get_db_connection()
    try:
        conn.execute('UPDATE users SET password = ? WHERE id = ?', (new_password, user_id))
        conn.commit()
        return True
    except: return False
    finally: conn.close()

def save_result(user_id, subject, score, total):
    conn = get_db_connection()
    conn.execute('INSERT INTO results (user_id, subject, score, total, date) VALUES (?, ?, ?, ?, ?)', 
                 (user_id, subject, score, total, datetime.now().strftime("%Y-%m-%d %H:%M")))
    conn.commit()
    conn.close()

def get_questions_by_subject(subject, limit=10):
    conn = get_db_connection()
    rows = conn.execute('SELECT * FROM questions WHERE subject = ? ORDER BY RANDOM() LIMIT ?', (subject, limit)).fetchall()
    conn.close()
    return [{"q": r["question"], "opts": json.loads(r["options"]), "a": r["answer"], "expl": r["explanation"]} for r in rows]

def get_my_results(user_id):
    conn = get_db_connection()
    rows = conn.execute('SELECT * FROM results WHERE user_id = ? ORDER BY id DESC', (user_id,)).fetchall()
    conn.close()
    return rows

def get_leaderboard_general():
    conn = get_db_connection()
    query = '''
        SELECT u.full_name,
               COALESCE(MAX(CASE WHEN r.subject = 'Қазақстан тарихы' THEN r.score END), 0) as history,
               COALESCE(MAX(CASE WHEN r.subject = 'Математикалық сауаттылық' THEN r.score END), 0) as math,
               COALESCE(MAX(CASE WHEN r.subject = 'Оқу сауаттылығы' THEN r.score END), 0) as reading,
               (COALESCE(MAX(CASE WHEN r.subject = 'Қазақстан тарихы' THEN r.score END), 0) +
                COALESCE(MAX(CASE WHEN r.subject = 'Математикалық сауаттылық' THEN r.score END), 0) +
                COALESCE(MAX(CASE WHEN r.subject = 'Оқу сауаттылығы' THEN r.score END), 0)) as total_score
        FROM users u
        LEFT JOIN results r ON u.id = r.user_id
        WHERE u.role = 'student'
        GROUP BY u.id
        ORDER BY total_score DESC
    '''
    rows = conn.execute(query).fetchall()
    conn.close()
    return rows

# --- Функции для учителя ---
def get_all_questions_for_teacher():
    conn = get_db_connection()
    rows = conn.execute('SELECT id, subject, question FROM questions ORDER BY id DESC').fetchall()
    conn.close()
    return rows

def delete_question(question_id):
    conn = get_db_connection()
    try:
        conn.execute('DELETE FROM questions WHERE id = ?', (question_id,))
        conn.commit()
        return True
    except: return False
    finally: conn.close()

def add_question(subject, question, opts, answer, explanation=""):
    conn = get_db_connection()
    conn.execute('INSERT INTO questions (subject, question, options, answer, explanation) VALUES (?, ?, ?, ?, ?)',
                 (subject, question, json.dumps(opts), answer, explanation))
    conn.commit()
    conn.close()

# --- Статистика ---
def get_user_stats(user_id):
    conn = get_db_connection()
    # Количество сданных тестов
    total_tests = conn.execute("SELECT COUNT(*) FROM results WHERE user_id = ?", (user_id,)).fetchone()[0]
    # Средний процент
    avg_score = conn.execute("SELECT AVG(CAST(score AS FLOAT)/total*100) FROM results WHERE user_id = ?", (user_id,)).fetchone()[0]
    conn.close()
    return total_tests, (avg_score if avg_score else 0)
