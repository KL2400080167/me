import calendar
import io
import json
import os
import secrets
import sqlite3
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template_string,
    request,
    send_file,
    session,
    url_for,
)


app = Flask(__name__)
deployment_mode = os.environ.get("ZAARAH_ENV") == "production"
secret_key = os.environ.get("ZAARAH_SECRET_KEY")
if deployment_mode and not secret_key:
    raise RuntimeError("Set ZAARAH_SECRET_KEY before running in production.")
app.secret_key = secret_key or secrets.token_hex(32)
login_username = os.environ.get("ZAARAH_USERNAME")
login_password = os.environ.get("ZAARAH_PASSWORD")
if not login_username or not login_password:
    raise RuntimeError("Set ZAARAH_USERNAME and ZAARAH_PASSWORD before starting the app.")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=deployment_mode,
    MAX_CONTENT_LENGTH=9 * 1024 * 1024,
)

DATABASE = Path(__file__).with_name("zaarah_journal.sqlite3")
HABITS = [
    "Wake up at 5:00 AM.",
    "No junk food.",
    "Follow a healthy eating routine.",
    "Complete daily workout.",
    "Walk for at least 30 minutes.",
    "Keep recreational screen time below 1 hour.",
    "Study for at least 3–4 focused hours.",
    "Practice Python or Java.",
    "Practice DSA or problem-solving.",
    "Drink 2–3 litres of water.",
    "Avoid unnecessary scrolling on Instagram and other social media.",
    "Maintain personal hygiene and skincare.",
    "Read or learn something useful.",
    "Sleep on time and aim for 7–9 hours of sleep.",
]


def connect_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_db():
    db = connect_db()
    try:
        db.execute(
            """CREATE TABLE IF NOT EXISTS challenge_days (
                day_number INTEGER PRIMARY KEY CHECK(day_number BETWEEN 1 AND 21),
                habits TEXT NOT NULL,
                day_notes TEXT NOT NULL DEFAULT '',
                accomplishments TEXT NOT NULL DEFAULT '',
                improvements TEXT NOT NULL DEFAULT ''
            )"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS calendar_days (
                day TEXT PRIMARY KEY,
                completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0, 1)),
                happened TEXT NOT NULL DEFAULT '',
                grateful TEXT NOT NULL DEFAULT '',
                learned TEXT NOT NULL DEFAULT '',
                photo BLOB,
                photo_mime_type TEXT
            )"""
        )
        calendar_columns = {
            row["name"] for row in db.execute("PRAGMA table_info(calendar_days)")
        }
        if "photo" not in calendar_columns:
            db.execute("ALTER TABLE calendar_days ADD COLUMN photo BLOB")
        if "photo_mime_type" not in calendar_columns:
            db.execute("ALTER TABLE calendar_days ADD COLUMN photo_mime_type TEXT")
        db.execute(
            """CREATE TABLE IF NOT EXISTS vision_board (
                id INTEGER PRIMARY KEY CHECK(id = 1),
                image BLOB NOT NULL,
                mime_type TEXT NOT NULL
            )"""
        )
        db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('challenge_start', '2026-12-09')"
        )
        db.commit()
    finally:
        db.close()


initialize_db()


def get_db():
    if "db" not in g:
        g.db = connect_db()
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.before_request
def prepare_csrf_token():
    session.setdefault("csrf_token", secrets.token_urlsafe(32))


@app.context_processor
def inject_csrf_token():
    return {"csrf_token": session.get("csrf_token", "")}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def check_csrf():
    supplied = request.form.get("csrf_token", "")
    expected = session.get("csrf_token", "")
    if not expected or not secrets.compare_digest(supplied, expected):
        abort(400, description="The form expired. Please reload the page and try again.")


