"""Witness CLI — evidence-first QA automation with real desktop browsers."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

from .runner import WitnessRunner
from .spec import parse_spec, spec_example


def safe_resolve(user_path: str, base_dir: str = ".") -> Path:
    """Resolve path safely. Absolute paths are allowed; relative paths
    are resolved within base_dir and checked for traversal."""
    path = Path(user_path)
    if path.is_absolute():
        return path
    base = Path(base_dir).resolve()
    target = (base / path).resolve()
    if not str(target).startswith(str(base)):
        raise ValueError(f"Path traversal blocked: {user_path}")
    return target


def cmd_test(args):
    """Run a witness test spec."""
    spec_path = Path(args.spec)
    if not spec_path.exists():
        print(f"Error: spec file not found: {spec_path}")
        sys.exit(1)

    spec = parse_spec(str(spec_path))

    if args.output:
        run_dir = safe_resolve(args.output)
    else:
        run_dir = Path(tempfile.mkdtemp(prefix="witness-"))
    run_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(run_dir, 0o700)  # Owner-only permissions

    print(f"🧪 Witness: {spec.name}")
    print(f"   Target: {spec.target}")
    print(f"   Browser: {spec.browser}")
    print(f"   Steps: {len(spec.steps)}")
    print(f"   Output: {run_dir}")
    print()

    runner = WitnessRunner(spec, run_dir)
    result = runner.run()

    print()
    print(f"{'='*50}")
    print(f"  Results: {result.passed} passed, {result.failed} failed, {result.errors} errors")
    if result.video_path:
        print(f"  Video: {result.video_path}")
    print(f"  Run dir: {result.run_dir}")

    # Save results JSON
    results = {
        "spec": spec.name,
        "target": spec.target,
        "passed": result.passed,
        "failed": result.failed,
        "errors": result.errors,
        "video_path": result.video_path,
        "steps": [
            {
                "index": s.step_index,
                "type": s.step_type,
                "description": s.description,
                "status": s.status,
                "detail": s.detail[:200] if s.detail else "",  # Truncate details
                "timestamp": s.timestamp,
            }
            for s in result.steps
        ],
    }
    import json
    (run_dir / "results.json").write_text(json.dumps(results, indent=2))
    print(f"  Results JSON: {run_dir / 'results.json'}")

    if result.failed > 0 or result.errors > 0:
        sys.exit(1)


def cmd_init(args):
    """Generate an example witness spec."""
    path = safe_resolve(args.path or "witness.yaml")
    if path.exists() and not args.force:
        print(f"Error: {path} already exists. Use --force to overwrite.")
        sys.exit(1)
    path.write_text(spec_example())
    print(f"✅ Created {path}")


def main():
    parser = argparse.ArgumentParser(
        prog="witness",
        description="Evidence-first QA automation with real desktop browsers",
    )
    sub = parser.add_subparsers(dest="command")

    # witness test spec.yaml
    test_parser = sub.add_parser("test", help="Run a test spec")
    test_parser.add_argument("spec", help="Path to witness YAML spec")
    test_parser.add_argument("-o", "--output", help="Output directory for artifacts")
    test_parser.set_defaults(func=cmd_test)

    # witness init
    init_parser = sub.add_parser("init", help="Generate an example spec")
    init_parser.add_argument("path", nargs="?", default="witness.yaml", help="Output path")
    init_parser.add_argument("--force", action="store_true", help="Overwrite existing file")
    init_parser.set_defaults(func=cmd_init)

    # witness version
    sub.add_parser("version", help="Show version")

    args = parser.parse_args()

    if args.command == "version":
        from . import __version__
        print(f"witness v{__version__}")
    elif hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
