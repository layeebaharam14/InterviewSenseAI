"""Strict browser + hardware camera/microphone permission gate for HR and Technical interviews.

Uses Streamlit's native bidirectional ``st.components.v2.component`` so Python
genuinely awaits ``navigator.mediaDevices.getUserMedia({ video: true, audio: true })``
before showing any interview question, starting any timer, or beginning recording.

State contract per mode (``"hr"`` or ``"technical"``):
- ``_{mode}_perm_state``: ``"pending"`` | ``"granted"`` | ``"denied"`` | ``"unavailable"`` | ``"error"``
- ``_{mode}_perm_attempt``: monotonically increasing attempt counter (forces fresh prompt on Retry)
- ``_{mode}_perm_message``: human-readable status/error message for the user
- ``_{mode}_perm_verified_once``: guards against duplicate startup on reruns

All acquired browser media tracks are stopped immediately after verification
(and also on unmount/cancel) so Python OpenCV and PyAudio can acquire the
devices cleanly without lock contention.
"""

from __future__ import annotations

import time
from typing import Any, Literal, Optional

import speech_recognition as sr
import streamlit as st
import streamlit.components.v2 as st_v2

from src.interviewsense.utils.styling import scroll_to_top

InterviewMode = Literal["hr", "technical"]

_PERM_HTML = """<div class="is-perm-bridge" aria-hidden="true"></div>"""

_PERM_CSS = """
.is-perm-bridge {
    display: none;
    width: 0;
    height: 0;
    margin: 0;
    padding: 0;
}
"""

_PERM_JS = r"""
export default function(component) {
    const { setTriggerValue, parentElement, data } = component;
    const attempt = (data && typeof data.attempt === "number") ? data.attempt : 0;

    if (parentElement.__isPermAttempt === attempt) {
        return;
    }
    parentElement.__isPermAttempt = attempt;

    let cancelled = false;
    let activeStream = null;

    const stopTracks = (stream) => {
        if (!stream || typeof stream.getTracks !== "function") {
            return;
        }
        try {
            stream.getTracks().forEach((track) => {
                try { track.stop(); } catch (e) {}
            });
        } catch (e) {}
    };

    const emit = (payload) => {
        if (cancelled) {
            return;
        }
        try {
            setTriggerValue("result", payload);
        } catch (e) {}
    };

    const queryState = async (name) => {
        try {
            if (!navigator.permissions || typeof navigator.permissions.query !== "function") {
                return "unknown";
            }
            const res = await navigator.permissions.query({ name });
            return res && res.state ? String(res.state) : "unknown";
        } catch (e) {
            return "unknown";
        }
    };

    const runPermissionCheck = async () => {
        if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
            emit({
                status: "unavailable",
                video_ok: false,
                audio_ok: false,
                error_name: "MediaDevicesUnavailable",
                message: "Your browser does not support camera and microphone access on this page. Please use a modern browser over localhost or HTTPS.",
            });
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
            activeStream = stream;

            const liveVideo = stream.getVideoTracks().some((t) => t.readyState === "live");
            const liveAudio = stream.getAudioTracks().some((t) => t.readyState === "live");

            // Release browser tracks immediately so OpenCV / PyAudio can open hardware without lock conflicts.
            stopTracks(stream);
            activeStream = null;

            if (cancelled) {
                return;
            }

            if (liveVideo && liveAudio) {
                emit({
                    status: "granted",
                    video_ok: true,
                    audio_ok: true,
                    error_name: "",
                    message: "",
                });
            } else {
                const missing = [];
                if (!liveVideo) missing.push("camera");
                if (!liveAudio) missing.push("microphone");
                emit({
                    status: "unavailable",
                    video_ok: liveVideo,
                    audio_ok: liveAudio,
                    error_name: "MissingLiveTrack",
                    message: "Required " + missing.join(" and ") + " stream could not be acquired. Please check your devices and retry.",
                });
            }
        } catch (err) {
            if (activeStream) {
                stopTracks(activeStream);
                activeStream = null;
            }
            if (cancelled) {
                return;
            }

            const errName = (err && err.name) ? String(err.name) : "UnknownError";
            const errMsg = (err && err.message) ? String(err.message).toLowerCase() : "";
            const camState = await queryState("camera");
            const micState = await queryState("microphone");

            if (errName === "NotAllowedError" || errName === "PermissionDeniedError") {
                const camDenied = camState === "denied";
                const micDenied = micState === "denied";
                const dismissed = errMsg.includes("dismiss") || (!camDenied && !micDenied && (camState === "prompt" || micState === "prompt"));

                if (dismissed) {
                    emit({
                        status: "pending",
                        video_ok: camState === "granted",
                        audio_ok: micState === "granted",
                        error_name: "PermissionDismissed",
                        message: "Permission prompt was dismissed or is still pending. Please allow both camera and microphone access to start the interview.",
                    });
                    return;
                }

                const deniedItems = [];
                if (camDenied) deniedItems.push("camera");
                if (micDenied) deniedItems.push("microphone");
                const target = deniedItems.length > 0 ? deniedItems.join(" and ") : "camera and microphone";
                emit({
                    status: "denied",
                    video_ok: camState === "granted",
                    audio_ok: micState === "granted",
                    error_name: errName,
                    message: "Permission denied for " + target + ". Please enable access in your browser site settings and click Retry Access Check.",
                });
                return;
            }

            if (errName === "NotFoundError" || errName === "DevicesNotFoundError") {
                emit({
                    status: "unavailable",
                    video_ok: false,
                    audio_ok: false,
                    error_name: errName,
                    message: "Required camera or microphone was not found. Connect both devices and click Retry Access Check.",
                });
                return;
            }

            if (errName === "NotReadableError" || errName === "TrackStartError") {
                emit({
                    status: "unavailable",
                    video_ok: false,
                    audio_ok: false,
                    error_name: errName,
                    message: "Camera or microphone is currently in use by another application or could not be opened. Close other apps using them and retry.",
                });
                return;
            }

            emit({
                status: "error",
                video_ok: false,
                audio_ok: false,
                error_name: errName,
                message: "Could not acquire camera and microphone permissions (" + errName + "). Please check your device settings and retry.",
            });
        }
    };

    runPermissionCheck();

    return () => {
        cancelled = true;
        if (activeStream) {
            stopTracks(activeStream);
            activeStream = null;
        }
    };
}
"""

