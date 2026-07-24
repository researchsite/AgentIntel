# Start the AgentIntel FastAPI backend
Set-Location "$PSScriptRoot\backend"
& ".\.venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
