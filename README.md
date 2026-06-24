# witness

**Evidence-first QA automation with real desktop browsers.**

Witness drives your real Chrome (not headless Playwright) through test flows, captures video evidence, and reports pass/fail — all from a simple YAML spec.

```
$ witness test spec.yaml

🧪 Witness: TodoMVC QA
   Target: https://todomvc.com/examples/react/dist/
   Browser: chrome
   Steps: 8

  📹 Recording → /tmp/witness-xxx/trajectory
  🌐 Launched chrome (pid=8452)
  [1/8] ✅ Navigate to https://todomvc.com/examples/react/dist/
  [2/8] ✅ Type 'Buy groceries' into 'New Todo Input'
  [3/8] ✅ Press 'enter'
  [4/8] ✅ Wait 1.0s
  [5/8] ✅ text contains 'Buy groceries'
  [6/8] ✅ Click 'checkbox near Buy groceries'
  [7/8] ✅ Wait 1.0s
  [8/8] ✅ text contains '0 items left!'

==================================================
  Results: 8 passed, 0 failed, 0 errors
  Video: /tmp/witness-xxx/trajectory/recording.mp4
  Results JSON: /tmp/witness-xxx/results.json
```

## Why witness?

| | Playwright | Selenium | Canary | **witness** |
|---|---|---|---|---|
| Real desktop browser | ❌ Headless proxy | ❌ Headless proxy | ❌ Playwright Chromium | ✅ **Your actual Chrome** |
| Cross-platform | ✅ | ✅ | ✅ | ✅ Win/Mac/Linux |
| Video evidence | ❌ | ❌ | ✅ | ✅ **Built-in** |
| Element finding | CSS selectors | XPath/CSS | CSS selectors | ✅ **Natural language** ("checkbox near Buy groceries") |
| Background execution | ❌ Steals focus | ❌ Steals focus | ✅ | ✅ **No focus steal** |
| Open source | ✅ | ✅ | ✅ MIT | ✅ MIT |

## Install

```bash
# Prerequisites
# 1. Install cua-driver: https://github.com/trycua/cua
# 2. Python 3.10+

pip install witness
```

## Quick start

```bash
# Generate example spec
witness init

# Run it
witness test witness.yaml
```

## Test spec format

```yaml
name: "My QA Flow"
target: https://myapp.com
browser: chrome
steps:
  - action: navigate
    value: https://myapp.com/login

  - action: type
    target: "Email"
    value: "test@example.com"

  - action: type
    target: "Password"
    value: "hunter2"

  - action: click
    target: "Sign In"

  - wait: 2

  - assert:
      text_contains: "Welcome back"
      url_contains: "/dashboard"
```

### Action types

| Action | Description | Example |
|--------|-------------|---------|
| `navigate` | Go to URL | `action: navigate` + `value: https://...` |
| `type` | Type into element | `action: type` + `target: "Email"` + `value: "text"` |
| `click` | Click element | `action: click` + `target: "Submit"` |
| `press_key` | Press keyboard key | `action: press_key` + `key: enter` |
| `wait` | Wait N seconds | `wait: 2` |
| `scroll` | Scroll direction | `action: scroll` + `value: down` |

### Assertions

| Assertion | Description |
|-----------|-------------|
| `text_contains` | Text is visible on page |
| `text_contains_alt` | Alternative text (OR) |
| `text_not_contains` | Text is NOT visible |
| `element_visible` | Element is in DOM |
| `element_not_visible` | Element is NOT in DOM |
| `url_contains` | URL matches substring |

### Element targeting

Witness uses natural language element descriptions, not CSS selectors:

- **By label:** `target: "Email"` finds the input labeled "Email"
- **By role:** `target: "checkbox"` finds the first checkbox
- **By proximity:** `target: "checkbox near Buy groceries"` finds the checkbox closest to "Buy groceries" text

## How it works

Witness shells out to [cua-driver](https://github.com/trycua/cua) for real desktop automation:

1. Launches Chrome via `cua-driver launch_app` (background, no focus steal)
2. Interacts via UIA element-indexed clicks and ValuePattern sets
3. Verifies state by walking the accessibility tree
4. Records full video + per-step screenshots via `cua-driver` trajectory recording
5. Reports structured pass/fail in `results.json`

No headless browser abstractions. No CSS selector fragility. Your actual Chrome, with your extensions, cookies, and auth.

## Artifacts

Each run produces:

```
run-dir/
├── results.json           # Structured pass/fail per step
├── trajectory/
│   ├── recording.mp4      # Full-session video
│   ├── turn-00001/        # Per-step screenshots + state
│   ├── turn-00002/
│   └── ...
```

## Roadmap

- [ ] `/verify` — claim verification with CONFIRMED/REFUTED/INCONCLUSIVE
- [ ] `/demo` — polished PR demo videos with Remotion
- [ ] `report.html` — self-contained Canary-style report
- [ ] CDP integration — network HAR + console logs
- [ ] Playwright script output — convert trajectories to CI-ready scripts
- [ ] Multi-target — test dev + staging + prod from one spec
- [ ] Cross-browser — Firefox, Edge, Brave

## License

MIT — built on [cua-driver](https://github.com/trycua/cua) and inspired by [Canary](https://github.com/wizenheimer/canary) and [Factory droid-control](https://github.com/Factory-AI/factory-plugins/tree/master/plugins/droid-control).
