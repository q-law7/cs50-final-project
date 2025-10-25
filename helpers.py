from functools import wraps
from flask import redirect, session, flash

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            flash("يجب تسجيل الدخول أولاً.", "warning")
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function

def money(value):
    """تنسيق المبالغ المالية"""
    try:
        return f"{float(value):,.2f} $"
    except Exception:
        return "0.00 $"
