# Gharpayy CRM — MVP Submission

**Submitted by:** Naveen  
**Date:** March 8, 2026  
**Repository:** https://github.com/naveensh16/gharpayy-crm

---

## 1. Working MVP

### Local Setup (runs in under 2 minutes)

**Prerequisites:** Python 3.10+

```bash
# Clone the repository
git clone https://github.com/naveensh16/gharpayy-crm
cd gharpayy-crm

# Install dependency
pip install flask

# Run the app
python app.py
```

### Access the CRM

| Page | URL |
|------|-----|
| Dashboard | http://127.0.0.1:5000/ |
| Public Lead Form | http://127.0.0.1:5000/lead-form |
| Kanban Pipeline | http://127.0.0.1:5000/pipeline |
| All Leads (list) | http://127.0.0.1:5000/leads |
| Visit Scheduling | http://127.0.0.1:5000/visits |
| Agent Management | http://127.0.0.1:5000/agents |
| Load Demo Data | http://127.0.0.1:5000/seed |

> **First run:** Visit `/seed` once to load 3 sample agents and 10 demo leads across all pipeline stages.

---

## 2. Source Code Repository

**GitHub:** https://github.com/naveensh16/gharpayy-crm

**Project structure:**
```
gharpayy-crm/
├── app.py                   ← Flask backend (all routes + DB logic)
├── requirements.txt         ← flask
├── README.md
├── static/
│   ├── css/style.css        ← Custom design system
│   └── js/main.js           ← Sidebar, drag-drop, chart init
└── templates/
    ├── base.html            ← Sidebar + navbar layout
    ├── dashboard.html       ← Analytics + charts + leaderboard
    ├── pipeline.html        ← Kanban board (drag & drop)
    ├── leads.html           ← Filterable lead list
    ├── lead_detail.html     ← Lead profile + activity timeline
    ├── add_lead.html        ← Internal lead entry
    ├── lead_form.html       ← Public-facing PG inquiry form
    ├── visits.html          ← Visit scheduling + outcome tracking
    └── agents.html          ← Agent management + leaderboard
```

---

## 3. Technical Document

### 3A. My Best Fit for This Role + Technical Expectations

I understand the core pain Gharpayy is solving: leads are slipping through the cracks because there's no central system, no clear ownership, and no accountability layer between inquiry and booking. The goal isn't just to build a form — it's to build a system where no lead ever gets forgotten.

**What I bring to this:**
- I approached this as a product problem first, not a coding exercise. Every feature in the MVP maps directly to a specific operational failure described in the brief (unclear ownership → auto-assignment; leads seen but not answered → activity timeline + inactivity alerts; inconsistent follow-ups → automated Day-1 reminder).
- I built the full stack end-to-end: database schema, backend routes, Kanban UI, public lead form, agent dashboard, and analytics — in a single deployable file, making it easy to demo and iterate on quickly.

**Technical expectations from Gharpayy to build the full product:**
- Access to the Meta WhatsApp Business API (or Twilio) for webhook-based lead ingestion from WhatsApp
- Access to Tally/Google Form webhook endpoints to auto-push form submissions into the CRM
- A cloud environment (AWS EC2 / Render / Railway) and a PostgreSQL database instance for production
- 1–2 weeks to build auth (agent login), WhatsApp integration, and notification system before full rollout

**Tools I would use for the full product:**

| Layer | Tool |
|-------|------|
| Backend | Python + FastAPI (or Flask) |
| Database | PostgreSQL |
| Task Queue (reminders, auto-reassign) | Celery + Redis |
| WhatsApp Integration | Meta Cloud API / Twilio |
| Email/SMS Alerts | SendGrid / Twilio SMS |
| Auth | JWT + bcrypt |
| Frontend (full product) | React or HTMX |
| Hosting | Render / Railway / AWS |
| Monitoring | Sentry + Grafana |
| CI/CD | GitHub Actions |

---

### 3B. System Architecture

