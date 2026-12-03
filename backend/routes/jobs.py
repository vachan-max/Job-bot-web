from fastapi import APIRouter, Depends, HTTPException

from config import users_col
from firebase_auth import verify_token
from services.rate_limiter import get_usage

router = APIRouter()


@router.get("/usage")
async def get_job_usage(user_data: dict = Depends(verify_token)):
    """Return rate-limit usage for the signed-in user's account."""
    user = await users_col.find_one({"firebase_uid": user_data.get("uid", "")})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return await get_usage(str(user["_id"]))
