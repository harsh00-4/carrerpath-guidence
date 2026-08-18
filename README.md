# CareerPath — AI-Powered Career & Skill Analysis Platform

> An intelligent Django web application that analyses student resumes, extracts skills, scores readiness, generates personalised learning roadmaps, and recommends hands-on projects — helping students bridge the gap between their current skill set and their target career.

---

## Problem Statement

Students often struggle to understand exactly which skills they are missing for a particular job role, and they lack a personalised, actionable path to close those gaps. Generic job boards and career advisors cannot provide the fine-grained, skill-level analysis needed.

CareerPath solves this by automatically parsing uploaded resumes, comparing extracted skills against curated job-role requirements, and producing a data-driven readiness score alongside a step-by-step learning roadmap.

---

## Main Features

| Feature | Description |
|---|---|
| **Resume Upload & Parsing** | Accepts PDF and DOCX resumes; extracts raw text with PyMuPDF / python-docx |
| **Skill Extraction** | NLP-based skill detection using spaCy to identify technical and soft skills |
| **Readiness Scoring** | Weighted scoring engine that compares extracted skills against role-specific requirements |
| **Learning Roadmap** | Auto-generated, role-specific step-by-step roadmap for missing skills |
| **Project Recommendations** | Suggests hands-on projects aligned to the student's skill gaps |
| **Student Profiles** | Each student has a persistent profile showing history and progress |
| **Interactive Dashboard** | Visual charts (Plotly) showing skill coverage, scores, and progress over time |
| **Authentication** | Secure registration, login, and logout via Django's built-in auth system |
| **Job Listings** | Browse job roles and their skill requirements |

---

## Technology Stack

| Layer | Technology |
|---|---|
| **Backend Framework** | Django 5.x (Python 3.10+) |
| **NLP** | spaCy 3.x |
| **Data Analysis** | pandas, numpy, scikit-learn |
| **PDF Parsing** | PyMuPDF (fitz) |
| **DOCX Parsing** | python-docx |
| **Visualisation** | Plotly |
| **Static Files** | WhiteNoise |
| **Environment** | django-environ |
| **Database** | SQLite (development) / PostgreSQL via psycopg (production) |
| **Frontend** | Django Templates + Vanilla CSS/JS |

---

## Architecture Overview

```
careerpath/
├── config/          # Django project settings, root URLs, WSGI/ASGI
├── accounts/        # User registration, login, logout
├── profiles/        # Student profile model, resume upload, profile views
├── analyzer/        # Core analysis engine
│   └── services/
│       ├── resume_parser.py      # PDF/DOCX text extraction
│       ├── skill_extractor.py    # NLP skill detection (spaCy)
│       ├── scoring.py            # Readiness scoring logic
│       ├── readiness.py          # Readiness report assembly
│       ├── roadmap.py            # Learning roadmap generation
│       ├── project_recommender.py# Project suggestion engine
│       └── text_cleaner.py       # Text pre-processing utilities
├── dashboard/       # Dashboard views and Plotly charts
├── jobs/            # Job role definitions and skill requirements
├── data/            # Curated skill/role reference data
├── ml/              # ML model helpers (scikit-learn)
├── templates/       # HTML templates (per-app subdirectories)
├── static/          # CSS, JS, images
├── tests/           # Test suite
├── media/           # User-uploaded files (ignored in Git)
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Installation & Setup

### Prerequisites

- Python 3.10 or higher
- `git`
- (Optional) PostgreSQL for production

---

### 1 — Clone the repository

```bash
git clone https://github.com/harsh00-4/carrerpath-guidence.git
cd carrerpath-guidence
```

---

### 2 — Create and activate a virtual environment

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

---

### 3 — Install Python dependencies

```bash
pip install -r requirements.txt
```

> **spaCy model** — after installing requirements, download the English model:
> ```bash
> python -m spacy download en_core_web_sm
> ```

---

### 4 — Environment variables

Copy the example file and fill in your values:

```bash
cp .env.example .env   # Windows: copy .env.example .env
```

Edit `.env`:

```env
DJANGO_SECRET_KEY=replace-with-a-unique-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
```

> **Never commit your real `.env` file.** It is listed in `.gitignore`.

---

### 5 — Database setup

```bash
python manage.py migrate
```

Optionally create a superuser for the Django admin:

```bash
python manage.py createsuperuser
```

---

### 6 — Run the development server

```bash
python manage.py runserver
```

Open your browser at: **http://127.0.0.1:8000/**

---

## Main Routes

| URL | Description |
|---|---|
| `/` | Home / landing page |
| `/accounts/register/` | Student registration |
| `/accounts/login/` | Login |
| `/accounts/logout/` | Logout |
| `/profiles/` | Student profile list |
| `/profiles/<id>/` | Individual student profile detail |
| `/profiles/create/` | Create a new student profile |
| `/analyzer/upload/` | Upload resume and trigger analysis |
| `/dashboard/` | Personal skill dashboard with charts |
| `/jobs/` | Browse job roles and requirements |
| `/admin/` | Django administration panel |

---

## Running Tests

```bash
python manage.py test
```

Or using pytest (if installed):

```bash
pytest
```

---

## Project Structure (expanded)

```
accounts/
    models.py       — Custom user model extensions (if any)
    views.py        — Register, login, logout views
    urls.py         — accounts/ URL patterns
    forms.py        — Registration and login forms

profiles/
    models.py       — StudentProfile model
    views.py        — Profile CRUD views
    urls.py         — profiles/ URL patterns
    forms.py        — Profile and resume upload forms

analyzer/
    models.py       — Analysis result models
    views.py        — Analysis trigger and result views
    services/       — Business logic (see Architecture above)

dashboard/
    views.py        — Dashboard aggregate views
    urls.py         — dashboard/ URL patterns

jobs/
    models.py       — JobRole and SkillRequirement models
    views.py        — Job listing views

data/
    *.csv / *.json  — Reference skill and role datasets

ml/
    *.py            — scikit-learn helpers for skill matching
```

---

## Security Notes

- The real `SECRET_KEY` is stored only in the local `.env` file, which is excluded from version control.
- `media/` (user-uploaded resumes) is excluded from version control.
- `db.sqlite3` (local database with user data) is excluded from version control.
- In production, set `DJANGO_DEBUG=False` and configure `DJANGO_ALLOWED_HOSTS` with your actual domain.
- Use PostgreSQL (configured via `psycopg`) for production deployments instead of SQLite.

---

## Future Improvements

- [ ] AI-powered resume feedback using an LLM API
- [ ] Job-matching integration (LinkedIn / Naukri API)
- [ ] Email notifications for roadmap milestones
- [ ] Multi-language resume support
- [ ] Admin analytics dashboard for career counsellors
- [ ] REST API layer for mobile app integration
- [ ] Containerisation with Docker + docker-compose

---

## License

This project is developed as an academic project. All rights reserved.

---

## Author

**Harsh Pandey**  
[GitHub: harsh00-4](https://github.com/harsh00-4)
