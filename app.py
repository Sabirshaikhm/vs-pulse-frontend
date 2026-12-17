"""VisionPulse application entry point."""

from __future__ import annotations

import re

import streamlit as st
from requests import RequestException

from frontend.api import check_connection
from frontend.auth import login, profile_page, register
from frontend.features import analysis
from frontend.intro import show_intro
from frontend.pages import (
    activity_recognition,
    activity_timeline,
    ai_reports,
    alerts,
    ask_ai,
    cctv_monitoring,
    live_camera,
    object_monitoring,
    overview,
    people_detection,
    room_analytics,
    settings,
)
from frontend.public_site import render
from frontend.ui import layout


PAGE_REGISTRY = {
    "Overview": overview.render,
    "CCTV Monitoring": cctv_monitoring.render,
    "Live Camera": live_camera.render,
    "People Detection": people_detection.render,
    "Activity Recognition": activity_recognition.render,
    "Object Monitoring": object_monitoring.render,
    "Activity Timeline": activity_timeline.render,
    "Room Analytics": room_analytics.render,
    "AI Reports": ai_reports.render,
    "Ask AI": ask_ai.render,
    "Alerts & Notifications": alerts.render,
    "Settings": settings.render,
}


def initialize_session() -> None:
    """Set defaults for the intro, authentication, and profile."""
    st.session_state.setdefault("vp_intro_complete", False)
    st.session_state.setdefault("vp_user", None)
    st.session_state.setdefault("vp_profile_open", False)
    st.session_state.setdefault("vp_auth_error", "")
    st.session_state.setdefault("vp_last_request", None)


def auth_error(message: str) -> None:
    """Send an authentication message back to the public website."""
    st.session_state["vp_auth_error"] = message
    st.rerun()


def handle_authentication(result) -> None:
    """Handle login and signup submissions from the website."""
    if not isinstance(result, dict):
        return

    request_id = result.get("request_id")
    if not request_id or request_id == st.session_state["vp_last_request"]:
        return

    st.session_state["vp_last_request"] = request_id

    action = result.get("action")
    if action not in ("login", "signup"):
        return

    email = result.get("email", "")
    password = result.get("password", "")

    if not isinstance(email, str) or not isinstance(password, str):
        auth_error("Invalid account details.")
        return

    email = email.strip().lower()

    if not email or not password:
        auth_error("Please enter your email and password.")
        return

    if len(email) > 254 or len(password) > 256:
        auth_error("Invalid account details.")
        return

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        auth_error("Please enter a valid email address.")
        return

    if action == "signup":
        name = result.get("name", "")
        if not isinstance(name, str):
            auth_error("Invalid name.")
            return

        name = name.strip()
        if not name or len(name) > 80:
            auth_error("Please enter a valid name.")
            return

        if len(password) < 10:
            auth_error("Password must contain at least 10 characters.")
            return

        if not register(name, email, password):
            auth_error("An account with this email already exists.")
            return

    user = login(email, password)

    if not user:
        if action == "signup":
            auth_error("Account created. Please sign in.")
        else:
            auth_error("Incorrect email or password.")
        return

    st.session_state["vp_user"] = user
    st.session_state["vp_auth_error"] = ""
    st.session_state["vp_profile_open"] = False
    st.rerun()


def logout_user() -> None:
    """Clear the session and return to the public homepage."""
    for key in list(st.session_state.keys()):
        del st.session_state[key]

    st.session_state["vp_intro_complete"] = True
    st.rerun()


def render_dashboard() -> None:
    """Render the signed-in dashboard or the operator profile."""
    user = st.session_state.get("vp_user")
    if not user:
        st.stop()
        return

    layout.inject_theme_assets()

    if st.session_state.get("vp_profile_open"):
        profile_page()
        return

    try:
        check_connection()
    except (ConnectionError, RequestException) as error:
        st.error(f"VisionPulse backend unavailable. {error}")

        if st.button("Retry connection", type="primary"):
            st.rerun()

        st.stop()
        return

    active_page = layout.render_sidebar()
    layout.render_top_bar(active_page, user["name"], logout_user)

    renderer = PAGE_REGISTRY.get(active_page, overview.render)
    analysis.panel()
    renderer()


def main() -> None:
    """Show the intro and public website before entering the dashboard."""
    st.set_page_config(
        page_title="VisionPulse | Vision Studio",
        page_icon=":material/visibility:",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    initialize_session()

    if show_intro():
        return

    if not st.session_state.get("vp_user"):
        handle_authentication(render())
        return

    render_dashboard()


if __name__ == "__main__":
    try:
        main()
    except RequestException:
        st.error(
            "The local service could not complete this request. "
            "Check the backend."
        )
    except RuntimeError as error:
        st.warning(str(error))