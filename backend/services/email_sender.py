import os
import html
import resend
from dotenv import load_dotenv

load_dotenv()

resend.api_key = os.getenv("RESEND_API_KEY")
FROM_EMAIL     = os.getenv("RESEND_FROM", "onboarding@resend.dev")


def _build_job_card(i: int, job: dict, show_match: bool) -> str:
    title      = html.escape(str(job.get("job_title") or "Job"))
    company    = html.escape(str(job.get("company") or "Company"))
    location   = html.escape(str(job.get("location") or "N/A"))
    match_pct  = job.get("match_percent", job.get("match_score", 0))
    match_pct  = int(match_pct) if isinstance(match_pct, (int, float)) else 0
    apply_link = html.escape(str(job.get("apply_link") or "#"), quote=True)
    skills_gap = html.escape(str(job.get("skills_gap") or ""))

    score_section = ""
    if show_match:
        score_section += f"""
        <p style="color:#55704b;margin:18px 0 0;font-size:14px;">Resume match: {match_pct}%</p>
        """

    skills_section = ""
    if skills_gap:
        skills_section = f'<p style="color:#4b5563;font-size:13px;margin:10px 0 0;">Skills to learn: {skills_gap}</p>'

    reasons = job.get("match_reasons") or job.get("match_explanations") or []
    if isinstance(reasons, str):
        reasons = [reasons]
    reasons = [html.escape(str(reason)) for reason in reasons[:3] if str(reason).strip()]
    explanation_section = ""
    if show_match and reasons:
        explanation_section = "<ul style=\"margin:8px 0 0;padding-left:20px;color:#4b5563;font-size:13px;line-height:1.6\">" + "".join(
            f"<li style=\"margin:3px 0\">{reason}</li>" for reason in reasons
        ) + "</ul>"

    return f"""
    <div style="background:#ffffff;border:1px solid #e5e7eb;border-radius:16px;padding:20px;margin:16px 0;">
        <h2 style="font-size:20px;font-weight:700;color:#111827;margin:0 0 14px;">{title}</h2>
        <p style="font-size:16px;color:#6b7280;margin:0;">{company} · {location}</p>
        {score_section}
        {skills_section}
        {explanation_section}
        <div style="margin-top:18px;">
            <a href="{apply_link}" target="_blank" style="display:inline-block;padding:14px 18px;background:#cf765d;color:#fff;border-radius:10px;font-size:14px;text-decoration:none;">
                View job
            </a>
        </div>
    </div>
    """

def _build_html(jobs: list, prefs: dict, heading: str = "New jobs", scheduled: bool = False) -> str:
    show_match = prefs.get("use_resume_match", True)

    cards = "".join(
        _build_job_card(i+1, job, show_match)
        for i, job in enumerate(jobs)
    )

    return f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"></head>
    <body style="margin:0;padding:0;background:#f6f5f1;font-family:Arial,sans-serif;color:#111827;">
        <div style="max-width:800px;margin:20px auto;padding:0 25px;">
            <h1 style="font-size:32px;margin:0 0 26px;font-weight:700;">{html.escape(heading)}</h1>
            <p style="font-size:16px;margin:0 0 18px;">We found {len(jobs)} new jobs {"in your scheduled search" if scheduled else "matching your profile"}.</p>
            <div>
                {cards}
            </div>
        </div>
    </body>
    </html>
    """


def _send_jobs_email(jobs: list, to_email: str, prefs: dict = None, heading: str = "New jobs", scheduled: bool = False):
    if not jobs:
        return False

    if prefs is None:
        prefs = {}

    try:
        html = _build_html(jobs, prefs, heading=heading, scheduled=scheduled)

        params = {
            "from": f"PingScore Job Bot <{FROM_EMAIL}>",
            "to": [to_email],
            "subject": heading,
            "html": html,
        }

        response = resend.Emails.send(params)
        print(f"[email] Sent {len(jobs)} jobs to {to_email} | id: {response['id']}")
        return True

    except Exception as e:
        print(f"[email] Error: {e}")
        print(f"[email] FROM: {FROM_EMAIL}")
        print(f"[email] FROM field: PingScore Job Bot <{FROM_EMAIL}>")
        return False


def send_email(jobs: list, to_email: str, prefs: dict = None):
    return _send_jobs_email(jobs, to_email, prefs)


def send_no_jobs_email(to_email: str, name: str, reason: str = ""):
    try:
        html = f"""
        <!DOCTYPE html>
        <html>
        <body style="margin:0;padding:0;background:#f3f4f6;font-family:'Segoe UI',Arial,sans-serif;">
          <div style="max-width:620px;margin:32px auto;padding:0 16px;">
            <div style="background:linear-gradient(135deg,#6366f1,#8b5cf6);border-radius:20px 20px 0 0;padding:28px 32px;text-align:center;">
              <h1 style="color:#fff;font-size:22px;font-weight:700;margin:0;">🔔 Job Bot Alert</h1>
            </div>
            <div style="background:#fff;padding:32px;border-radius:0 0 20px 20px;border:1px solid #e5e7eb;">
              <p style="font-size:16px;color:#374151;margin:0 0 12px;">Hi <strong>{name}</strong>,</p>
              <p style="font-size:14px;color:#6b7280;line-height:1.7;margin:0 0 16px;">
                Your scheduled job search ran today but no new jobs were found to send.
              </p>
              <div style="background:#f8f9fc;border-radius:12px;padding:16px;border:1px solid #e5e7eb;margin-bottom:24px;">
                <p style="font-size:13px;color:#374151;margin:0;">📋 <strong>Reason:</strong> {reason}</p>
              </div>
              <p style="font-size:13px;color:#9ca3af;margin:0;">
                The bot will try again tomorrow at your scheduled time.
                You can also trigger a manual search from your dashboard.
              </p>
            </div>
          </div>
        </body>
        </html>
        """

        params = {
            "from": f"PingScore Job Bot <{FROM_EMAIL}>",
            "to": [to_email],
            "subject": "🔔 PingScore — No New Jobs Today",
            "html": html,
        }

        response = resend.Emails.send(params)
        print(f"[email] No-jobs notification sent to {to_email} | id: {response['id']}")

    except Exception as e:
        print(f"[email] No-jobs email error: {e}")


def send_scheduled_matches_email(jobs: list, to_email: str, search_label: str = "your saved search"):
    """Send scheduled matches through the same email template as other alerts."""
    normalized_jobs = []
    for job in jobs:
        normalized = dict(job)
        if normalized.get("match_percent") is None and normalized.get("match_score") is not None:
            normalized["match_percent"] = normalized["match_score"]
        if not normalized.get("match_reasons") and normalized.get("match_explanations"):
            normalized["match_reasons"] = normalized["match_explanations"]
        normalized_jobs.append(normalized)

    if not normalized_jobs:
        return False
    return _send_jobs_email(normalized_jobs, to_email, {"use_resume_match": True}, heading=f"New jobs for {search_label}", scheduled=True)
