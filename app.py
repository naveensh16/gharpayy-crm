"""
Gharpayy CRM MVP - Lead Management System
Flask Backend Application
"""

from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
import sqlite3
import os
from datetime import datetime, timedelta
import json

app = Flask(__name__)
app.secret_key = "gharpayy_crm_secret_2026"
app.jinja_env.filters['enumerate'] = enumerate

DB_PATH = os.path.join(os.path.dirname(__file__), "gharpayy_crm.db")

PIPELINE_STAGES = [
    "New Lead",
    "Contacted",
    "Requirement Collected",
    "Property Suggested",
    "Visit Scheduled",
    "Visit Completed",
    "Booked",
    "Lost",
]

LEAD_SOURCES = [
    "WhatsApp",
    "Website Form",
    "Social Media",
    "Phone Call",
    "Tally Form",
    "Google Form",
    "Referral",
    "Other",
]

# ─────────────────────────────────────────────
# DATABASE SETUP
# ─────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            round_robin_index INTEGER DEFAULT 0
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            source TEXT NOT NULL,
            status TEXT DEFAULT 'New Lead',
            assigned_agent_id INTEGER,
            budget TEXT,
            locality_preference TEXT,
            room_type TEXT,
            notes TEXT,
            last_activity_at TEXT DEFAULT (datetime('now', 'localtime')),
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (assigned_agent_id) REFERENCES agents(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            agent_id INTEGER,
            property_name TEXT NOT NULL,
            property_address TEXT,
            scheduled_at TEXT NOT NULL,
            outcome TEXT DEFAULT 'Pending',
            outcome_notes TEXT,
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (lead_id) REFERENCES leads(id),
            FOREIGN KEY (agent_id) REFERENCES agents(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            agent_id INTEGER,
            action TEXT NOT NULL,
            description TEXT,
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (lead_id) REFERENCES leads(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS follow_ups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            remind_at TEXT NOT NULL,
            note TEXT,
            is_done INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (lead_id) REFERENCES leads(id)
        )
    """)

    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
# HELPER FUNCTIONS
# ─────────────────────────────────────────────

def assign_agent_round_robin():
    """Assign next available agent using round-robin."""
    conn = get_db()
    agents = conn.execute(
        "SELECT * FROM agents WHERE is_active = 1 ORDER BY id"
    ).fetchall()

    if not agents:
        conn.close()
        return None

    # Count leads per active agent, pick the one with fewest
    agent_loads = []
    for a in agents:
        count = conn.execute(
            "SELECT COUNT(*) as c FROM leads WHERE assigned_agent_id = ? AND status NOT IN ('Booked','Lost')",
            (a["id"],),
        ).fetchone()["c"]
        agent_loads.append((a["id"], count))

    conn.close()
    # Pick agent with minimum active leads
    agent_loads.sort(key=lambda x: x[1])
    return agent_loads[0][0]


def log_activity(lead_id, action, description, agent_id=None):
    conn = get_db()
    conn.execute(
        "INSERT INTO activities (lead_id, agent_id, action, description) VALUES (?,?,?,?)",
        (lead_id, agent_id, action, description),
    )
    conn.execute(
        "UPDATE leads SET last_activity_at = datetime('now','localtime'), updated_at = datetime('now','localtime') WHERE id = ?",
        (lead_id,),
    )
    conn.commit()
    conn.close()


def get_due_follow_ups():
    conn = get_db()
    rows = conn.execute("""
        SELECT f.*, l.name as lead_name, l.phone as lead_phone, a.name as agent_name
        FROM follow_ups f
        JOIN leads l ON f.lead_id = l.id
        LEFT JOIN agents a ON l.assigned_agent_id = a.id
        WHERE f.is_done = 0 AND f.remind_at <= datetime('now','localtime')
        ORDER BY f.remind_at ASC
    """).fetchall()
    conn.close()
    return rows


def auto_schedule_followup(lead_id, hours=24):
    """Auto-schedule a Day-1 follow-up reminder."""
    remind_at = (datetime.now() + timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    conn.execute(
        "INSERT INTO follow_ups (lead_id, remind_at, note) VALUES (?,?,?)",
        (lead_id, remind_at, "Day 1 follow-up reminder"),
    )
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
# ROUTES — PUBLIC LEAD CAPTURE FORM
# ─────────────────────────────────────────────

@app.route("/lead-form", methods=["GET", "POST"])
def lead_form():
    """Public-facing lead capture form (simulates website/WhatsApp form)."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        source = request.form.get("source", "Website Form")
        budget = request.form.get("budget", "").strip()
        locality = request.form.get("locality", "").strip()
        room_type = request.form.get("room_type", "").strip()
        notes = request.form.get("notes", "").strip()

        if not name or not phone:
            flash("Name and Phone are required.", "danger")
            return redirect(url_for("lead_form"))

        assigned_agent_id = assign_agent_round_robin()

        conn = get_db()
        cur = conn.execute(
            """INSERT INTO leads (name, phone, email, source, status, assigned_agent_id,
               budget, locality_preference, room_type, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (name, phone, email, source, "New Lead",
             assigned_agent_id, budget, locality, room_type, notes),
        )
        lead_id = cur.lastrowid
        conn.commit()
        conn.close()

        log_activity(lead_id, "Lead Created", f"Lead captured from {source}", assigned_agent_id)
        auto_schedule_followup(lead_id, hours=24)

        flash("Thank you! Your inquiry has been received. Our team will contact you shortly.", "success")
        return redirect(url_for("lead_form"))

    return render_template("lead_form.html", sources=LEAD_SOURCES)


# ─────────────────────────────────────────────
# ROUTES — DASHBOARD
# ─────────────────────────────────────────────

@app.route("/")
def dashboard():
    conn = get_db()

    total_leads = conn.execute("SELECT COUNT(*) as c FROM leads").fetchone()["c"]
    bookings = conn.execute("SELECT COUNT(*) as c FROM leads WHERE status='Booked'").fetchone()["c"]
    visits_today = conn.execute(
        "SELECT COUNT(*) as c FROM visits WHERE date(scheduled_at)=date('now','localtime')"
    ).fetchone()["c"]
    active_leads = conn.execute(
        "SELECT COUNT(*) as c FROM leads WHERE status NOT IN ('Booked','Lost')"
    ).fetchone()["c"]
    lost_leads = conn.execute("SELECT COUNT(*) as c FROM leads WHERE status='Lost'").fetchone()["c"]

    # Stage breakdown
    stage_data = {}
    for stage in PIPELINE_STAGES:
        count = conn.execute(
            "SELECT COUNT(*) as c FROM leads WHERE status=?", (stage,)
        ).fetchone()["c"]
        stage_data[stage] = count

    # Recent leads (last 10)
    recent_leads = conn.execute("""
        SELECT l.*, a.name as agent_name
        FROM leads l LEFT JOIN agents a ON l.assigned_agent_id = a.id
        ORDER BY l.created_at DESC LIMIT 10
    """).fetchall()

    # Agent performance
    agents_perf = conn.execute("""
        SELECT a.name, a.id,
            COUNT(l.id) as total_leads,
            SUM(CASE WHEN l.status='Booked' THEN 1 ELSE 0 END) as bookings,
            SUM(CASE WHEN l.status='Visit Scheduled' OR l.status='Visit Completed' THEN 1 ELSE 0 END) as visits
        FROM agents a
        LEFT JOIN leads l ON l.assigned_agent_id = a.id
        WHERE a.is_active = 1
        GROUP BY a.id
        ORDER BY bookings DESC
    """).fetchall()

    # Due follow-ups
    due_followups = get_due_follow_ups()

    # Source breakdown
    source_data = conn.execute("""
        SELECT source, COUNT(*) as c FROM leads GROUP BY source ORDER BY c DESC
    """).fetchall()

    # Inactive leads (no activity > 24 hours, not closed)
    inactive_leads = conn.execute("""
        SELECT l.*, a.name as agent_name
        FROM leads l LEFT JOIN agents a ON l.assigned_agent_id = a.id
        WHERE l.status NOT IN ('Booked','Lost')
        AND l.last_activity_at < datetime('now','localtime','-1 day')
        ORDER BY l.last_activity_at ASC LIMIT 10
    """).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        total_leads=total_leads,
        bookings=bookings,
        visits_today=visits_today,
        active_leads=active_leads,
        lost_leads=lost_leads,
        stage_data=stage_data,
        recent_leads=recent_leads,
        agents_perf=agents_perf,
        due_followups=due_followups,
        source_data=source_data,
        inactive_leads=inactive_leads,
        pipeline_stages=PIPELINE_STAGES,
    )


# ─────────────────────────────────────────────
# ROUTES — LEADS / PIPELINE
# ─────────────────────────────────────────────

@app.route("/leads")
def leads():
    conn = get_db()
    stage_filter = request.args.get("stage", "")
    source_filter = request.args.get("source", "")
    agent_filter = request.args.get("agent", "")
    search = request.args.get("q", "").strip()

    query = """
        SELECT l.*, a.name as agent_name
        FROM leads l LEFT JOIN agents a ON l.assigned_agent_id = a.id
        WHERE 1=1
    """
    params = []

    if stage_filter:
        query += " AND l.status = ?"
        params.append(stage_filter)
    if source_filter:
        query += " AND l.source = ?"
        params.append(source_filter)
    if agent_filter:
        query += " AND l.assigned_agent_id = ?"
        params.append(agent_filter)
    if search:
        query += " AND (l.name LIKE ? OR l.phone LIKE ? OR l.locality_preference LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])

    query += " ORDER BY l.created_at DESC"

    all_leads = conn.execute(query, params).fetchall()
    agents = conn.execute("SELECT * FROM agents WHERE is_active=1").fetchall()
    conn.close()

    return render_template(
        "leads.html",
        leads=all_leads,
        agents=agents,
        pipeline_stages=PIPELINE_STAGES,
        sources=LEAD_SOURCES,
        stage_filter=stage_filter,
        source_filter=source_filter,
        agent_filter=agent_filter,
        search=search,
    )


@app.route("/pipeline")
def pipeline():
    conn = get_db()
    kanban = {}
    for stage in PIPELINE_STAGES:
        rows = conn.execute("""
            SELECT l.*, a.name as agent_name
            FROM leads l LEFT JOIN agents a ON l.assigned_agent_id = a.id
            WHERE l.status = ?
            ORDER BY l.created_at DESC
        """, (stage,)).fetchall()
        kanban[stage] = rows
    conn.close()
    return render_template("pipeline.html", kanban=kanban, pipeline_stages=PIPELINE_STAGES)


@app.route("/lead/<int:lead_id>")
def lead_detail(lead_id):
    conn = get_db()
    lead = conn.execute("""
        SELECT l.*, a.name as agent_name, a.phone as agent_phone
        FROM leads l LEFT JOIN agents a ON l.assigned_agent_id = a.id
        WHERE l.id = ?
    """, (lead_id,)).fetchone()

    if not lead:
        flash("Lead not found.", "danger")
        return redirect(url_for("leads"))

    activities = conn.execute("""
        SELECT act.*, ag.name as agent_name
        FROM activities act LEFT JOIN agents ag ON act.agent_id = ag.id
        WHERE act.lead_id = ?
        ORDER BY act.created_at DESC
    """, (lead_id,)).fetchall()

    visits = conn.execute("""
        SELECT v.*, a.name as agent_name
        FROM visits v LEFT JOIN agents a ON v.agent_id = a.id
        WHERE v.lead_id = ?
        ORDER BY v.scheduled_at DESC
    """, (lead_id,)).fetchall()

    followups = conn.execute(
        "SELECT * FROM follow_ups WHERE lead_id=? ORDER BY remind_at ASC",
        (lead_id,),
    ).fetchall()

    agents = conn.execute("SELECT * FROM agents WHERE is_active=1").fetchall()
    conn.close()

    return render_template(
        "lead_detail.html",
        lead=lead,
        activities=activities,
        visits=visits,
        followups=followups,
        agents=agents,
        pipeline_stages=PIPELINE_STAGES,
    )


@app.route("/lead/<int:lead_id>/update-status", methods=["POST"])
def update_lead_status(lead_id):
    new_status = request.form.get("status")
    if new_status not in PIPELINE_STAGES:
        flash("Invalid status.", "danger")
        return redirect(url_for("lead_detail", lead_id=lead_id))

    conn = get_db()
    old = conn.execute("SELECT status, assigned_agent_id FROM leads WHERE id=?", (lead_id,)).fetchone()
    conn.execute(
        "UPDATE leads SET status=?, updated_at=datetime('now','localtime'), last_activity_at=datetime('now','localtime') WHERE id=?",
        (new_status, lead_id),
    )
    conn.commit()
    conn.close()

    log_activity(
        lead_id, "Status Changed",
        f"Stage moved from '{old['status']}' → '{new_status}'",
        old["assigned_agent_id"],
    )

    # Auto-schedule follow-up when newly contacted
    if new_status == "Contacted" and old["status"] == "New Lead":
        auto_schedule_followup(lead_id, hours=24)

    flash(f"Lead status updated to: {new_status}", "success")
    return redirect(url_for("lead_detail", lead_id=lead_id))


@app.route("/lead/<int:lead_id>/reassign", methods=["POST"])
def reassign_lead(lead_id):
    new_agent_id = request.form.get("agent_id")
    conn = get_db()
    old_agent = conn.execute(
        "SELECT assigned_agent_id FROM leads WHERE id=?", (lead_id,)
    ).fetchone()["assigned_agent_id"]
    conn.execute(
        "UPDATE leads SET assigned_agent_id=?, updated_at=datetime('now','localtime') WHERE id=?",
        (new_agent_id, lead_id),
    )
    conn.commit()

    old_name = conn.execute("SELECT name FROM agents WHERE id=?", (old_agent,)).fetchone()
    new_name = conn.execute("SELECT name FROM agents WHERE id=?", (new_agent_id,)).fetchone()
    conn.close()

    old_n = old_name["name"] if old_name else "Unassigned"
    new_n = new_name["name"] if new_name else "Unknown"
    log_activity(lead_id, "Reassigned", f"Agent changed from '{old_n}' → '{new_n}'", new_agent_id)

    flash("Lead reassigned successfully.", "success")
    return redirect(url_for("lead_detail", lead_id=lead_id))


@app.route("/lead/<int:lead_id>/add-note", methods=["POST"])
def add_note(lead_id):
    note = request.form.get("note", "").strip()
    agent_id = request.form.get("agent_id")
    if note:
        log_activity(lead_id, "Note Added", note, agent_id or None)
        flash("Note added.", "success")
    return redirect(url_for("lead_detail", lead_id=lead_id))


@app.route("/lead/<int:lead_id>/add-followup", methods=["POST"])
def add_followup(lead_id):
    remind_at = request.form.get("remind_at")
    note = request.form.get("note", "").strip()
    conn = get_db()
    conn.execute(
        "INSERT INTO follow_ups (lead_id, remind_at, note) VALUES (?,?,?)",
        (lead_id, remind_at, note),
    )
    conn.commit()
    conn.close()
    log_activity(lead_id, "Follow-up Scheduled", f"Reminder set for {remind_at}")
    flash("Follow-up reminder scheduled.", "success")
    return redirect(url_for("lead_detail", lead_id=lead_id))


@app.route("/followup/<int:followup_id>/done", methods=["POST"])
def mark_followup_done(followup_id):
    conn = get_db()
    fu = conn.execute("SELECT * FROM follow_ups WHERE id=?", (followup_id,)).fetchone()
    conn.execute("UPDATE follow_ups SET is_done=1 WHERE id=?", (followup_id,))
    conn.commit()
    conn.close()
    if fu:
        log_activity(fu["lead_id"], "Follow-up Completed", "Follow-up marked as done")
    next_url = request.referrer or url_for("dashboard")
    flash("Follow-up marked as done.", "success")
    return redirect(next_url)


@app.route("/lead/add", methods=["GET", "POST"])
def add_lead_internal():
    """Internal manual lead entry (CRM agents)."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        source = request.form.get("source", "Other")
        budget = request.form.get("budget", "").strip()
        locality = request.form.get("locality", "").strip()
        room_type = request.form.get("room_type", "").strip()
        notes = request.form.get("notes", "").strip()
        agent_id = request.form.get("agent_id") or None

        if not name or not phone:
            flash("Name and Phone are required.", "danger")
            return redirect(url_for("add_lead_internal"))

        if not agent_id:
            agent_id = assign_agent_round_robin()

        conn = get_db()
        cur = conn.execute(
            """INSERT INTO leads (name, phone, email, source, status, assigned_agent_id,
               budget, locality_preference, room_type, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (name, phone, email, source, "New Lead", agent_id, budget, locality, room_type, notes),
        )
        lead_id = cur.lastrowid
        conn.commit()
        conn.close()

        log_activity(lead_id, "Lead Created", f"Manually added by agent | Source: {source}", agent_id)
        auto_schedule_followup(lead_id, hours=24)

        flash(f"Lead '{name}' added successfully.", "success")
        return redirect(url_for("lead_detail", lead_id=lead_id))

    conn = get_db()
    agents = conn.execute("SELECT * FROM agents WHERE is_active=1").fetchall()
    conn.close()
    return render_template("add_lead.html", agents=agents, sources=LEAD_SOURCES)


# ─────────────────────────────────────────────
# ROUTES — VISITS
# ─────────────────────────────────────────────

@app.route("/visits")
def visits():
    conn = get_db()
    upcoming = conn.execute("""
        SELECT v.*, l.name as lead_name, l.phone as lead_phone,
               a.name as agent_name
        FROM visits v
        JOIN leads l ON v.lead_id = l.id
        LEFT JOIN agents a ON v.agent_id = a.id
        WHERE v.outcome = 'Pending'
        ORDER BY v.scheduled_at ASC
    """).fetchall()

    completed = conn.execute("""
        SELECT v.*, l.name as lead_name, l.phone as lead_phone,
               a.name as agent_name
        FROM visits v
        JOIN leads l ON v.lead_id = l.id
        LEFT JOIN agents a ON v.agent_id = a.id
        WHERE v.outcome != 'Pending'
        ORDER BY v.scheduled_at DESC LIMIT 20
    """).fetchall()

    leads_list = conn.execute(
        "SELECT id, name, phone FROM leads WHERE status NOT IN ('Booked','Lost') ORDER BY name"
    ).fetchall()
    agents = conn.execute("SELECT * FROM agents WHERE is_active=1").fetchall()
    conn.close()

    return render_template(
        "visits.html",
        upcoming=upcoming,
        completed=completed,
        leads_list=leads_list,
        agents=agents,
    )


@app.route("/visits/add", methods=["POST"])
def add_visit():
    lead_id = request.form.get("lead_id")
    agent_id = request.form.get("agent_id") or None
    property_name = request.form.get("property_name", "").strip()
    property_address = request.form.get("property_address", "").strip()
    scheduled_at = request.form.get("scheduled_at")

    if not lead_id or not property_name or not scheduled_at:
        flash("Lead, Property, and Date/Time are required.", "danger")
        return redirect(url_for("visits"))

    conn = get_db()
    conn.execute(
        """INSERT INTO visits (lead_id, agent_id, property_name, property_address, scheduled_at)
           VALUES (?,?,?,?,?)""",
        (lead_id, agent_id, property_name, property_address, scheduled_at),
    )
    # Auto-move lead to Visit Scheduled
    conn.execute(
        "UPDATE leads SET status='Visit Scheduled', updated_at=datetime('now','localtime'), last_activity_at=datetime('now','localtime') WHERE id=?",
        (lead_id,),
    )
    conn.commit()
    conn.close()

    log_activity(
        lead_id, "Visit Scheduled",
        f"Visit at '{property_name}' on {scheduled_at}", agent_id,
    )
    flash("Visit scheduled successfully.", "success")
    return redirect(url_for("visits"))


@app.route("/visits/<int:visit_id>/outcome", methods=["POST"])
def update_visit_outcome(visit_id):
    outcome = request.form.get("outcome")
    notes = request.form.get("notes", "").strip()

    conn = get_db()
    v = conn.execute("SELECT * FROM visits WHERE id=?", (visit_id,)).fetchone()
    conn.execute(
        "UPDATE visits SET outcome=?, outcome_notes=? WHERE id=?",
        (outcome, notes, visit_id),
    )
    # Update lead status
    new_status = "Visit Completed"
    if outcome == "Booked":
        new_status = "Booked"
    elif outcome == "Not Interested":
        new_status = "Lost"

    conn.execute(
        "UPDATE leads SET status=?, updated_at=datetime('now','localtime'), last_activity_at=datetime('now','localtime') WHERE id=?",
        (new_status, v["lead_id"]),
    )
    conn.commit()
    conn.close()

    log_activity(
        v["lead_id"], "Visit Outcome",
        f"Visit outcome: {outcome}. {notes}", v["agent_id"],
    )
    flash(f"Visit outcome updated: {outcome}", "success")
    return redirect(url_for("visits"))


# ─────────────────────────────────────────────
# ROUTES — AGENTS
# ─────────────────────────────────────────────

@app.route("/agents")
def agents():
    conn = get_db()
    agents_list = conn.execute("""
        SELECT a.*,
            COUNT(l.id) as total_leads,
            SUM(CASE WHEN l.status='Booked' THEN 1 ELSE 0 END) as bookings,
            SUM(CASE WHEN l.status NOT IN ('Booked','Lost') THEN 1 ELSE 0 END) as active_leads,
            SUM(CASE WHEN l.status='Lost' THEN 1 ELSE 0 END) as lost_leads
        FROM agents a
        LEFT JOIN leads l ON l.assigned_agent_id = a.id
        GROUP BY a.id
        ORDER BY bookings DESC
    """).fetchall()
    conn.close()
    return render_template("agents.html", agents=agents_list)


@app.route("/agents/add", methods=["POST"])
def add_agent():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()

    if not name or not email:
        flash("Name and Email are required.", "danger")
        return redirect(url_for("agents"))

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO agents (name, email, phone) VALUES (?,?,?)",
            (name, email, phone),
        )
        conn.commit()
        flash(f"Agent '{name}' added.", "success")
    except sqlite3.IntegrityError:
        flash("An agent with this email already exists.", "danger")
    finally:
        conn.close()

    return redirect(url_for("agents"))


@app.route("/agents/<int:agent_id>/toggle", methods=["POST"])
def toggle_agent(agent_id):
    conn = get_db()
    current = conn.execute("SELECT is_active FROM agents WHERE id=?", (agent_id,)).fetchone()
    new_status = 0 if current["is_active"] else 1
    conn.execute("UPDATE agents SET is_active=? WHERE id=?", (new_status, agent_id))
    conn.commit()
    conn.close()
    flash("Agent status updated.", "success")
    return redirect(url_for("agents"))


# ─────────────────────────────────────────────
# API ENDPOINTS (JSON) — for pipeline drag & drop
# ─────────────────────────────────────────────

@app.route("/api/lead/<int:lead_id>/move", methods=["POST"])
def api_move_lead(lead_id):
    data = request.get_json()
    new_stage = data.get("stage")
    if new_stage not in PIPELINE_STAGES:
        return jsonify({"ok": False, "error": "Invalid stage"}), 400

    conn = get_db()
    old = conn.execute("SELECT status, assigned_agent_id FROM leads WHERE id=?", (lead_id,)).fetchone()
    conn.execute(
        "UPDATE leads SET status=?, updated_at=datetime('now','localtime'), last_activity_at=datetime('now','localtime') WHERE id=?",
        (new_stage, lead_id),
    )
    conn.commit()
    conn.close()
    log_activity(
        lead_id, "Status Changed",
        f"Pipeline: '{old['status']}' → '{new_stage}'",
        old["assigned_agent_id"],
    )
    return jsonify({"ok": True, "stage": new_stage})


@app.route("/api/stats")
def api_stats():
    conn = get_db()
    stage_data = {}
    for stage in PIPELINE_STAGES:
        count = conn.execute("SELECT COUNT(*) as c FROM leads WHERE status=?", (stage,)).fetchone()["c"]
        stage_data[stage] = count
    conn.close()
    return jsonify(stage_data)


# ─────────────────────────────────────────────
# SEED DATA
# ─────────────────────────────────────────────

@app.route("/seed")
def seed_data():
    """Seed sample data for demo purposes."""
    conn = get_db()

    sample_agents = [
        ("Priya Sharma", "priya@gharpayy.com", "+91 9876543210"),
        ("Rahul Verma", "rahul@gharpayy.com", "+91 9123456780"),
        ("Ananya Iyer", "ananya@gharpayy.com", "+91 9988776655"),
    ]
    for a in sample_agents:
        try:
            conn.execute("INSERT INTO agents (name, email, phone) VALUES (?,?,?)", a)
        except sqlite3.IntegrityError:
            pass

    conn.commit()
    agents = conn.execute("SELECT id FROM agents LIMIT 3").fetchall()

    sample_leads = [
        ("Amit Kumar", "9876500001", "amit@email.com", "WhatsApp", "New Lead", "₹8,000-10,000/month", "Koramangala", "Single"),
        ("Sneha Patel", "9876500002", "sneha@email.com", "Website Form", "Contacted", "₹10,000-15,000/month", "Indiranagar", "Double Sharing"),
        ("Ravi Nair", "9876500003", "", "Tally Form", "Requirement Collected", "₹7,000-9,000/month", "HSR Layout", "Triple Sharing"),
        ("Deepika Singh", "9876500004", "deepika@email.com", "Social Media", "Property Suggested", "₹12,000-18,000/month", "BTM Layout", "Single"),
        ("Karan Mehta", "9876500005", "", "Phone Call", "Visit Scheduled", "₹9,000-12,000/month", "Marathahalli", "Double Sharing"),
        ("Pooja Reddy", "9876500006", "pooja@email.com", "Google Form", "Visit Completed", "₹6,000-8,000/month", "Electronic City", "Triple Sharing"),
        ("Arjun Das", "9876500007", "", "Referral", "Booked", "₹11,000-14,000/month", "Whitefield", "Single"),
        ("Meera Krishnan", "9876500008", "meera@email.com", "WhatsApp", "Lost", "₹8,000-10,000/month", "Jayanagar", "Double Sharing"),
        ("Suresh Gupta", "9876500009", "", "Website Form", "New Lead", "₹7,500-9,500/month", "Koramangala", "Single"),
        ("Nisha Joshi", "9876500010", "nisha@email.com", "Social Media", "Contacted", "₹10,000-13,000/month", "Bellandur", "Single"),
    ]

    agent_ids = [a["id"] for a in agents]
    for i, lead in enumerate(sample_leads):
        agent_id = agent_ids[i % len(agent_ids)]
        try:
            cur = conn.execute(
                """INSERT INTO leads (name, phone, email, source, status, assigned_agent_id,
                   budget, locality_preference, room_type)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (lead[0], lead[1], lead[2], lead[3], lead[4], agent_id, lead[5], lead[6], lead[7]),
            )
            lead_id = cur.lastrowid
            conn.execute(
                "INSERT INTO activities (lead_id, agent_id, action, description) VALUES (?,?,?,?)",
                (lead_id, agent_id, "Lead Created", f"Lead added from {lead[3]}"),
            )
        except Exception:
            pass

    conn.commit()
    conn.close()
    flash("Sample data seeded successfully! 3 agents and 10 leads added.", "success")
    return redirect(url_for("dashboard"))


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    print("\n" + "="*55)
    print("  Gharpayy CRM - Lead Management System")
    print("="*55)
    print("  Dashboard : http://127.0.0.1:5000/")
    print("  Lead Form : http://127.0.0.1:5000/lead-form")
    print("  Pipeline  : http://127.0.0.1:5000/pipeline")
    print("  Agents    : http://127.0.0.1:5000/agents")
    print("  Seed Data : http://127.0.0.1:5000/seed  (first run)")
    print("="*55 + "\n")
    app.run(debug=True, port=5000)
