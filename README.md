# Gharpayy CRM — Lead Management System MVP

## 🚀 Quick Start

```bash
# 1. Install dependency
pip install flask

# 2. Run the app
python app.py

# 3. Open browser
# Dashboard  → http://127.0.0.1:5000/
# Lead Form  → http://127.0.0.1:5000/lead-form
# Seed Data  → http://127.0.0.1:5000/seed  (loads demo data)
```

---

## 📋 Technical Expectations & Tools

### What I'd Need to Build This Properly

| Need | Tool / Resource |
|------|----------------|
| Backend runtime | Python 3.11+ |
| Web framework | Flask or FastAPI |
| Database (MVP) | SQLite → PostgreSQL (prod) |
| Frontend | Bootstrap 5 + Chart.js |
| WhatsApp API | Twilio Business / Meta Cloud API |
| Deployment | Render / Railway / AWS EC2 |
| Task queue (reminders) | Celery + Redis |
| Auth (internal) | Flask-Login / JWT |
| Email alerts | SendGrid / SMTP |

---

## 🏗 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     LEAD ENTRY POINTS                       │
│                                                             │
│  Website Form   WhatsApp    Tally.so    Google Form  Phone  │
│       │              │           │           │          │   │
└───────┴──────────────┴───────────┴───────────┴──────────┘   │
                          │                                    │
                 ┌────────▼────────┐                          │
                 │  Webhook / API  │  ← Meta WhatsApp API     │
                 │  Ingestor Layer │    Tally webhook          │
                 └────────┬────────┘    Google Forms webhook  │
                          │                                    │
                 ┌────────▼────────┐                          │
                 │   Flask App     │                          │
                 │  (CRM Core)     │                          │
                 │                 │                          │
                 │  - Lead Capture │                          │
                 │  - Assignment   │                          │
                 │  - Pipeline     │                          │
                 │  - Visits       │                          │
                 │  - Follow-ups   │                          │
                 │  - Analytics    │                          │
                 └────────┬────────┘                          │
                          │                                    │
              ┌───────────┴───────────┐                       │
              │                       │                       │
     ┌────────▼──────┐     ┌─────────▼──────┐               │
     │  SQLite DB    │     │  Celery Worker  │               │
     │  (MVP)        │     │  (Reminders /   │               │
     │  → PostgreSQL │     │   Auto-assign)  │               │
     │  (Production) │     └─────────────────┘               │
     └───────────────┘                                        │
```

---

## 🗄 Database Design

### `agents`
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| name | TEXT | Agent full name |
| email | TEXT UNIQUE | Login / identity |
| phone | TEXT | Contact number |
| is_active | INTEGER | 1 = active |
| created_at | DATETIME | Timestamp |

### `leads`
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| name | TEXT | Lead name |
| phone | TEXT | WhatsApp/call |
| email | TEXT | Optional |
| source | TEXT | WhatsApp, Website, etc. |
| status | TEXT | Pipeline stage |
| assigned_agent_id | FK → agents | Clear ownership |
| budget | TEXT | Monthly budget |
| locality_preference | TEXT | Preferred area |
| room_type | TEXT | Single/Double/Triple |
| notes | TEXT | Free-text |
| last_activity_at | DATETIME | For inactivity detection |
| created_at | DATETIME | Lead timestamp |

### `visits`
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | |
| lead_id | FK → leads | |
| agent_id | FK → agents | |
| property_name | TEXT | PG name |
| property_address | TEXT | Location |
| scheduled_at | DATETIME | Visit time |
| outcome | TEXT | Pending/Booked/etc |
| outcome_notes | TEXT | Agent notes |

### `activities`
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | |
| lead_id | FK → leads | |
| agent_id | FK → agents | |
| action | TEXT | Type of event |
| description | TEXT | Details |
| created_at | DATETIME | Timestamp |

### `follow_ups`
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | |
| lead_id | FK → leads | |
| remind_at | DATETIME | When to alert |
| note | TEXT | Context |
| is_done | INTEGER | 0/1 |

---

## ✅ MVP Features Implemented

| Feature | Status | Notes |
|---------|--------|-------|
| Lead Capture Form (public) | ✅ | `/lead-form` |
| Auto Lead Assignment | ✅ | Workload-balancing (fewest active leads) |
| Manual Agent Override | ✅ | From lead detail page |
| 8-stage Pipeline | ✅ | Kanban + list view |
| Drag & Drop Pipeline | ✅ | Via JS fetch API |
| Visit Scheduling | ✅ | Property + date/time + outcome |
| Visit Outcome Update | ✅ | Auto-moves lead stage |
| Day-1 Follow-up Reminder | ✅ | Auto-scheduled on lead creation |
| Custom Reminder Scheduling | ✅ | Agent-set datetime reminders |
| Dashboard with charts | ✅ | Bar chart + doughnut chart |
| Agent Performance Leaderboard | ✅ | Conversion rate + ranking |
| Activity Timeline | ✅ | Full event history per lead |
| Inactive Lead Detection | ✅ | Surfaces leads inactive > 24h |
| Lead Source Tracking | ✅ | WhatsApp, Website, Tally, etc. |

---

## 📈 How the System Scales for Production

### Phase 1 — Current MVP (SQLite + Flask Dev)
- Suitable for: < 500 leads, 1–5 agents, local/demo use
- Single machine, no auth, dev mode Flask server

### Phase 2 — Small Team Production
```
Flask (Gunicorn) → PostgreSQL
      ↓
