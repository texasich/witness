[**Witness**](https://github.com/texasich/witness) — an open-source QA tool that drives real Chrome through test flows, records video evidence, and reports pass/fail.

Built in response to your tweet asking for an "OpenDevin for autonomous QA."

## How it works

```
pip install git+https://github.com/texasich/witness.git
witness init
witness test witness.yaml
```

## Test spec (TodoMVC — 8/8 passed)

```yaml
name: "TodoMVC QA"
target: https://todomvc.com/examples/react/dist/
browser: chrome
steps:
  - action: type
    target: "New Todo Input"
    value: "Buy groceries"
  - action: press_key
    key: enter
  - assert:
      text_contains: "Buy groceries"
  - action: click
    target: "checkbox near Buy groceries"
  - assert:
      text_contains: "0 items left!"
```

## Key differences

- **Real Chrome** — your actual browser, not headless proxy
- **Background execution** — no focus steal
- **Natural language targeting** — "checkbox near Buy groceries" instead of CSS
- **Video evidence** — automatic on every run
- **Cross-platform** — Windows, macOS, Linux via cua-driver

## Witness + Executor

Witness could use Executor as its tool backend for API/GraphQL/MCP calls during test flows.

## Status

- Working end-to-end (MIT license)
- Repo: https://github.com/texasich/witness

Would love your feedback — happy to jump on a call.
