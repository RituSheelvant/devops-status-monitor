import os
import time
import sqlite3
import logging
from datetime import datetime, timezone
from flask import Flask, request, jsonify, render_template_string, redirect, url_for

app = Flask(__name__)
START_TIME = time.time()
METRICS = {"requests_total": 0, "errors_total": 0}
DB_PATH = os.environ.get("DB_PATH", "data/services.db")

os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler("logs/app.log"),
        logging.StreamHandler()
    ]
)

def get_db():
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL,
                latency_ms INTEGER NOT NULL
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM services").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO services (name, status, latency_ms) VALUES (?, ?, ?)",
                [
                    ("Authentication API", "Operational", 42),
                    ("Student Portal DB", "Operational", 18),
                    ("Notification Worker", "Degraded", 310),
                ]
            )
        conn.commit()

def fetch_services():
    init_db()
    with get_db() as conn:
        rows = conn.execute("SELECT id, name, status, latency_ms FROM services ORDER BY id").fetchall()
        return [dict(r) for r in rows]

DASHBOARD_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Cloud Service Status Monitor</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; display: flex; justify-content: center; padding: 3rem 1rem; }
    .box { background: #1e293b; padding: 2rem; border-radius: 12px; width: 100%; max-width: 620px; box-shadow: 0 10px 25px rgba(0,0,0,0.3); }
    h2 { margin-top: 0; }
    table { width: 100%; border-collapse: collapse; margin: 1.2rem 0; }
    th, td { text-align: left; padding: 0.65rem; border-bottom: 1px solid #334155; }
    .ok { color: #4ade80; font-weight: 600; }
    .warn { color: #facc15; font-weight: 600; }
    .down { color: #f87171; font-weight: 600; }
    form { display: flex; gap: 0.5rem; margin-top: 1rem; }
    input, select { padding: 0.55rem; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #fff; }
    button { padding: 0.55rem 1rem; background: #3b82f6; color: #fff; border: none; border-radius: 6px; font-weight: 600; cursor: pointer; }
    .links { font-size: 0.85rem; color: #94a3b8; margin-top: 1rem; }
    a { color: #60a5fa; }
  </style>
</head>
<body>
  <div class="box">
    <h2>Cloud Service Status & Incident Monitor</h2>
    <table>
      <tr><th>Service</th><th>Status</th><th>Latency</th></tr>
      {% for s in services %}
      <tr>
        <td>{{ s.name }}</td>
        <td class="{{ 'ok' if s.status == 'Operational' else ('warn' if s.status == 'Degraded' else 'down') }}">{{ s.status }}</td>
        <td>{{ s.latency_ms }} ms</td>
      </tr>
      {% endfor %}
    </table>
    <form method="post" action="/services">
      <input name="name" placeholder="New microservice name" required>
      <select name="status">
        <option value="Operational">Operational</option>
        <option value="Degraded">Degraded</option>
        <option value="Outage">Outage</option>
      </select>
      <button type="submit">Register</button>
    </form>
    <div class="links">
      Endpoints: <a href="/health">/health</a> | <a href="/metrics">/metrics</a> | <a href="/api/services">/api/services</a>
    </div>
  </div>
</body>
</html>
"""

@app.before_request
def track_request():
    METRICS["requests_total"] += 1

@app.route("/")
def index():
    logging.info("Dashboard viewed from %s", request.remote_addr)
    return render_template_string(DASHBOARD_HTML, services=fetch_services())

@app.route("/api/services", methods=["GET"])
def get_services():
    services = fetch_services()
    return jsonify({"count": len(services), "services": services}), 200

@app.route("/services", methods=["GET", "POST"])
def add_service():
    if request.method == "GET":
        return redirect(url_for("index"))
    init_db()
    data = request.get_json(silent=True) or request.form
    name = (data.get("name") or "").strip()
    status = (data.get("status") or "Operational").strip()
    if not name:
        METRICS["errors_total"] += 1
        logging.warning("Rejected empty service registration")
        return jsonify({"error": "Service name is required"}), 400
    with get_db() as conn:
        existing = conn.execute("SELECT id FROM services WHERE LOWER(name) = LOWER(?)", (name,)).fetchone()
        if existing:
            conn.execute("UPDATE services SET status = ?, latency_ms = 25 WHERE id = ?", (status, existing["id"]))
            row_id = existing["id"]
        else:
            cur = conn.execute(
                "INSERT INTO services (name, status, latency_ms) VALUES (?, ?, ?)",
                (name, status, 25)
            )
            row_id = cur.lastrowid
        conn.commit()
        entry = {"id": row_id, "name": name, "status": status, "latency_ms": 25}
    logging.info("Upserted service '%s' with status '%s'", name, status)
    if request.is_json:
        return jsonify(entry), 201
    return redirect(url_for("index"))

@app.route("/health")
def health():
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": round(time.time() - START_TIME, 2)
    }), 200

@app.route("/metrics")
def metrics():
    return jsonify({
        "uptime_seconds": round(time.time() - START_TIME, 2),
        "requests_total": METRICS["requests_total"],
        "errors_total": METRICS["errors_total"],
        "monitored_services": len(fetch_services())
    }), 200

init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)  # nosec B104
