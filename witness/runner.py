"""Test runner — drives cua-driver via CLI to execute test steps."""

import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .spec import ActionStep, AssertStep, TestSpec


CUA_DRIVER = "cua-driver.exe" if sys.platform == "win32" else "cua-driver"


def cua_call(tool: str, args: dict) -> dict:
    """Call a cua-driver tool via CLI and return parsed JSON result."""
    payload = json.dumps(args)
    cmd = [CUA_DRIVER, "call", tool, payload]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"cua-driver {tool} failed: {result.stderr.strip()}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"raw": result.stdout}


@dataclass
class StepResult:
    step_index: int
    step_type: str  # "action" or "assert"
    description: str
    status: str  # "pass", "fail", "error"
    detail: str = ""
    screenshot_path: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class RunResult:
    spec_name: str
    target: str
    run_dir: Path
    steps: list[StepResult] = field(default_factory=list)
    video_path: Optional[str] = None
    passed: int = 0
    failed: int = 0
    errors: int = 0
    pid: Optional[int] = None
    window_id: Optional[int] = None


class WitnessRunner:
    """Executes a TestSpec against a real desktop browser via cua-driver."""

    def __init__(self, spec: TestSpec, run_dir: Path):
        self.spec = spec
        self.run_dir = run_dir
        self.pid: Optional[int] = None
        self.window_id: Optional[int] = None
        self.result = RunResult(spec_name=spec.name, target=spec.target, run_dir=run_dir)

    def run(self) -> RunResult:
        """Execute all steps and return results."""
        self._start_recording()
        try:
            self._launch_browser()
            self._execute_steps()
        finally:
            self._stop_recording()
        return self.result

    def _start_recording(self):
        rec_dir = str(self.run_dir / "trajectory")
        cua_call("start_recording", {"output_dir": rec_dir, "record_video": True})
        print(f"  📹 Recording → {rec_dir}")

    def _stop_recording(self):
        result = cua_call("stop_recording", {})
        if video := result.get("last_video_path") or result.get("structuredContent", {}).get("last_video_path"):
            self.result.video_path = video

    def _launch_browser(self):
        result = cua_call("launch_app", {"name": self.spec.browser.capitalize()})
        content = result.get("structuredContent", result)
        self.pid = content.get("pid")
        windows = content.get("windows", [])
        if windows:
            self.window_id = windows[0].get("window_id")
        print(f"  🌐 Launched {self.spec.browser} (pid={self.pid}, window={self.window_id})")

    def _capture(self) -> dict:
        """Capture current window state. Auto-refreshes window_id on failure."""
        try:
            result = cua_call("get_window_state", {
                "pid": self.pid,
                "window_id": self.window_id,
                "capture_mode": "ax"
            })
        except RuntimeError:
            # Window may have changed — refresh and retry
            self._refresh_window()
            result = cua_call("get_window_state", {
                "pid": self.pid,
                "window_id": self.window_id,
                "capture_mode": "ax"
            })
        return result.get("structuredContent", result)

    def _find_element(self, label_substring: str, role_hint: str = None) -> Optional[int]:
        """Find an element by label substring or role in the current window."""
        state = self._capture()
        elements = state.get("elements", [])
        label_lower = label_substring.lower()

        # First pass: exact label match
        for el in elements:
            if label_lower in (el.get("label") or "").lower():
                return el.get("element_index")

        # Second pass: role match (e.g., "checkbox")
        if role_hint:
            for el in elements:
                if role_hint.lower() == (el.get("role") or "").lower():
                    return el.get("element_index")

        # Third pass: find element near matching text (e.g., checkbox near "Buy groceries")
        if "near" in label_lower:
            target = label_lower.split("near")[-1].strip()
            for i, el in enumerate(elements):
                if target.lower() in (el.get("label") or "").lower():
                    # Found the text — find nearest clickable sibling
                    parent = el.get("parent_index")
                    for sibling in elements:
                        if sibling.get("parent_index") == parent and sibling.get("element_index") != el.get("element_index"):
                            role = (sibling.get("role") or "").lower()
                            if role in ("checkbox", "button", "hyperlink", "toggle"):
                                return sibling.get("element_index")

        return None

    def _execute_steps(self):
        for i, step in enumerate(self.spec.steps):
            print(f"  [{i+1}/{len(self.spec.steps)}] ", end="")
            if isinstance(step, ActionStep):
                sr = self._execute_action(i, step)
            elif isinstance(step, AssertStep):
                sr = self._execute_assert(i, step)
            else:
                sr = StepResult(i, "unknown", str(step)[:60], "error", "Unknown step type")
            self.result.steps.append(sr)
            if sr.status == "pass":
                print(f"✅ {sr.description}")
                self.result.passed += 1
            elif sr.status == "fail":
                print(f"❌ {sr.description} — {sr.detail}")
                self.result.failed += 1
            else:
                print(f"⚠️  {sr.description} — {sr.detail}")
                self.result.errors += 1

    def _execute_action(self, i: int, step: ActionStep) -> StepResult:
        try:
            if step.action == "navigate":
                return self._do_navigate(i, step)
            elif step.action == "type":
                return self._do_type(i, step)
            elif step.action == "click":
                return self._do_click(i, step)
            elif step.action == "press_key":
                return self._do_press_key(i, step)
            elif step.action == "wait":
                seconds = step.seconds or 1
                time.sleep(seconds)
                return StepResult(i, "action", f"Wait {seconds}s", "pass")
            elif step.action == "scroll":
                return self._do_scroll(i, step)
            else:
                return StepResult(i, "action", f"{step.action}", "error", f"Unknown action: {step.action}")
        except Exception as e:
            return StepResult(i, "action", f"{step.action} {step.target or ''}", "error", str(e))

    def _refresh_window(self):
        """Re-fetch window_id after navigation (Chrome creates new windows)."""
        result = cua_call("list_windows", {"pid": self.pid})
        windows = result.get("structuredContent", result).get("windows", []) or result.get("windows", [])
        if windows:
            self.window_id = windows[0].get("window_id")
            print(f"      window → {self.window_id}")

    def _do_navigate(self, i: int, step: ActionStep) -> StepResult:
        url = step.value or step.target
        # Set address bar value
        state = self._capture()
        addr_bar = None
        for el in state.get("elements", []):
            if "address" in (el.get("label") or "").lower() or "search" in (el.get("help") or "").lower():
                addr_bar = el.get("element_index")
                break
        if addr_bar:
            cua_call("set_value", {"pid": self.pid, "window_id": self.window_id, "element_index": addr_bar, "value": url})
        cua_call("press_key", {"pid": self.pid, "key": "return"})
        time.sleep(2)  # Wait for page load + new window
        self._refresh_window()
        return StepResult(i, "action", f"Navigate to {url}", "pass")

    def _do_type(self, i: int, step: ActionStep) -> StepResult:
        if step.target:
            el_idx = self._find_element(step.target)
            if el_idx is None:
                return StepResult(i, "action", f"Type '{step.value}' into '{step.target}'", "error", "Element not found")
            cua_call("set_value", {"pid": self.pid, "window_id": self.window_id, "element_index": el_idx, "value": step.value or ""})
        return StepResult(i, "action", f"Type '{step.value}' into '{step.target}'", "pass")

    def _do_click(self, i: int, step: ActionStep) -> StepResult:
        if step.target:
            el_idx = self._find_element(step.target)
            if el_idx is None:
                return StepResult(i, "action", f"Click '{step.target}'", "error", "Element not found")
            cua_call("click", {"pid": self.pid, "window_id": self.window_id, "element_index": el_idx})
        time.sleep(0.5)
        return StepResult(i, "action", f"Click '{step.target}'", "pass")

    def _do_press_key(self, i: int, step: ActionStep) -> StepResult:
        cua_call("press_key", {"pid": self.pid, "key": step.key or "return"})
        time.sleep(0.3)
        return StepResult(i, "action", f"Press '{step.key}'", "pass")

    def _do_scroll(self, i: int, step: ActionStep) -> StepResult:
        direction = step.value or "down"
        amount = int(step.seconds or 3)
        cua_call("scroll", {"pid": self.pid, "direction": direction, "amount": amount})
        return StepResult(i, "action", f"Scroll {direction} x{amount}", "pass")

    def _execute_assert(self, i: int, step: AssertStep) -> StepResult:
        state = self._capture()
        # Build a text blob from all element labels
        all_text = " ".join(
            el.get("label") or "" for el in state.get("elements", [])
        ).lower()
        all_text += " " + (state.get("tree_markdown") or "").lower()

        # Also check URL
        doc_url = ""
        for el in state.get("elements", []):
            if el.get("role") == "Document":
                doc_url = (el.get("label") or "").lower()
                break

        checks = []

        if step.text_contains:
            ok = step.text_contains.lower() in all_text
            if step.text_contains_alt:
                ok = ok or step.text_contains_alt.lower() in all_text
            checks.append((f"text contains '{step.text_contains}'", ok))

        if step.text_not_contains:
            ok = step.text_not_contains.lower() not in all_text
            checks.append((f"text not contains '{step.text_not_contains}'", ok))

        if step.element_visible:
            ok = step.element_visible.lower() in all_text
            checks.append((f"element '{step.element_visible}' visible", ok))

        if step.element_not_visible:
            ok = step.element_not_visible.lower() not in all_text
            checks.append((f"element '{step.element_not_visible}' not visible", ok))

        if step.url_contains:
            ok = step.url_contains.lower() in doc_url
            checks.append((f"url contains '{step.url_contains}'", ok))

        if not checks:
            return StepResult(i, "assert", "No assertion conditions", "error", "Empty assert step")

        failures = [desc for desc, ok in checks if not ok]
        if failures:
            return StepResult(i, "assert", ", ".join(failures), "fail", "; ".join(failures))
        return StepResult(i, "assert", ", ".join(desc for desc, _ in checks), "pass")