BASE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#f6efe5">
  <title>{{ title }} · Zaarah's Little Progress Space</title>
  <style>
    :root {
      color-scheme: light;
      --cream: #f7f1e8;
      --paper: #fffaf2;
      --paper-deep: #efe3d2;
      --coffee: #735744;
      --chocolate: #493529;
      --rose: #d7a89d;
      --peach: #f0d7c3;
      --sage: #dce8d8;
      --sage-ink: #50694f;
      --ink: #493d34;
      --muted: #88796c;
      --line: #e7d8c6;
      --shadow: 0 12px 30px rgba(83, 61, 43, .09);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      color: var(--ink);
      background: var(--cream);
      font: 16px/1.6 "Segoe UI", Arial, sans-serif;
    }
    a { color: inherit; }
    button, input, textarea { font: inherit; }
    .site-header {
      position: relative; z-index: 2;
      display: flex; align-items: center; justify-content: space-between;
      gap: 18px; padding: 14px clamp(18px, 5vw, 68px);
      background: rgba(255, 250, 242, .93);
      border-bottom: 1px solid var(--line);
    }
    .brand {
      color: var(--chocolate); text-decoration: none; font-weight: 700;
      letter-spacing: .02em; white-space: nowrap;
    }
    .nav { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
    .nav a, .nav button {
      display: inline-block; padding: 8px 13px; border: 0; border-radius: 999px;
      background: transparent; color: var(--coffee); text-decoration: none;
      font-size: .9rem; font-weight: 700; cursor: pointer;
    }
    .nav a:hover, .nav a.active { background: var(--paper-deep); }
    .nav form { margin: 0; }
    .nav button:hover { background: #f2e7dc; }
    .page { width: min(1120px, calc(100% - 36px)); margin: 38px auto 70px; }
    .narrow { width: min(760px, calc(100% - 36px)); }
    .hero { text-align: center; margin: 10px auto 28px; }
    h1, h2, h3, .script {
      color: var(--chocolate); font-family: "Segoe Print", "Bradley Hand",
      "Comic Sans MS", Georgia, cursive;
      font-weight: 600; line-height: 1.25;
    }
    h1 { margin: 0 0 10px; font-size: clamp(2rem, 5vw, 3.2rem); }
    h2 { font-size: 1.7rem; }
    .hero p { margin: 0; color: var(--muted); }
    .eyebrow {
      color: var(--coffee); text-transform: uppercase; letter-spacing: .18em;
      font-size: .76rem; font-weight: 700;
    }
    .paper, .summary-card, .month-card {
      background: rgba(255, 250, 242, .94);
      border: 1px solid rgba(231, 216, 198, .9);
      border-radius: 20px; box-shadow: var(--shadow);
    }
    .paper { padding: clamp(20px, 4vw, 34px); }
    .flash-list { display: grid; gap: 8px; margin: 0 auto 18px; }
    .flash { padding: 10px 15px; border-radius: 12px; background: #f3e5d7; color: var(--coffee); }
    .flash.success { background: var(--sage); color: var(--sage-ink); }
    .flash.error { background: #f4dfdc; color: #804b43; }
    .button {
      display: inline-block; border: 0; border-radius: 999px; padding: 11px 20px;
      background: var(--coffee); color: white; text-decoration: none;
      font-weight: 700; cursor: pointer; transition: background .15s ease;
    }
    .button:hover { background: var(--chocolate); }
    .button.secondary { background: var(--paper-deep); color: var(--chocolate); }
    .button.secondary:hover { background: #e8d7c4; }
    .button.small { padding: 8px 15px; font-size: .9rem; }
    .field { display: grid; gap: 7px; margin: 15px 0; }
    .field label, .section-label { color: var(--coffee); font-weight: 700; }
    input[type="text"], input[type="password"], input[type="date"], textarea {
      width: 100%; padding: 12px 14px; border: 1px solid var(--line);
      border-radius: 12px; background: rgba(255,255,255,.75); color: var(--ink);
    }
    textarea { min-height: 92px; resize: vertical; }
    input:focus, textarea:focus { outline: 2px solid #c9a58b; outline-offset: 1px; }
    .login-wrap { min-height: 100vh; display: grid; place-items: center; padding: 24px; }
    .login-card { width: min(440px, 100%); padding: 38px; text-align: center; }
    .login-card .heart { color: var(--rose); font-size: 1.5rem; }
    .login-card h1 { font-size: 2rem; }
    .login-card .field { text-align: left; }
    .summary-grid {
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 13px; margin: 25px 0 17px;
    }
    .summary-card { padding: 18px; text-align: center; }
    .summary-card strong { display: block; color: var(--chocolate); font-size: 1.55rem; }
    .summary-card span { color: var(--muted); font-size: .9rem; }
    .progress-track { height: 11px; overflow: hidden; border-radius: 99px; background: #e9dfd3; }
    .progress-fill { height: 100%; border-radius: inherit; background: #8ca388; }
    .start-date { display: flex; align-items: end; gap: 12px; margin: 20px 0 25px; }
    .start-date .field { flex: 1; margin: 0; }
    .day-list { display: grid; gap: 14px; }
    details.day-card { overflow: hidden; }
    .day-card summary {
      display: flex; align-items: center; justify-content: space-between; gap: 14px;
      padding: 17px 20px; cursor: pointer; list-style: none;
    }
    .day-card summary::-webkit-details-marker { display: none; }
    .day-heading { display: flex; align-items: center; gap: 12px; }
    .day-number {
      display: grid; place-items: center; flex: 0 0 44px; height: 44px;
      border-radius: 50%; background: var(--peach); color: var(--chocolate); font-weight: 700;
    }
    .day-card.done .day-number { background: var(--sage); color: var(--sage-ink); }
    .day-meta { color: var(--muted); font-size: .88rem; text-align: right; }
    .day-body { border-top: 1px solid var(--line); padding: 20px; }
    .habit-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 18px; }
    .habit {
      display: flex; align-items: flex-start; gap: 10px; padding: 9px 10px;
      border-radius: 11px; background: rgba(247, 241, 232, .7);
    }
    .habit:has(input:checked) { background: var(--sage); color: var(--sage-ink); }
    input[type="checkbox"] { width: 18px; height: 18px; flex: 0 0 auto; margin: 3px 0 0; accent-color: #708b6b; }
    .notes-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 20px 0; }
    .notes-grid .field { margin: 0; }
    .challenge-save { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
    .calendar-progress { display: flex; justify-content: space-between; gap: 12px; align-items: baseline; margin: 25px 0 9px; }
    .calendar-progress strong { font-size: 1.2rem; color: var(--chocolate); }
    .calendar-backdrop {
      position: relative; isolation: isolate; padding: 1px 0 34px;
      background-color: var(--cream);
      {% if has_vision %}
      background-image: url("{{ url_for('vision_board_image') }}");
      background-size: 100% auto; background-position: center top; background-repeat: no-repeat;
      {% endif %}
    }
    .calendar-backdrop::before {
      content: ""; position: absolute; z-index: -1; inset: 0;
      background: rgba(247, 241, 232, .48); pointer-events: none;
    }
    .calendar-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }
    .month-card { padding: 17px 13px 15px; background: rgba(255,250,242,.89); }
    .month-card h2 { margin: 0 0 12px; text-align: center; font-size: 1.4rem; }
    .month-weekdays, .month-days { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; }
    .weekday { text-align: center; color: var(--muted); font-size: .68rem; font-weight: 700; padding: 4px 0; }
    .date-cell { min-width: 0; aspect-ratio: 1; }
    .date-cell.empty { pointer-events: none; }
    .date-link {
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      width: 100%; height: 100%; border-radius: 11px; text-decoration: none;
      color: var(--ink); background: rgba(255,255,255,.5); font-size: .85rem;
    }
    .date-link:hover { background: var(--peach); }
    .date-link.complete { background: var(--sage); color: var(--sage-ink); font-weight: 700; }
    .checkmark { min-height: 13px; font-size: .68rem; line-height: 1; }
    .journal-header { display: flex; align-items: center; justify-content: space-between; gap: 15px; flex-wrap: wrap; }
    .journal-header h1 { font-size: clamp(1.7rem, 4vw, 2.5rem); }
    .journal-form { margin-top: 22px; }
    .completed-toggle { display: flex; align-items: center; gap: 10px; padding: 14px; border-radius: 13px; background: var(--sage); color: var(--sage-ink); font-weight: 700; }
    .daily-photo { display: block; width: min(100%, 560px); max-height: 620px; margin: 18px auto; border: 1px solid var(--line); border-radius: 16px; object-fit: contain; background: var(--paper-deep); }
    .journal-form .field { margin: 20px 0; }
    .vision-upload { margin: 18px 0 23px; padding: 16px 18px; background: rgba(255,250,242,.88); border: 1px dashed #cdb8a2; border-radius: 15px; }
    .vision-upload form { display: flex; align-items: end; flex-wrap: wrap; gap: 10px; margin-top: 9px; }
    .vision-upload .field { flex: 1; min-width: 210px; margin: 0; }
    .muted { color: var(--muted); font-size: .9rem; }
    .footer-note { margin: 30px 0 0; text-align: center; color: var(--muted); font-size: .85rem; }
    @media (max-width: 850px) {
      .calendar-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .notes-grid { grid-template-columns: 1fr; }
      .habit-list { grid-template-columns: 1fr; }
    }
    @media (max-width: 560px) {
      .site-header { align-items: flex-start; flex-direction: column; padding: 13px 18px; gap: 8px; }
      .nav { gap: 2px; }
      .nav a, .nav button { padding: 7px 9px; font-size: .78rem; }
      .page { margin-top: 25px; }
      .summary-grid { gap: 7px; }
      .summary-card { padding: 12px 6px; }
      .summary-card strong { font-size: 1.2rem; }
      .summary-card span { font-size: .75rem; }
      .start-date { align-items: stretch; flex-direction: column; }
      .day-card summary { padding: 13px; }
      .day-body { padding: 14px; }
      .calendar-grid { grid-template-columns: 1fr; }
      .month-card { padding: 17px; }
      .date-link { font-size: .95rem; }
      .login-card { padding: 28px 22px; }
    }
  </style>
</head>
<body>
{% if logged_in %}
  <header class="site-header">
    <a class="brand" href="{{ url_for('challenge') }}">Zaarah's Little Progress Space ♡</a>
    <nav class="nav" aria-label="Main navigation">
      <a href="{{ url_for('challenge') }}" class="{{ 'active' if active == 'challenge' else '' }}">21 DAYS CHALLENGE</a>
      <a href="{{ url_for('calendar_page') }}" class="{{ 'active' if active == 'calendar' else '' }}">2027 — 365 DAYS CALENDAR</a>
      <form method="post" action="{{ url_for('logout') }}">
        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
        <button type="submit">Log out</button>
      </form>
    </nav>
  </header>
{% endif %}
{% with messages = get_flashed_messages(with_categories=true) %}
  {% if messages %}
    <div class="page flash-list" role="status">
      {% for category, message in messages %}<div class="flash {{ category }}">{{ message }}</div>{% endfor %}
    </div>
  {% endif %}
{% endwith %}
{{ content|safe }}
</body>
</html>
"""

LOGIN_CONTENT = """
<main class="login-wrap">
  <section class="paper login-card">
    <div class="heart">♡</div>
    <p class="eyebrow">a little space just for you</p>
    <h1>Zaarah's Little<br>Progress Space</h1>
    <p class="muted">Come in gently. Your next chapter is waiting.</p>
    <form method="post" action="{{ url_for('login') }}">
      <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
      <div class="field"><label for="username">Username</label><input id="username" name="username" type="text" autocomplete="username" required></div>
      <div class="field"><label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" required></div>
      <button class="button" type="submit">Enter my space ♡</button>
    </form>
  </section>
</main>
"""

CHALLENGE_CONTENT = """
<main class="page">
  <section class="hero">
    <p class="eyebrow">small promises, kept daily</p>
    <h1>21 Days to Become a Better Version of Myself ♡</h1>
    <p>No excuses. No giving up. Just 21 days of consistency.</p>
  </section>
  <section aria-label="Challenge summary">
    <div class="summary-grid">
      <div class="summary-card"><strong>{{ days_done }} / 21</strong><span>Days completed</span></div>
      <div class="summary-card"><strong>{{ habits_done }} / {{ total_habits }}</strong><span>Habits completed</span></div>
      <div class="summary-card"><strong>{{ overall }}%</strong><span>Overall progress</span></div>
    </div>
    <div class="progress-track" aria-label="Overall progress {{ overall }} percent"><div class="progress-fill" style="width: {{ overall }}%"></div></div>
  </section>
  <form class="start-date" method="post" action="{{ url_for('save_start_date') }}">
    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
    <div class="field"><label for="start_date">Challenge start date</label><input id="start_date" type="date" name="start_date" value="{{ start_date }}" required></div>
    <button class="button secondary" type="submit">Update start date</button>
  </form>
  <section class="day-list" aria-label="21 daily checklists">
    {% for day in days %}
    <details id="day-{{ day.day }}" class="paper day-card {{ 'done' if day.completed else '' }}" {% if day.day == 1 %}open{% endif %}>
      <summary>
        <span class="day-heading"><span class="day-number">{{ day.day }}</span><span><strong>Day {{ day.day }}</strong><br><span class="muted">{{ day.date_label }}</span></span></span>
        <span class="day-meta">{{ day.checked }} / {{ habit_count }} habits · {{ day.percent }}%{% if day.completed %} ♡{% endif %}</span>
      </summary>
      <div class="day-body">
        <form method="post" action="{{ url_for('save_challenge_day', day_number=day.day) }}">
          <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
          <div class="habit-list">
            {% for habit in habits %}
            <label class="habit"><input type="checkbox" name="habit_{{ loop.index0 }}" {% if day.habits[loop.index0] %}checked{% endif %}><span>{{ loop.index }}. {{ habit }}</span></label>
            {% endfor %}
          </div>
          <div class="notes-grid">
            <div class="field"><label for="day-notes-{{ day.day }}">How was my day?</label><textarea id="day-notes-{{ day.day }}" name="day_notes">{{ day.day_notes }}</textarea></div>
            <div class="field"><label for="accomplishments-{{ day.day }}">What did I accomplish today?</label><textarea id="accomplishments-{{ day.day }}" name="accomplishments">{{ day.accomplishments }}</textarea></div>
            <div class="field"><label for="improvements-{{ day.day }}">What can I improve tomorrow?</label><textarea id="improvements-{{ day.day }}" name="improvements">{{ day.improvements }}</textarea></div>
          </div>
          <div class="challenge-save"><button class="button small" type="submit">Save Day {{ day.day }} ♡</button><span class="muted">Progress saves independently for each day.</span></div>
        </form>
      </div>
    </details>
    {% endfor %}
  </section>
  <p class="footer-note">Every little step counts. Keep showing up for yourself ♡</p>
</main>
"""

CALENDAR_CONTENT = """
<div class="calendar-backdrop">
  <main class="page">
    <section class="hero">
      <p class="eyebrow">your year, one day at a time</p>
      <h1>365 Days of Becoming Her ♡</h1>
      <p>A year to grow, learn, heal, achieve and become stronger.</p>
    </section>
    <div class="calendar-progress"><span class="muted">A little progress adds up</span><strong>{{ completed_count }} / 365 days · {{ percent }}%</strong></div>
    <div class="progress-track" aria-label="Calendar progress {{ percent }} percent"><div class="progress-fill" style="width: {{ percent }}%"></div></div>
    <section class="vision-upload" aria-label="Vision board image">
      <strong class="script">A little inspiration for your year ♡</strong>
      {% if has_vision %}
        <p class="muted">Your vision board is saved privately in this journal and shown behind this calendar.</p>
      {% else %}
        <p class="muted">Add your original vision-board image here to place it softly behind the calendar. No image was included with the project files.</p>
      {% endif %}
      <form method="post" action="{{ url_for('upload_vision_board') }}" enctype="multipart/form-data">
        <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
        <div class="field"><label for="vision-image">Choose a PNG, JPEG, or WebP image (up to 8 MB)</label><input id="vision-image" type="file" name="vision_image" accept="image/png,image/jpeg,image/webp" required></div>
        <button class="button secondary small" type="submit">{{ 'Replace image' if has_vision else 'Save vision board' }}</button>
      </form>
    </section>
    <section class="calendar-grid" aria-label="2027 calendar">
      {% for month in months %}
      <article class="month-card">
        <h2>{{ month.name }}</h2>
        <div class="month-weekdays">{% for weekday in weekdays %}<span class="weekday">{{ weekday }}</span>{% endfor %}</div>
        <div class="month-days">
          {% for week in month.weeks %}
            {% for number in week %}
              {% if number %}
                {% set day_key = month.year|string + '-' + '%02d'|format(month.number) + '-' + '%02d'|format(number) %}
                <div class="date-cell"><a class="date-link {{ 'complete' if day_key in completed_dates else '' }}" href="{{ url_for('calendar_day', day_text=day_key) }}" aria-label="{{ month.name }} {{ number }}{% if day_key in completed_dates %}, completed{% endif %}"><span>{{ number }}</span><span class="checkmark">{% if day_key in completed_dates %}✓{% endif %}</span></a></div>
              {% else %}<div class="date-cell empty"></div>{% endif %}
            {% endfor %}
          {% endfor %}
        </div>
      </article>
      {% endfor %}
    </section>
    <p class="footer-note">Click any date to write a little note to your future self ♡</p>
  </main>
</div>
"""

JOURNAL_CONTENT = """
<main class="page narrow">
  <section class="paper">
    <div class="journal-header">
      <div><p class="eyebrow">your 2027 journal</p><h1>{{ full_date }}</h1></div>
      <a class="button secondary small" href="{{ url_for('calendar_page') }}">← Back to Calendar</a>
    </div>
    {% if entry and entry.photo_mime_type %}
      <img class="daily-photo" src="{{ url_for('calendar_day_photo', day_text=day_text) }}" alt="Your photo for {{ full_date }}">
    {% endif %}
    <form class="journal-form" method="post" action="{{ url_for('save_calendar_day', day_text=day_text) }}" enctype="multipart/form-data">
      <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
      <label class="completed-toggle"><input type="checkbox" name="completed" {% if entry and entry.completed %}checked{% endif %}><span>I completed this day.</span></label>
      <div class="field"><label for="daily-photo">A photo of me today ♡</label><input id="daily-photo" type="file" name="daily_photo" accept="image/png,image/jpeg,image/webp"><span class="muted">Optional · PNG, JPEG, or WebP up to 8 MB. Uploading another photo replaces this day's photo.</span></div>
      <div class="field"><label for="happened">What happened today?</label><textarea id="happened" name="happened">{{ entry.happened if entry else '' }}</textarea></div>
      <div class="field"><label for="grateful">What am I grateful for?</label><textarea id="grateful" name="grateful">{{ entry.grateful if entry else '' }}</textarea></div>
      <div class="field"><label for="learned">What did I learn?</label><textarea id="learned" name="learned">{{ entry.learned if entry else '' }}</textarea></div>
      <button class="button" type="submit">Save this day ♡</button>
    </form>
  </section>
  <p class="footer-note">You are allowed to grow at your own pace.</p>
</main>
"""


def render_page(title, content, **context):
    inner = render_template_string(content, **context)
    page_context = dict(context)
    page_context.update(
        title=title,
        content=inner,
        logged_in=bool(session.get("logged_in")),
        active=context.get("active", ""),
        has_vision=context.get("has_vision", False),
    )
    return render_template_string(BASE, **page_context)


@app.route("/", methods=["GET"])
def home():
    if session.get("logged_in"):
        return redirect(url_for("challenge"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("logged_in"):
        return redirect(url_for("challenge"))
    if request.method == "POST":
        check_csrf()
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if secrets.compare_digest(username, login_username) and secrets.compare_digest(password, login_password):
            session.clear()
            session["logged_in"] = True
            session["csrf_token"] = secrets.token_urlsafe(32)
            return redirect(url_for("challenge"))
        flash("That username or password doesn't look right. Please try again.", "error")
    return render_page("Login", LOGIN_CONTENT)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    check_csrf()
    session.clear()
    return redirect(url_for("login"))


@app.route("/challenge")
@login_required
def challenge():
    db = get_db()
    start_date = db.execute(
        "SELECT value FROM settings WHERE key = 'challenge_start'"
    ).fetchone()["value"]
    start = date.fromisoformat(start_date)
    saved = {
        row["day_number"]: row
        for row in db.execute("SELECT * FROM challenge_days").fetchall()
    }
    days = []
    habits_done = 0
    days_done = 0
    for day_number in range(1, 22):
        row = saved.get(day_number)
        try:
            checked_habits = json.loads(row["habits"]) if row else [False] * len(HABITS)
        except (TypeError, json.JSONDecodeError):
            checked_habits = [False] * len(HABITS)
        checked_habits = [
            bool(checked_habits[index]) if index < len(checked_habits) else False
            for index in range(len(HABITS))
        ]
        checked_count = sum(checked_habits)
        habits_done += checked_count
        complete = checked_count == len(HABITS)
        days_done += int(complete)
        current_date = start + timedelta(days=day_number - 1)
        days.append(
            {
                "day": day_number,
                "date_label": current_date.strftime("%b %d, %Y").replace(" 0", " "),
                "habits": checked_habits,
                "checked": checked_count,
                "percent": round(checked_count / len(HABITS) * 100),
                "completed": complete,
                "day_notes": row["day_notes"] if row else "",
                "accomplishments": row["accomplishments"] if row else "",
                "improvements": row["improvements"] if row else "",
            }
        )
    total_habits = len(HABITS) * 21
    return render_page(
        "21 Days Challenge",
        CHALLENGE_CONTENT,
        active="challenge",
        habits=HABITS,
        habit_count=len(HABITS),
        days=days,
        days_done=days_done,
        habits_done=habits_done,
        total_habits=total_habits,
        overall=round(habits_done / total_habits * 100, 1),
        start_date=start_date,
    )


@app.route("/challenge/start-date", methods=["POST"])
@login_required
def save_start_date():
    check_csrf()
    raw_date = request.form.get("start_date", "")
    try:
        date.fromisoformat(raw_date)
    except ValueError:
        flash("Please choose a valid challenge start date.", "error")
        return redirect(url_for("challenge"))
    with get_db() as db:
        db.execute(
            "UPDATE settings SET value = ? WHERE key = 'challenge_start'", (raw_date,)
        )
    flash("Your challenge start date has been updated.", "success")
    return redirect(url_for("challenge"))


@app.route("/challenge/day/<int:day_number>", methods=["POST"])
@login_required
def save_challenge_day(day_number):
    if not 1 <= day_number <= 21:
        abort(404)
    check_csrf()
    habits = [request.form.get(f"habit_{index}") == "on" for index in range(len(HABITS))]
    values = (
        json.dumps(habits),
        request.form.get("day_notes", ""),
        request.form.get("accomplishments", ""),
        request.form.get("improvements", ""),
        day_number,
    )
    with get_db() as db:
        db.execute(
            """INSERT INTO challenge_days
               (habits, day_notes, accomplishments, improvements, day_number)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(day_number) DO UPDATE SET
                 habits = excluded.habits,
                 day_notes = excluded.day_notes,
                 accomplishments = excluded.accomplishments,
                 improvements = excluded.improvements""",
            values,
        )
    flash(f"Day {day_number} progress saved. Proud of you ♡", "success")
    return redirect(url_for("challenge") + f"#day-{day_number}")


@app.route("/calendar")
@login_required
def calendar_page():
    db = get_db()
    completed_dates = {
        row["day"]
        for row in db.execute("SELECT day FROM calendar_days WHERE completed = 1").fetchall()
    }
    months = []
    for month_number in range(1, 13):
        months.append(
            {
                "number": month_number,
                "year": 2027,
                "name": calendar.month_name[month_number],
                "weeks": calendar.Calendar(firstweekday=calendar.SUNDAY).monthdayscalendar(
                    2027, month_number
                ),
            }
        )
    has_vision = db.execute("SELECT 1 FROM vision_board WHERE id = 1").fetchone() is not None
    completed_count = len(completed_dates)
    return render_page(
        "2027 Calendar",
        CALENDAR_CONTENT,
        active="calendar",
        months=months,
        weekdays=["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        completed_dates=completed_dates,
        completed_count=completed_count,
        percent=round(completed_count / 365 * 100, 1),
        has_vision=has_vision,
    )


def parse_calendar_date(day_text):
    try:
        parsed = date.fromisoformat(day_text)
    except (TypeError, ValueError):
        abort(404)
    if parsed.year != 2027 or parsed.isoformat() != day_text:
        abort(404)
    return parsed


@app.route("/calendar/<day_text>")
@login_required
def calendar_day(day_text):
    selected_date = parse_calendar_date(day_text)
    entry = get_db().execute(
        "SELECT * FROM calendar_days WHERE day = ?", (day_text,)
    ).fetchone()
    full_date = (
        f"{selected_date.strftime('%A, %B')} {selected_date.day}, {selected_date.year}"
    )
    return render_page(
        "Daily Journal",
        JOURNAL_CONTENT,
        active="calendar",
        day_text=day_text,
        full_date=full_date,
        entry=entry,
    )


@app.route("/calendar/<day_text>/save", methods=["POST"])
@login_required
def save_calendar_day(day_text):
    parse_calendar_date(day_text)
    check_csrf()
    try:
        uploaded_photo = read_uploaded_image(request.files.get("daily_photo"), "photo")
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("calendar_day", day_text=day_text))
    completed = int(request.form.get("completed") == "on")
    values = (
        completed,
        request.form.get("happened", ""),
        request.form.get("grateful", ""),
        request.form.get("learned", ""),
        sqlite3.Binary(uploaded_photo[0]) if uploaded_photo else None,
        uploaded_photo[1] if uploaded_photo else None,
        day_text,
    )
    with get_db() as db:
        db.execute(
            """INSERT INTO calendar_days
               (completed, happened, grateful, learned, photo, photo_mime_type, day)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(day) DO UPDATE SET
                 completed = excluded.completed,
                 happened = excluded.happened,
                 grateful = excluded.grateful,
                 learned = excluded.learned,
                 photo = COALESCE(excluded.photo, calendar_days.photo),
                 photo_mime_type = COALESCE(excluded.photo_mime_type, calendar_days.photo_mime_type)""",
            values,
        )
    flash("Your day is tucked safely into your journal ♡", "success")
    return redirect(url_for("calendar_day", day_text=day_text))


@app.route("/vision-board/upload", methods=["POST"])
@login_required
def upload_vision_board():
    check_csrf()
    image = request.files.get("vision_image")
    if image is None or not image.filename:
        flash("Choose an image before saving your vision board.", "error")
        return redirect(url_for("calendar_page"))
    data = image.stream.read(8 * 1024 * 1024 + 1)
    signatures = [
        (b"\x89PNG\r\n\x1a\n", "image/png"),
        (b"\xff\xd8\xff", "image/jpeg"),
    ]
    mime_type = next((mime for signature, mime in signatures if data.startswith(signature)), None)
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        mime_type = "image/webp"
    if len(data) > 8 * 1024 * 1024 or mime_type is None:
        flash("Please choose a valid PNG, JPEG, or WebP image under 8 MB.", "error")
        return redirect(url_for("calendar_page"))
    with get_db() as db:
        db.execute(
            """INSERT INTO vision_board (id, image, mime_type) VALUES (1, ?, ?)
               ON CONFLICT(id) DO UPDATE SET image = excluded.image, mime_type = excluded.mime_type""",
            (sqlite3.Binary(data), mime_type),
        )
    flash("Your vision board is saved and now appears behind the 2027 calendar ♡", "success")
    return redirect(url_for("calendar_page"))


def read_uploaded_image(upload, field_label):
    if upload is None or not upload.filename:
        return None
    data = upload.stream.read(8 * 1024 * 1024 + 1)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime_type = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime_type = "image/jpeg"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        mime_type = "image/webp"
    else:
        mime_type = None
    if len(data) > 8 * 1024 * 1024 or mime_type is None:
        raise ValueError(f"Please choose a valid PNG, JPEG, or WebP {field_label} under 8 MB.")
    return data, mime_type


@app.route("/calendar/<day_text>/photo")
@login_required
def calendar_day_photo(day_text):
    parse_calendar_date(day_text)
    row = get_db().execute(
        "SELECT photo, photo_mime_type FROM calendar_days WHERE day = ?", (day_text,)
    ).fetchone()
    if row is None or row["photo"] is None or row["photo_mime_type"] is None:
        abort(404)
    response = send_file(
        io.BytesIO(row["photo"]),
        mimetype=row["photo_mime_type"],
        download_name="daily-photo",
        conditional=False,
        max_age=0,
    )
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.route("/vision-board")
@login_required
def vision_board_image():
    row = get_db().execute(
        "SELECT image, mime_type FROM vision_board WHERE id = 1"
    ).fetchone()
    if row is None:
        abort(404)
    response = send_file(
        io.BytesIO(row["image"]),
        mimetype=row["mime_type"],
        download_name="vision-board",
        conditional=False,
        max_age=0,
    )
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


if __name__ == "__main__":
    app.run(debug=False)
