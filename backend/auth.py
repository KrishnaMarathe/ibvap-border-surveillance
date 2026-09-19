from __future__ import annotations
from fastapi import HTTPException, Request
from . import database as db

FRONTIER_STATES = {
    "Ranikhet": ["Uttarakhand"], "Lucknow": ["Uttar Pradesh"], "Patna": ["Bihar"],
    "Siliguri": ["West Bengal", "Sikkim"], "Guwahati": ["Assam"], "Tezpur": ["Arunachal Pradesh"],
}
OPERATIONAL_ROLES = {"force-hq", "frontier-hq", "state-command", "bop"}
PREVIEW_PROFILES = {
    "force-hq": {"officer_id":"PREVIEW-FHQ", "display_name":"Force HQ Evaluation", "role":"force-hq", "frontier":None, "state":None, "district":None, "bop_id":None, "active":1, "preview":True},
    "frontier-hq": {"officer_id":"PREVIEW-FRONTIER", "display_name":"Frontier HQ Evaluation", "role":"frontier-hq", "frontier":"Ranikhet", "state":None, "district":None, "bop_id":None, "active":1, "preview":True},
    "state-command": {"officer_id":"PREVIEW-STATE", "display_name":"State Command Evaluation", "role":"state-command", "frontier":"Ranikhet", "state":"Uttarakhand", "district":None, "bop_id":None, "active":1, "preview":True},
    "bop": {"officer_id":"PREVIEW-BOP", "display_name":"BOP Evaluation", "role":"bop", "frontier":"Ranikhet", "state":"Uttarakhand", "district":"Pithoragarh", "bop_id":"BOP-001", "active":1, "preview":True},
}

def current_user(request: Request) -> dict:
    preview_role = request.session.get("preview_role")
    if preview_role in PREVIEW_PROFILES:
        return dict(PREVIEW_PROFILES[preview_role])
    officer_id = request.session.get("officer_id")
    if not officer_id: raise HTTPException(401, "Sign in is required")
    user = db.row("SELECT * FROM users WHERE officer_id=? AND active=TRUE", (officer_id,))
    if not user:
        request.session.clear()
        raise HTTPException(401, "Your session is no longer valid")
    return user

def can_access(user: dict, item: dict) -> bool:
    role = user["role"]
    if role == "force-hq": return True
    if role == "frontier-hq": return item.get("state") in FRONTIER_STATES.get(user.get("frontier"), [])
    if role == "state-command": return item.get("state") == user.get("state")
    return item.get("state") == user.get("state") and item.get("district") == user.get("district") and (item.get("bop") or item.get("bopId")) == user.get("bop_id")

def require_access(user: dict, item: dict):
    if not can_access(user, item): raise HTTPException(403, "You do not have access to this operational area")

def require_force_hq(user: dict):
    if user["role"] != "force-hq": raise HTTPException(403, "Force HQ access is required")

def require_any_role(user: dict, *roles: str):
    if user.get("role") not in roles:
        raise HTTPException(403, "This action is not available for your operational role")

def can_supervise_activity(user: dict, activity: dict) -> bool:
    """Return only activity belonging to the viewer's command hierarchy."""
    if user.get("role") == "force-hq": return True
    if activity.get("officer_id") == user.get("officer_id"): return True
    if user.get("role") == "frontier-hq":
        return activity.get("actor_frontier") == user.get("frontier") or activity.get("actor_state") in FRONTIER_STATES.get(user.get("frontier"), [])
    if user.get("role") == "state-command": return activity.get("actor_state") == user.get("state")
    return activity.get("actor_state") == user.get("state") and activity.get("actor_district") == user.get("district") and activity.get("actor_bop_id") == user.get("bop_id")