_MEDIA_PERM_COMPONENT = st_v2.component(
    "interviewsense_media_permission_gate",
    html=_PERM_HTML,
    css=_PERM_CSS,
    js=_PERM_JS,
    isolate_styles=True,
)


def permission_state_keys(mode: InterviewMode) -> tuple[str, str, str, str]:
    """Return the session-state keys used to manage permissions for ``mode``."""
    return (
        f"_{mode}_perm_state",
        f"_{mode}_perm_attempt",
        f"_{mode}_perm_message",
        f"_{mode}_perm_verified_once",
    )


def reset_permission_state(mode: InterviewMode) -> None:
    """Reset transient permission-gate state for ``mode`` so the next run prompts cleanly."""
    state_key, attempt_key, msg_key, once_key = permission_state_keys(mode)
    st.session_state[state_key] = "pending"
    st.session_state[attempt_key] = int(st.session_state.get(attempt_key, 0)) + 1
    st.session_state[msg_key] = ""
    st.session_state[once_key] = False


def verify_python_hardware_access() -> tuple[bool, bool]:
    """Verify server-side webcam and microphone can actually be opened and released."""
    from src.interviewsense.core.app_helpers import get_camera

    cam_ready = False
    mic_ready = False

    test_cap = None
    try:
        test_cap = get_camera()
        if test_cap is not None:
            ret, _ = test_cap.read()
            if ret:
                cam_ready = True
    except Exception:
        cam_ready = False
    finally:
        if test_cap is not None:
            try:
                test_cap.release()
            except Exception:
                pass

    try:
        with sr.Microphone() as _source:
            mic_ready = True
    except Exception:
        mic_ready = False

    return cam_ready, mic_ready


def _describe_missing_hardware(cam_ready: bool, mic_ready: bool) -> str:
    if not cam_ready and not mic_ready:
        return "Camera and microphone could not be accessed or are currently in use."
    if not cam_ready:
        return "Camera could not be accessed or is currently in use."
    return "Microphone could not be accessed or is currently in use."