Nginx (reverse proxy)
      ↓
Celery + Redis (automated reminders, reassignment)
      ↓
SendGrid/Twilio (email + WhatsApp notifications)
```
- Add Flask-Login for agent authentication
- Add role-based access (Admin, Agent)
- Deploy on Render / Railway / DigitalOcean

### Phase 3 — Scale
```
FastAPI (async) → PostgreSQL (read replicas)
                → Redis (caching dashboard stats)
                → S3 (file uploads)
                → Twilio WhatsApp Business API
                → Background workers (Celery)
                → Monitoring (Sentry + Grafana)
```
- Multi-tenant support for multiple cities
- Real-time updates via WebSocket (lead board)
- Mobile app (React Native) for agents
- Auto-reassignment if agent doesn't respond in N hours
- CRM analytics (conversion funnel, source ROI)

---

## 🔌 WhatsApp Integration Concept

```python
# Webhook endpoint (Meta Cloud API)
@app.route('/webhook/whatsapp', methods=['POST'])
def whatsapp_webhook():
    data = request.get_json()
    message = data['entry'][0]['changes'][0]['value']['messages'][0]
    
    phone  = message['from']      # sender's number
    text   = message['text']['body']
    
    # Parse intent (keyword match or NLP)
    # Create lead automatically if "PG", "room", "accommodation" detected
    create_lead_from_whatsapp(phone, text)
    return jsonify({'status': 'ok'})
```

---

## 🗂 Project Structure

```
assignment/
├── app.py                    # Flask app + all routes + DB logic
├── requirements.txt          # flask
├── gharpayy_crm.db          # SQLite DB (auto-created)
├── README.md                 # This file
├── static/
│   ├── css/style.css        # Custom styles
│   └── js/main.js           # Client-side JS (sidebar, charts)
└── templates/
    ├── base.html            # Layout with sidebar + navbar
    ├── dashboard.html       # Analytics dashboard
    ├── leads.html           # Lead list with filters
    ├── pipeline.html        # Kanban board (drag & drop)
    ├── lead_detail.html     # Lead profile + timeline + actions
    ├── add_lead.html        # Internal lead entry form
    ├── lead_form.html       # Public-facing capture form
    ├── visits.html          # Visit scheduling & outcomes
    └── agents.html          # Agent management + leaderboard
```

---

## 🧠 System Thinking Notes

### Why workload-balancing over pure round-robin?
Round-robin assigns blindly. If Agent A has 20 open leads and Agent B has 2, round-robin may still assign to A. Workload-balancing picks the agent with the fewest *active* (non-closed) leads, ensuring even distribution and faster response times.

### Why SQLite for MVP?
Zero setup friction. The CRM can run immediately without configuring a database server. SQLite is production-viable for small teams. Migrating to PostgreSQL requires only changing the connection string.

### Why auto-schedule Day-1 follow-up?
The biggest issue Gharpayy faces is leads being seen but not followed up. Automatically scheduling a reminder at `created_at + 24h` means even if an agent forgets, the system surfaces the lead on the dashboard.

### How to prevent duplicate lead handling?
Each lead has exactly one `assigned_agent_id`. The Kanban board is the single source of truth. All status changes are logged in `activities` with timestamps, creating a full audit trail.
