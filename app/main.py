# app/main.py
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from app.db import SessionLocal, init_db
from app.models import Report, ReportStatus
from app.jobs import generate_report
from datetime import datetime, timezone
import uuid

app = FastAPI(title="Store Monitoring API")

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def read_root():
    return {"message": "FastAPI is up. Use POST /trigger_report to start a report."}

@app.post("/trigger_report")
def trigger_report(background_tasks: BackgroundTasks):
    db = SessionLocal()
    try:
        rid = uuid.uuid4().hex
        rep = Report(
            report_id=rid,
            status=ReportStatus.Running,
            created_at=datetime.now(timezone.utc)   # ✅ aware datetime
        )
        db.add(rep)
        db.commit()
        db.refresh(rep)
        background_tasks.add_task(generate_report, rid)
        return {"report_id": rid}
    finally:
        db.close()

@app.get("/trigger_report", response_class=HTMLResponse)
def trigger_report_info():
    html = """
    <html><body>
      <h2>Trigger report (debug page)</h2>
      <pre>curl -X POST http://127.0.0.1:8000/trigger_report</pre>
      <button id="btn">Trigger report (via POST)</button>
      <script>
        document.getElementById('btn').onclick = async () => {
          const res = await fetch('/trigger_report', { method: 'POST' });
          const j = await res.json();
          alert(JSON.stringify(j));
        };
      </script>
    </body></html>
    """
    return HTMLResponse(content=html)

@app.get("/get_report")
def get_report(report_id: str):
    db = SessionLocal()
    try:
        rep = db.query(Report).filter(Report.report_id == report_id).first()
        if not rep:
            raise HTTPException(status_code=404, detail="report_id not found")
        if rep.status == ReportStatus.Running:
            return {"status": "Running"}
        elif rep.status == ReportStatus.Failed:
            return {"status": "Failed", "error": rep.error}
        else:
            return FileResponse(rep.file_path, media_type="text/csv", filename="report.csv")
    finally:
        db.close()