def render_permission_gate(
    mode: InterviewMode,
    verified_key: str,
    exit_page: str,
    *,
    exit_label: str = "← Back",
    title: str = "📹 Camera & Microphone Verification",
    subtitle: Optional[str] = None,
) -> bool:
    """Gate interview startup behind real browser + hardware permissions.

    Returns ``True`` strictly when all required permissions are granted and
    verified. Otherwise renders the verification screen and returns ``False``
    so callers must stop before displaying questions, timers, or recording.
    """
    if st.session_state.get(verified_key, False) is True:
        return True

    state_key, attempt_key, msg_key, once_key = permission_state_keys(mode)
    if state_key not in st.session_state:
        st.session_state[state_key] = "pending"
    if attempt_key not in st.session_state:
        st.session_state[attempt_key] = 0
    if msg_key not in st.session_state:
        st.session_state[msg_key] = ""
    if once_key not in st.session_state:
        st.session_state[once_key] = False

    default_subtitle = (
        "Verifying your camera and microphone readiness for the live technical interview."
        if mode == "technical"
        else "Verifying your camera and microphone readiness for the live HR mock interview."
    )

    st.markdown('<div class="page-section" style="padding-top: 0.2rem;">', unsafe_allow_html=True)
    st.title(title)
    st.subheader(subtitle or default_subtitle)

    attempt = int(st.session_state[attempt_key])
    perm_state = str(st.session_state[state_key])
    perm_message = str(st.session_state[msg_key])

    # Mount the browser permission component only while waiting for a fresh result.
    if perm_state == "pending":
        comp_result: Any = _MEDIA_PERM_COMPONENT(
            key=f"is_media_perm_{mode}_{attempt}",
            data={"attempt": attempt, "mode": mode},
        )
        payload = comp_result.get("result") if isinstance(comp_result, dict) else getattr(comp_result, "result", None)
        if isinstance(payload, dict):
            reported_status = str(payload.get("status") or "error")
            video_ok = payload.get("video_ok") is True
            audio_ok = payload.get("audio_ok") is True
            reported_msg = str(payload.get("message") or "").strip()

            if reported_status == "granted" and video_ok and audio_ok:
                st.session_state[state_key] = "granted"
                st.session_state[msg_key] = ""
                perm_state = "granted"
            elif reported_status == "pending":
                st.session_state[state_key] = "pending"
                st.session_state[msg_key] = reported_msg or (
                    "Waiting for your camera and microphone permissions..."
                )
                perm_state = "pending"
                perm_message = st.session_state[msg_key]
            elif reported_status in ("denied", "unavailable", "error"):
                st.session_state[state_key] = reported_status
                st.session_state[msg_key] = reported_msg or (
                    "Camera and microphone permissions are required to start the interview."
                )
                perm_state = reported_status
                perm_message = st.session_state[msg_key]
            else:
                st.session_state[state_key] = "error"
                st.session_state[msg_key] = (
                    "Could not verify camera and microphone permissions. Please retry."
                )
                perm_state = "error"
                perm_message = st.session_state[msg_key]

    if perm_state == "granted":
        # Prevent duplicate hardware checks/startup during overlapping reruns.
        if st.session_state.get(once_key, False):
            st.markdown("</div>", unsafe_allow_html=True)
            return False

        with st.spinner("Testing camera and microphone hardware..."):
            cam_ready, mic_ready = verify_python_hardware_access()

        if cam_ready and mic_ready:
            st.session_state[once_key] = True
            st.session_state[verified_key] = True
            st.session_state[state_key] = "pending"
            st.session_state[msg_key] = ""
            st.success("✅ Camera and Microphone Ready! Proceeding to interview...")
            time.sleep(0.6)
            scroll_to_top()
            st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)
            return False

        # Hardware failed after browser permission — do NOT start the interview!
        st.session_state[verified_key] = False
        st.session_state[state_key] = "unavailable"
        st.session_state[msg_key] = _describe_missing_hardware(cam_ready, mic_ready)
        perm_state = "unavailable"
        perm_message = st.session_state[msg_key]

    if perm_state == "pending":
        info_text = perm_message or (
            "Waiting for your camera and microphone permissions... "
            "Please click **Allow** in your browser prompt to start the interview."
        )
        st.info(f"⏳ {info_text}")
    else:
        st.error(f"❌ {perm_message}")

    c_retry, c_exit = st.columns(2)
    with c_retry:
        if st.button(
            "🔄 Retry Access Check",
            key=f"btn_retry_{mode}_hw",
            type="primary",
            width="stretch",
        ):
            reset_permission_state(mode)
            st.rerun()
    with c_exit:
        if st.button(
            exit_label,
            key=f"btn_exit_{mode}_hw",
            type="secondary",
            width="stretch",
        ):
            reset_permission_state(mode)
            st.session_state[verified_key] = False
            st.session_state.current_page = exit_page
            scroll_to_top()
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)
    return False
