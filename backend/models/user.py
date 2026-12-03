from pydantic import BaseModel
from typing import Optional

class UserProfile(BaseModel):
  
    resume_filename : Optional[str] = None

class JobPreferences(BaseModel):
    job_title        : str  = ""
    location         : str  = ""
    experience       : str  = ""
    skills           : str  = ""
    min_score        : int  = 70
    schedule_time    : str  = "09:00"
    use_ai_filter    : bool = True
    use_resume_match : bool = True
    send_whatsapp    : bool = True
