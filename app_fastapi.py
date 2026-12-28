import uuid
from datetime import datetime, timezone
from fastapi import FastAPI,  HTTPException, Request
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from pydantic import BaseModel
from signals.signal1_semantic import get_semantic_score
from signals.signal2_stylometric import get_stylometric_score
from scoring import combine_scores, get_verdict
from audit import write_audit_entry, update_audit_entry, get_log

class SubmitRequest(BaseModel):
    text: str
    creator_id: str
    
class AppealRequest(BaseModel):
    submission_id: str
    creator_id: str
    creator_reasoning: str

limiter = Limiter(key_func=get_remote_address)
app = FastAPI()
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# This below declaration registers the function below it under FastAPI routing table with 
# declared request + path
@app.post("/api/submit")
@limiter.limit("5/minute;50/day")
def submit(req: SubmitRequest, request: Request): # annotation inside submit declares the requirement that body sent by user must match schema
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code= 400, detail="Provide some text body, it can't be empty")
    try:
        signal1_score = get_semantic_score(text)
    except Exception as e:
        raise HTTPException(status_code= 500, detail=f"Signal 1 failed: {str(e)}")
    signal2_score = get_stylometric_score(text)
    confidence = combine_scores(signal1_score, signal2_score)
    verdict, label = get_verdict(confidence)
    
    submission_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    
    write_audit_entry({
        "submission_id": submission_id,
        "creator_id": req.creator_id,
        "timestamp": timestamp, 
        "attribution": verdict,
        "confidence": confidence,
        "llm_score": signal1_score,
        "stylometric_score": signal2_score,
        "status": "classified"
    })
    
    return {
        "submission_id": submission_id,
        "attribution": verdict,
        "confidence": confidence,
        "label": label
    }

@app.post("/api/appeal")
@limiter.limit("3/minute")
def appeal(appreq: AppealRequest, request: Request):
    if not appreq.creator_reasoning.strip():
        raise HTTPException(status_code=400, detail="Your reasoning cannot be empty!")
    
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    
    updated = update_audit_entry(appreq.submission_id, {
        "status": "under_review",
        "appeal": {
            "creator_id": appreq.creator_id,
            "creator_reasoning": appreq.creator_reasoning,
            "appeal_timestamp": timestamp
        }
    })
    
    if not updated:
        raise HTTPException(status_code= 404, detail= f"submission id is not found: {appreq.submission_id}")
    
    return {
        "status": "success",
        "message": "Appeal successfully logged. Content status updated to under review.",
        "submission_id": appreq.submission_id
    }
    
@app.get("/api/log")
def log():
    return {"entries": get_log()}