```
━━━━━━━━━━━━━━━━━━━━ LEAD ENTRY POINTS ━━━━━━━━━━━━━━━━━━━━
  Website Form   WhatsApp   Tally.so   Google Form   Phone
       │              │          │           │           │
━━━━━━━┷━━━━━━━━━━━━━━┷━━━━━━━━━━┷━━━━━━━━━━━┷━━━━━━━━━━━┛
                         │
              ┌──────────▼──────────┐
              │   Webhook Ingestor  │  ← WhatsApp/Tally/GForm
              │   (API Gateway)     │    webhooks hit this
              └──────────┬──────────┘
                         │
              ┌──────────▼──────────┐
              │     Flask / API     │
              │     (CRM Core)      │
              │                     │
              │  ● Lead Capture     │
              │  ● Auto Assignment  │
              │  ● Pipeline Mgmt    │
              │  ● Visit Scheduling │
              │  ● Follow-up System │
              │  ● Analytics        │
              └──────┬──────┬───────┘
                     │      │
         ┌───────────┘      └──────────────┐
         │                                 │
┌────────▼────────┐              ┌─────────▼──────────┐
│   PostgreSQL    │              │   Celery Workers   │
│   (primary DB)  │              │   + Redis Broker   │
│                 │              │                    │
│  leads          │              │  ● Day-1 reminders │
│  agents         │              │  ● Auto-reassign   │
│  visits         │              │    if no response  │
│  activities     │              │  ● WhatsApp notifs │
│  follow_ups     │              └────────────────────┘
└─────────────────┘
```

**Key design decisions:**
- **Single agent ownership** — every lead has exactly one `assigned_agent_id`. No ambiguity, no double-handling.
- **Workload-balanced assignment** — new leads go to the agent with the fewest active (non-closed) leads, not pure round-robin, which blindly assigns even to overloaded agents.
- **Activity log as audit trail** — every status change, note, visit, and reassignment is written to the `activities` table with a timestamp and agent ID. Full accountability.
- **Inactivity detection** — leads with `last_activity_at` older than 24 hours automatically surface on the dashboard, solving the "seen but not answered" problem.

---

### 3C. Database Design

#### `agents`
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | Auto-increment |
| name | TEXT | Full name |
| email | TEXT UNIQUE | Login identity |
| phone | TEXT | Contact |
| is_active | INTEGER | 1 = active, 0 = inactive |
| created_at | DATETIME | |

#### `leads` (core table)
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| name | TEXT | Lead's name |
| phone | TEXT | Primary contact (WhatsApp) |
| email | TEXT | Optional |
| source | TEXT | WhatsApp / Website / Tally / etc. |
| status | TEXT | Current pipeline stage |
| assigned_agent_id | FK → agents | Single clear owner |
| budget | TEXT | Monthly budget range |
| locality_preference | TEXT | Koramangala, HSR, etc. |
| room_type | TEXT | Single / Double / Triple |
| notes | TEXT | Free-text |
| last_activity_at | DATETIME | For inactivity detection |
| created_at | DATETIME | Lead timestamp |
| updated_at | DATETIME | Last modification |

#### `visits`
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| lead_id | FK → leads | |
| agent_id | FK → agents | |
| property_name | TEXT | PG name |
| property_address | TEXT | Location |
| scheduled_at | DATETIME | Visit time |
| outcome | TEXT | Pending / Interested / Booked / Not Interested |
| outcome_notes | TEXT | Agent notes post-visit |
| created_at | DATETIME | |

#### `activities` (audit/timeline)
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| lead_id | FK → leads | |
| agent_id | FK → agents | Who performed the action |
| action | TEXT | "Status Changed", "Note Added", "Visit Scheduled", etc. |
| description | TEXT | Human-readable detail |
| created_at | DATETIME | Timestamp |

