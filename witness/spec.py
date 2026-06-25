"""YAML test spec parser and validator."""

import yaml
from dataclasses import dataclass, field
from typing import Optional

MAX_NAME_LENGTH = 200
MAX_TARGET_LENGTH = 2000
MAX_STEP_STRING_LENGTH = 500
MAX_STEPS = 200

ALLOWED_ACTIONS = {"navigate", "type", "click", "press_key", "wait", "scroll"}
ALLOWED_BROWSERS = {"chrome", "brave", "edge", "firefox"}


@dataclass
class AssertStep:
    text_contains: Optional[str] = None
    text_contains_alt: Optional[str] = None  # alternative match (OR logic)
    text_not_contains: Optional[str] = None
    element_visible: Optional[str] = None
    element_not_visible: Optional[str] = None
    url_contains: Optional[str] = None
    title_contains: Optional[str] = None


@dataclass
class ActionStep:
    action: str  # launch, navigate, type, click, press_key, wait, scroll
    target: Optional[str] = None  # element label or URL
    value: Optional[str] = None
    key: Optional[str] = None
    seconds: Optional[float] = None


@dataclass
class TestSpec:
    name: str
    target: str  # URL or app name
    browser: str = "chrome"
    steps: list = field(default_factory=list)  # ActionStep | AssertStep


def validate_spec(data: dict) -> dict:
    """Validate YAML structure — type checks, length limits, required fields.

    Raises ValueError on any validation failure.
    """
    if not isinstance(data, dict):
        raise ValueError("YAML root must be an object/mapping")

    for field in ("name", "target"):
        if field not in data:
            raise ValueError(f"Missing required field: '{field}'")
        if not isinstance(data[field], str):
            raise ValueError(f"'{field}' must be a string")

    if len(data["name"]) > MAX_NAME_LENGTH:
        raise ValueError(f"Name too long: {len(data['name'])} chars (max {MAX_NAME_LENGTH})")

    if len(data["target"]) > MAX_TARGET_LENGTH:
        raise ValueError(f"Target too long: {len(data['target'])} chars (max {MAX_TARGET_LENGTH})")

    browser = data.get("browser", "chrome")
    if not isinstance(browser, str) or browser.lower() not in ALLOWED_BROWSERS:
        raise ValueError(f"Invalid browser: {browser}. Allowed: {ALLOWED_BROWSERS}")

    steps = data.get("steps")
    if steps is not None:
        if not isinstance(steps, list):
            raise ValueError("'steps' must be a list")
        if len(steps) > MAX_STEPS:
            raise ValueError(f"Too many steps: {len(steps)} (max {MAX_STEPS})")

    return data


def parse_spec(path: str) -> TestSpec:
    """Parse a witness test spec from YAML file with validation."""
    with open(path) as f:
        data = yaml.safe_load(f)

    data = validate_spec(data)

    spec = TestSpec(
        name=data["name"],
        target=data["target"],
        browser=data.get("browser", "chrome").lower(),
    )

    for step_data in data.get("steps", []):
        if not isinstance(step_data, dict):
            raise ValueError(f"Each step must be a mapping, got: {type(step_data)}")

        if "assert" in step_data:
            a = step_data["assert"]
            if not isinstance(a, dict):
                raise ValueError("'assert' must be a mapping")
            spec.steps.append(AssertStep(
                text_contains=_safe_str(a.get("text_contains")),
                text_contains_alt=_safe_str(a.get("text_contains_alt")),
                text_not_contains=_safe_str(a.get("text_not_contains")),
                element_visible=_safe_str(a.get("element_visible")),
                element_not_visible=_safe_str(a.get("element_not_visible")),
                url_contains=_safe_str(a.get("url_contains")),
                title_contains=_safe_str(a.get("title_contains")),
            ))
        elif "action" in step_data:
            a = step_data["action"]
            if isinstance(a, str):
                if a not in ALLOWED_ACTIONS:
                    raise ValueError(f"Unknown action: {a}")
                spec.steps.append(ActionStep(
                    action=a,
                    target=_safe_str(step_data.get("target")),
                    value=_safe_str(step_data.get("value")),
                    key=_safe_str(step_data.get("key")),
                    seconds=_safe_float(step_data.get("wait")),
                ))
            elif isinstance(a, dict):
                a = dict(a)
                action_name = a.get("action", "")
                if action_name not in ALLOWED_ACTIONS:
                    raise ValueError(f"Unknown action: {action_name}")
                spec.steps.append(ActionStep(**{
                    k: _safe_str(v) if k in ("action", "target", "value", "key") else v
                    for k, v in a.items()
                }))
            else:
                raise ValueError(f"Invalid action format: {type(a)}")
        else:
            # Bare action shorthand: type: "foo", click: "bar"
            for action_name in ALLOWED_ACTIONS:
                if action_name in step_data:
                    val = step_data[action_name]
                    spec.steps.append(ActionStep(
                        action=action_name,
                        value=_safe_str(val) if action_name in ("type", "navigate") else None,
                        target=_safe_str(val) if action_name == "click" else None,
                        key=_safe_str(val) if action_name == "press_key" else None,
                        seconds=_safe_float(val) if action_name == "wait" else None,
                    ))
                    break

    return spec


def _safe_str(val) -> Optional[str]:
    """Return string if valid, None otherwise. Blocks non-string types."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return str(val)
    if not isinstance(val, str):
        return None
    if len(val) > MAX_STEP_STRING_LENGTH:
        raise ValueError(f"String too long: {len(val)} chars (max {MAX_STEP_STRING_LENGTH})")
    return val


def _safe_float(val) -> Optional[float]:
    """Return float if valid, None otherwise."""
    if val is None:
        return None
    try:
        f = float(val)
        if f < 0 or f > 60:
            return None
        return f
    except (TypeError, ValueError):
        return None


def spec_example() -> str:
    """Return an example YAML test spec."""
    return """name: "TodoMVC QA"
target: https://todomvc.com/examples/react/dist/
browser: chrome
steps:
  - action: navigate
    value: https://todomvc.com/examples/react/dist/
  - action: type
    target: "New Todo Input"
    value: "Buy groceries"
  - action: press_key
    key: enter
  - wait: 1
  - assert:
      text_contains: "Buy groceries"
      text_contains_alt: "1 item left!"
  - action: click
    target: "checkbox near Buy groceries"
  - wait: 1
  - assert:
      text_contains: "0 items left!"
      text_contains_alt: "Clear completed"
"""
