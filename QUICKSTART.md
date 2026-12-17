# 🚀 SmartQP – VS Code Quickstart Guide

This folder (`c:\Users\vaishu\Desktop\project`) is a complete, self-contained project that contains everything:
- **Backend**: FastAPI (`backend/app`)
- **Frontend**: React + TypeScript + Vite (`frontend/`) + Pre-built SPA (`frontend/dist/`)
- **Database**: SQLite with pre-populated questions and papers (`smartqp.db`)
- **VS Code Configuration**: Pre-configured tasks and debug launchers (`.vscode/`)

---

## ⚡ Option 1: Run with VS Code (1-Click / F5)

1. Open **VS Code**.
2. Go to **File -> Open Folder...** and select:
   ```
   C:\Users\vaishu\Desktop\project
   ```
3. Press **F5** (or go to the **Run & Debug** tab on the left and click the green Play button ▶️ `SmartQP: Run Full Application (Port 8000)`).
4. The integrated terminal will start the server.
5. Open your browser and go to:
   ```
   http://localhost:8000
   ```

> **Note**: Both the backend API and frontend UI are served together on port 8000!

---

## ⚡ Option 2: Run with Desktop Batch File (No VS Code Required)

Simply double-click:
```
run.bat
```
(Located directly in `c:\Users\vaishu\Desktop\project\run.bat`)

It will start the server and display:
- **Application URL**: `http://localhost:8000`
- **Interactive Swagger API Docs**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/api/health`

---

## ⚡ Option 3: Run in Terminal (PowerShell or Command Prompt)

Inside `c:\Users\vaishu\Desktop\project`:

```powershell
# Activate the virtual environment
.\venv\Scripts\activate

# Run the complete fullstack application
python run_app.py
```

---

## 🛠️ Developer Mode (Dual Live Hot-Reload)

If you are modifying frontend React code or backend Python code and want live reloading:

- **Via Batch File**: Double-click `run_dev.bat`
- **Via VS Code**: Go to **Terminal -> Run Task...** and select:
  - `2. Run Backend Only (Hot Reload)` (runs FastAPI on port 8000)
  - `3. Run Frontend Dev Server (Port 3000)` (runs Vite with hot-reload on port 3000)

---

## 🗄️ Database Management (`smartqp.db`)

The SQLite database file is located directly at:
```
c:\Users\vaishu\Desktop\project\smartqp.db
```
- It contains existing users, papers, questions, and validation logs.
- You can inspect or modify it using the **SQLite Viewer** or **SQLTools** extension in VS Code, or using DB Browser for SQLite.
- Default demo faculty credentials:
  - **Email**: `faculty@university.edu`
  - **Password**: `faculty123`

---

## 📦 Project Directory Structure

```
project/
├── .vscode/                 # Pre-configured VS Code settings, launch, and tasks
│   ├── launch.json          # F5 debug launcher configuration
│   ├── settings.json        # Python interpreter and workspace preferences
│   └── tasks.json           # VS Code build and run tasks
├── backend/                 # FastAPI Python backend
│   ├── app/
│   │   ├── main.py          # FastAPI application & SPA static server
│   │   ├── config.py        # Environment & paths configuration
│   │   ├── database.py      # SQLAlchemy SQLite connection
│   │   ├── models/          # Database schema models (User, Paper, Question, etc.)
│   │   ├── routers/         # API endpoints (Auth, Papers, Modules, Export, Templates)
│   │   └── services/        # AI generator, PPT/PDF parser, Uniqueness engine
│   ├── uploads/             # Syllabus documents uploaded by faculty
│   ├── exports/             # Generated PDF and DOCX files
│   └── requirements.txt     # Python backend dependencies
├── frontend/                # React 18 + TypeScript + Vite + Tailwind CSS
│   ├── src/                 # React components, pages, wizard steps
│   ├── dist/                # Production compiled frontend (served by backend)
│   └── package.json         # Node.js dependencies and build scripts
├── smartqp.db               # SQLite database with all tables, users, and papers
├── run.bat                  # Double-click launcher for Windows
├── run_dev.bat              # Double-click launcher for developer dual live-reload
├── run_app.py               # Unified application entry point
├── setup.bat                # Automated dependency & environment setup
├── requirements.txt         # Root Python requirements
└── QUICKSTART.md            # This quickstart guide
```