#### `follow_ups`
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| lead_id | FK → leads | |
| remind_at | DATETIME | When to alert the agent |
| note | TEXT | Context for the reminder |
| is_done | INTEGER | 0 = pending, 1 = completed |
| created_at | DATETIME | |

**Pipeline stages (ordered):**
`New Lead` → `Contacted` → `Requirement Collected` → `Property Suggested` → `Visit Scheduled` → `Visit Completed` → `Booked` → `Lost`

---

### 3D. How the System Scales for Production

#### Phase 1 — Current MVP (SQLite, local)
- Suitable for: demo, internal testing, < 5 agents, < 500 leads
- Single `app.py`, no auth, SQLite, Flask dev server

#### Phase 2 — Small Team Production (1–10 agents)
```
Flask (Gunicorn, 4 workers)
    → PostgreSQL (managed: Render / Supabase)
    → Redis (Upstash or Railway)
    → Celery (reminder jobs, auto-reassignment)
    → Nginx (reverse proxy)
    → Deployed on Render / Railway (~$20/month)
```
Changes needed:
- Swap SQLite connection string → PostgreSQL `DATABASE_URL`
- Add Flask-Login for agent auth (email + password)
- Add role system: Admin (full access) vs Agent (own leads only)
- Celery beat task runs every 15 min, checks for due follow-ups and inactive leads, sends WhatsApp/email alerts

#### Phase 3 — Scale (50+ agents, multiple cities)
```
FastAPI (async, 8+ workers)
    → PostgreSQL with read replica (for analytics queries)
    → Redis (caching dashboard stats, session store)
    → Celery (background jobs)
    → S3 / Cloudflare R2 (document uploads, property photos)
    → Meta WhatsApp Business API (inbound + outbound messages)
    → Twilio (SMS fallback)
    → React Native app for agents (mobile-first)
    → Sentry (error tracking) + Grafana (metrics)
    → GitHub Actions CI/CD (auto-deploy on push)
```
Additional features for scale:
- **Multi-city support** — leads tagged by city, agents scoped to city
- **Real-time board** — WebSocket pushes pipeline updates live to all agents
- **Lead deduplication** — phone number check before creating new lead
- **Auto-reassignment** — Celery task reassigns a lead if agent hasn't responded in X hours
- **Source ROI tracking** — which channels (WhatsApp vs website vs Tally) convert best
- **Property database** — link visits to actual property listings with availability

---

## 4. Features Implemented in MVP

| Requirement | Status | Implementation |
|-------------|--------|---------------|
| Lead Capture Form | ✅ | `/lead-form` — public URL, auto-creates lead profile |
| Auto Lead Assignment | ✅ | Workload-balancing (least active leads) |
| Manual Agent Override | ✅ | Reassign from lead detail page |
| 8-Stage Pipeline | ✅ | Full Kanban board + list view |
| Drag & Drop Pipeline | ✅ | JS fetch API, no page reload |
| Visit Scheduling | ✅ | Property + date/time selection |
| Visit Outcome Tracking | ✅ | Interested / Booked / Not Interested |
| Day-1 Follow-up Reminder | ✅ | Auto-scheduled on every new lead |
| Custom Reminders | ✅ | Agent sets datetime + note |
| Dashboard with Charts | ✅ | Pipeline bar chart + source doughnut |
| Agent Leaderboard | ✅ | Conversion rate, ranking, bookings |
| Activity Timeline | ✅ | Full event history per lead |
| Inactive Lead Detection | ✅ | Surfaces leads with no activity > 24h |
| Lead Source Tracking | ✅ | WhatsApp, Website, Tally, Google Form, etc. |
| Internal Lead Entry | ✅ | `/lead/add` for manual CRM entry |
| Lead Search & Filters | ✅ | By stage, source, agent, name/phone |
| WhatsApp Integration | 🔲 | Architecture designed; needs Meta API credentials |
| Agent Authentication | 🔲 | Scoped for Phase 2 |
| Email/SMS Notifications | 🔲 | Scoped for Phase 2 |
