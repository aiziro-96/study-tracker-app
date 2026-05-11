from flask import Flask, render_template, request, redirect
import sqlite3
from datetime import datetime, timedelta

app = Flask(__name__)

# --------------------------
# 時間表示用関数
# --------------------------
def format_time(minutes):
    hours = minutes // 60
    mins = minutes % 60
    if hours > 0:
        return f"{hours}時間{mins}分"
    else:
        return f"{mins}分"

# --------------------------
# DB初期化
# --------------------------
def init_db():
    conn = sqlite3.connect("growth.db")
    cur = conn.cursor()

    # usersテーブル
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL
        )
    """)

    # logsテーブル（user_id追加）
    cur.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            category TEXT,
            study_time INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()

init_db()

def create_default_user():
    conn = sqlite3.connect("growth.db")
    cur = conn.cursor()

    cur.execute("SELECT * FROM users")
    if not cur.fetchone():
        cur.execute("INSERT INTO users (username) VALUES (?)", ("kiram",))
        conn.commit()

    conn.close()

create_default_user()

CATEGORIES = ["ITパスポート", "プログラミング", "HSK", "GCI","数学", "その他"]

# --------------------------
# ホームページ
# --------------------------
@app.route("/", methods=["GET", "POST"])
def home():
    conn = sqlite3.connect("growth.db")
    cur = conn.cursor()

    now = datetime.now()

    # 今日の6時を起点
    if now.hour < 6:
        today_date = (now - timedelta(days=1)).date()
    else:
        today_date = now.date()
    start_of_today = datetime.combine(today_date, datetime.min.time()) + timedelta(hours=6)
    end_of_today = start_of_today + timedelta(days=1)

    # URLから年月取得
    year = request.args.get("year", type=int)
    month = request.args.get("month", type=int)

    if not year or not month:
        year = today_date.year
        month = today_date.month

    # 今週（月曜日6時）を起点
    start_week_date = today_date - timedelta(days=today_date.weekday())
    start_of_week = datetime.combine(start_week_date, datetime.min.time()) + timedelta(hours=6)
    end_of_week = start_of_week + timedelta(days=7)

    from datetime import date

    if month == 1:
        prev_year = year - 1
        prev_month = 12
    else:
        prev_year = year
        prev_month = month - 1

    if month == 12:
        next_year = year + 1
        next_month = 1
    else:
        next_year = year
        next_month = month + 1

    # --------------------------
    # POSTで学習記録追加
    # --------------------------
    if request.method == "POST":
        category = request.form["category"]
        study_time = int(request.form["study_time"])
        user_id = 1

        cur.execute(
            "INSERT INTO logs (user_id, category, study_time, created_at) VALUES (?, ?, ?, ?)",
            (user_id, category, study_time, start_of_today.strftime("%Y-%m-%d %H:%M:%S"))   
        )
        conn.commit()
        return redirect("/")

    # --------------------------
    # 全データ取得
    # --------------------------
    cur.execute("SELECT * FROM logs WHERE user_id = 1 ORDER BY created_at DESC")
    logs = cur.fetchall()

    # 今日の合計
    cur.execute(
        "SELECT SUM(study_time) FROM logs WHERE user_id = 1 AND created_at >= ? AND created_at < ?",
        (start_of_today, end_of_today)
    )
    today_total = cur.fetchone()[0] or 0
    today_total_str = format_time(today_total)

    # 今週の合計
    cur.execute(
        "SELECT SUM(study_time) FROM logs WHERE user_id = 1 AND created_at >= ? AND created_at < ?",
        (start_of_week, end_of_week)
    )
    week_total = cur.fetchone()[0] or 0
    week_total_str = format_time(week_total)

    #総XP　（全学習時間）
    cur.execute("SELECT SUM(study_time) FROM logs WHERE user_id = 1")
    total_xp = cur.fetchone()[0] or 0

    if total_xp < 300:
        level = 1
        next_level_xp = 300
    elif total_xp < 800:
        level = 2
        next_level_xp = 800
    elif total_xp < 1500:
        level = 3
        next_level_xp = 1500
    else:
        level = 4
        next_level_xp = 3000

    progress_percent = int((total_xp / next_level_xp) * 100) 
    if progress_percent > 100:
        progress_percent = 100

    # カテゴリ別合計
    cur.execute("""
        SELECT category, SUM(study_time)
        FROM logs
        WHERE user_id = 1
        GROUP BY category
    """)
    category_totals = cur.fetchall()
    labels = [row[0] for row in category_totals]
    values = [row[1] for row in category_totals]
    
    cur.execute("""
        SELECT DATE(created_at), SUM(study_time)
        FROM logs
        WHERE user_id = 1
        GROUP BY DATE(created_at)
    """)

    daily_totals_raw = cur.fetchall()

    daily_totals = {
        row[0]: row[1]
        for row in daily_totals_raw
    }

    import calendar

    year = today_date.year
    month = today_date.month

    cal = calendar.Calendar(firstweekday=0)  # 月曜始まり
    month_days = cal.monthdayscalendar(year, month)

    conn.close()

    # --------------------------
    # レンダリング
    # --------------------------
    return render_template(
        "index.html",
        logs=logs,
        categories=CATEGORIES,
        category_totals=category_totals,
        today_total_str=today_total_str,
        week_total_str=week_total_str,
        labels=labels,
        values=values,
        total_xp=total_xp,
        level=level,
        progress_percent=progress_percent,
        daily_totals=daily_totals,
        month_days=month_days,
        year=year,
        month=month,
        prev_year=prev_year,
        prev_month=prev_month,
        next_year=next_year,
        next_month=next_month,
        today_str=datetime.now().strftime("%Y-%m-%d"),
    )

@app.route("/day/<date_str>")
def day_detail(date_str):
    conn = sqlite3.connect("growth.db")
    cur = conn.cursor()

    cur.execute("""
        SELECT category, study_time, created_at
        FROM logs
        WHERE user_id = 1
        AND DATE(created_at) = ?
        ORDER BY created_at DESC
    """, (date_str,))

    logs = cur.fetchall()
    conn.close()

    return render_template("day_detail.html", logs=logs, date_str=date_str)

# --------------------------
# 削除
# --------------------------
@app.route("/delete/<int:log_id>")
def delete_log(log_id):
    conn = sqlite3.connect("growth.db")
    cur = conn.cursor()
    cur.execute("DELETE FROM logs WHERE id = ?", (log_id,))
    conn.commit()
    conn.close()
    return redirect("/")

# --------------------------
# 実行
# --------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
