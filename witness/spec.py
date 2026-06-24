"""YAML test spec parser and validator."""

import yaml
from dataclasses import dataclass, field
from typing import Optional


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


def parse_spec(path: str) -> TestSpec:
    """Parse a witness test spec from YAML file."""
    with open(path) as f:
        data = yaml.safe_load(f)

    spec = TestSpec(
        name=data["name"],
        target=data["target"],
        browser=data.get("browser", "chrome"),
    )

    for step_data in data.get("steps", []):
        if "assert" in step_data:
            a = step_data["assert"]
            spec.steps.append(AssertStep(
                text_contains=a.get("text_contains"),
                text_contains_alt=a.get("text_contains_alt"),
                text_not_contains=a.get("text_not_contains"),
                element_visible=a.get("element_visible"),
                element_not_visible=a.get("element_not_visible"),
                url_contains=a.get("url_contains"),
                title_contains=a.get("title_contains"),
            ))
        elif "action" in step_data:
            a = step_data["action"]
            # Handle shorthand: action: type, target: ..., value: ...
            if isinstance(a, str):
                spec.steps.append(ActionStep(
                    action=a,
                    target=step_data.get("target"),
                    value=step_data.get("value"),
                    key=step_data.get("key"),
                    seconds=step_data.get("wait"),
                ))
            else:
                spec.steps.append(ActionStep(**a))
        else:
            # Bare action: type, click, etc — try to guess from keys
            action = step_data.get("type") or step_data.get("click") or step_data.get("press") or step_data.get("navigate") or step_data.get("wait")
            if action:
                if step_data.get("type"):
                    spec.steps.append(ActionStep(action="type", value=step_data["type"], target=step_data.get("target")))
                elif step_data.get("navigate"):
                    spec.steps.append(ActionStep(action="navigate", value=step_data["navigate"]))
                elif step_data.get("press"):
                    spec.steps.append(ActionStep(action="press_key", key=step_data["press"]))
                elif step_data.get("wait"):
                    spec.steps.append(ActionStep(action="wait", seconds=float(step_data["wait"])))
                elif step_data.get("click"):
                    spec.steps.append(ActionStep(action="click", target=step_data["click"]))

    return spec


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
