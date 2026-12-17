"""
SmartQP – Application Launcher
Runs the complete unified SmartQP Fullstack Application (Frontend + FastAPI Backend).
Accessible at: http://localhost:8000
"""

import sys
import os
import socket
import subprocess
import time
from pathlib import Path

# Auto-switch to virtual environment python if running in global python
root_dir = Path(__file__).resolve().parent
venv_python = root_dir / "venv" / "Scripts" / "python.exe"
if venv_python.exists() and sys.executable.lower() != str(venv_python).lower():
    args = [str(venv_python)] + sys.argv
    try:
        sys.exit(subprocess.call(args))
    except KeyboardInterrupt:
        print("\n[SmartQP] Server stopped successfully.")
        sys.exit(0)

# Add backend directory to sys.path
backend_dir = root_dir / "backend"
sys.path.insert(0, str(backend_dir))

def free_port_if_in_use(port: int):
    """If port is occupied, automatically terminates lingering orphan processes so the server can bind cleanly."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return  # Port is free
        
        print(f"[SmartQP] Notice: Port {port} is occupied. Clearing lingering instance...")
        if os.name == "nt":
            out = subprocess.check_output(f'netstat -ano | findstr :{port}', shell=True).decode()
            current_pid = os.getpid()
            killed_pids = set()
            for line in out.splitlines():
                parts = line.strip().split()
                if len(parts) >= 5 and "LISTENING" in parts:
                    try:
                        pid = int(parts[-1])
                        if pid != current_pid and pid not in killed_pids and pid > 4:
                            print(f"[SmartQP] Freeing port {port} by terminating old process (PID {pid})...")
                            subprocess.run(f"taskkill /F /PID {pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            killed_pids.add(pid)
                    except ValueError:
                        pass
            time.sleep(1.2)
    except Exception as e:
        # Ignore errors during auto-free
        pass

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    host = os.getenv("HOST", "0.0.0.0")

    # Guard against WinError 10048 port collision
    free_port_if_in_use(port)

    import uvicorn
    from app.main import app

    print("\n" + "=" * 65)
    print(" SmartQP – AI-Based Intelligent Question Paper Generation System")
    print("=" * 65)
    print(f" * Server running on: http://127.0.0.1:{port}")
    print(f" * Web Application:   http://localhost:{port}")
    print(f" * API Health Check:  http://127.0.0.1:{port}/api/health")
    print(f" * Swagger API Docs:  http://127.0.0.1:{port}/docs")
    print("=" * 65 + "\n")

    try:
        uvicorn.run("app.main:app", host=host, port=port, reload=True, reload_dirs=[str(backend_dir)], app_dir=str(backend_dir))
    except KeyboardInterrupt:
        pass
    finally:
        print("\n[SmartQP] Server stopped successfully.\n")
