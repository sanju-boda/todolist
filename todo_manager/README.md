# ✅ Todo Manager

> **A production-ready, full-stack task management application built with Streamlit, SQLAlchemy, and MySQL.**

---

## 🌟 Features

| Feature | Details |
|---|---|
| **Task Manager** | Create, edit, delete, restore, complete, and filter tasks |
| **History / Audit** | Full audit trail of every action with timestamps |
| **Analytics** | 7 interactive Plotly charts + KPI metrics |
| **Settings** | DB test, CSV/Excel export, CSV import, backup, clear tasks |
| **Dark Mode UI** | Premium glassmorphism design with Inter font |
| **Pagination** | 10 tasks per page with prev/next controls |
| **Search** | Global search across title, description, category, status, priority |
| **Export** | Download tasks to CSV or Excel; download history to CSV |
| **Backup** | One-click CSV backup of all database tables |

---

## 🗂️ Project Structure

```
todo_manager/
│
├── app.py                  ← Main Streamlit entry-point (Dashboard)
├── requirements.txt
├── README.md
├── .env                    ← Environment variables (NOT committed to git)
├── .gitignore
│
├── database.py             ← SQLAlchemy engine, session, init_db()
├── config.py               ← App config from environment variables
├── models.py               ← ORM models: Task, History
├── crud.py                 ← All CRUD + analytics operations
├── utils.py                ← Helpers: export, import, badges, pagination
├── logger.py               ← Rotating file + console logger
│
├── pages/
│   ├── 1_Task_Manager.py   ← Full CRUD UI
│   ├── 2_History.py        ← Audit trail
│   ├── 3_Analytics.py      ← Charts & KPIs
│   └── 4_Settings.py       ← DB tools, import/export
│
├── assets/
│   └── logo.png            ← App logo
│
├── exports/                ← CSV/Excel exports (auto-created)
├── backups/                ← DB backups (auto-created)
└── logs/                   ← Application logs (auto-created)
```

---

## ⚙️ MySQL Setup

### 1. Install MySQL 8+

**Windows:** Download from [https://dev.mysql.com/downloads/installer/](https://dev.mysql.com/downloads/installer/)

**macOS:**
```bash
brew install mysql
brew services start mysql
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt update
sudo apt install mysql-server
sudo systemctl start mysql
```

### 2. Create the Database

```sql
-- Log in to MySQL
mysql -u root -p

-- Create database
CREATE DATABASE IF NOT EXISTS todo_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Verify
SHOW DATABASES;

-- Exit
EXIT;
```

> **Tables are created automatically** when you run the app for the first time (`init_db()` is called on startup).

---

## 🛠️ Installation

### Prerequisites

- Python 3.12+
- MySQL 8+
- `pip`

### Steps

```bash
# 1. Clone / download the project
cd todo_manager

# 2. Create and activate a virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

---

## 🔧 Configure .env

Edit the `.env` file in the project root:

```env
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DATABASE=todo_db
MYSQL_USER=root
MYSQL_PASSWORD=your_actual_password

DATABASE_URL=mysql+pymysql://root:your_actual_password@localhost:3306/todo_db

APP_NAME=Todo Manager
APP_ENV=development
LOG_LEVEL=INFO
```

> ⚠️ **Never commit `.env` to version control.**

---

## ▶️ Run the Application

```bash
streamlit run app.py
```

The app opens at **http://localhost:8501**.

---

## 🚀 Deployment

### Streamlit Community Cloud

1. Push the repo to GitHub (ensure `.env` is in `.gitignore`).
2. Go to [share.streamlit.io](https://share.streamlit.io) → New app.
3. Add all `.env` keys as **Secrets** in the Streamlit dashboard.
4. Deploy.

### Railway / Render

1. Set environment variables in the platform dashboard.
2. Set the start command: `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`

### Docker

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address", "0.0.0.0", "--server.port", "8501"]
```

```bash
docker build -t todo-manager .
docker run -p 8501:8501 --env-file .env todo-manager
```

---

## 🧩 Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Streamlit 1.32+ |
| ORM | SQLAlchemy 2.0+ |
| Database | MySQL 8+ via PyMySQL |
| Charts | Plotly 5 |
| Data | Pandas 2 |
| Config | python-dotenv |
| Logging | Python `logging` + RotatingFileHandler |

---

## 🐛 Troubleshooting

| Problem | Solution |
|---|---|
| `Access denied for user 'root'` | Check `MYSQL_PASSWORD` in `.env` |
| `Can't connect to MySQL server` | Ensure MySQL is running; check `MYSQL_HOST` and `MYSQL_PORT` |
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` |
| `Table doesn't exist` | Run the app once – `init_db()` creates tables automatically |
| Streamlit port in use | Run `streamlit run app.py --server.port 8502` |
| Logs | Check `logs/todo_manager.log` for detailed error traces |

---

## 📄 License

MIT License – feel free to use and modify.

---

> Built with ❤️ using Python · Streamlit · SQLAlchemy · MySQL
