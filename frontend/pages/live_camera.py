"""Dashboard view for the annotated phone camera."""

from __future__ import annotations

import os
import re
from html import escape
from uuid import uuid4

import streamlit as st
import streamlit.components.v1 as components
from requests import RequestException

from frontend.api import call
from frontend.ui import layout, navigation


API_ERRORS = (RequestException, ConnectionError, RuntimeError)
STREAM_PATH = re.compile(r"/live-camera/[A-Za-z0-9_-]{32}")


def _show_video(stream_path: str) -> None:
    port = int(os.getenv("VISIONPULSE_PORT", "8765"))
    url = escape(f"http://127.0.0.1:{port}{stream_path}", quote=True)

    components.html(
        f"""
        <style>
          html, body {{
            height: 100%;
            margin: 0;
            overflow: hidden;
            background: #0a0909;
            color: #f5e6d6;
            font: 14px system-ui, sans-serif;
          }}

          img {{
            display: block;
            width: 100%;
            height: 100%;
            object-fit: contain;
          }}

          #message {{
            position: absolute;
            inset: 0;
            display: grid;
            place-content: center;
            padding: 24px;
            text-align: center;
            pointer-events: none;
            background: radial-gradient(ellipse at center, #2c211b, #0a0909 72%);
          }}

          #message[hidden] {{
            display: none;
          }}
        </style>

        <img id="camera" alt="Live camera footage with detection overlays">
        <div id="message" role="status">Connecting to the phone camera…</div>

        <script>
          const camera = document.getElementById("camera");
          const message = document.getElementById("message");

          camera.addEventListener("load", () => {{
            message.hidden = true;
          }});

          camera.addEventListener("error", () => {{
            message.textContent =
              "Feed disconnected. Stop and start the camera to reconnect.";
            message.hidden = false;
          }});

          camera.src = "{url}";
          window.addEventListener("pagehide", () => camera.removeAttribute("src"));
        </script>
        """,
        height=490,
    )


@st.fragment(run_every=2.0)
def _camera_status(owner: str) -> None:
    try:
        status = call("live_camera.frame", owner)
    except API_ERRORS:
        st.warning("Couldn’t check camera status.")
        return

    if status.get("ok"):
        st.success("Camera session active")
    else:
        st.warning(
            status.get("message") or "Session ended. Stop and restart the camera."
        )


def _stop_camera(owner: str) -> None:
    try:
        call("live_camera.stop", owner)
    except API_ERRORS:
        st.session_state["vp_live_notice"] = (
            "We couldn’t confirm Stop. The backend session will expire "
            "after the viewer disconnects."
        )

    st.session_state.pop("vp_live_stream_path", None)
    st.rerun()


def render() -> None:
    layout.render_page_header(
        "Live Camera",
        "View your phone feed with tracked objects, activity labels, and possible events.",
        status_label="Local phone camera",
        status_type="gold",
    )

    if "vp_live_owner" not in st.session_state:
        st.session_state["vp_live_owner"] = uuid4().hex

    owner = st.session_state["vp_live_owner"]
    stream_path = st.session_state.get("vp_live_stream_path", "")
    running = (
        isinstance(stream_path, str)
        and STREAM_PATH.fullmatch(stream_path) is not None
    )

    notice = st.session_state.pop("vp_live_notice", "")
    if notice:
        st.warning(notice)

    feed, controls = st.columns([2.7, 1], gap="medium")

    with feed:
        with st.container(border=True, key="vp_live_stage"):
            st.subheader("Camera preview")

            if running:
                _show_video(stream_path)
            else:
                st.markdown(
                    """
                    <div class="vp-live-idle">
                        <strong>Camera is stopped</strong>
                        <span>Start the camera to see the annotated feed here.</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with controls:
        with st.container(border=True, key="vp_live_controls"):
            st.subheader("Camera controls")

            if running:
                _camera_status(owner)

                if st.button(
                    "Stop camera",
                    icon=":material/stop_circle:",
                    use_container_width=True,
                    key="vp_live_stop",
                ):
                    _stop_camera(owner)
                    return
            else:
                st.caption("Start IP Webcam on your phone before connecting.")

                if st.button(
                    "Start camera",
                    type="primary",
                    icon=":material/videocam:",
                    use_container_width=True,
                    key="vp_live_start",
                ):
                    try:
                        result = call("live_camera.start", owner)
                    except API_ERRORS:
                        st.error(
                            "Couldn’t reach the live camera service. "
                            "Check the backend terminal."
                        )
                        return

                    if not result.get("ok"):
                        st.error(result.get("message") or "The camera could not start.")
                        return

                    path = result.get("stream_path")
                    if not isinstance(path, str) or not STREAM_PATH.fullmatch(path):
                        st.error(
                            "The backend did not return an annotated stream. "
                            "Check which backend version is running."
                        )
                        return

                    st.session_state["vp_live_stream_path"] = path
                    st.rerun()
                    return

            st.caption(
                "Possible events are signals for review. Activity labels are estimates."
            )

        if not running:
            with st.container(border=True, key="vp_live_review"):
                st.subheader("Review a saved clip")
                st.caption("Compare original and analyzed footage in CCTV Monitoring.")

                if st.button(
                    "Open CCTV Monitoring",
                    use_container_width=True,
                    key="vp_live_to_monitoring",
                ):
                    navigation.set_page("CCTV Monitoring")
                    st.rerun()