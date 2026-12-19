"""Windows-only entry point. Distinguish a hook decision from a Python startup error."""
from pathlib import Path
import runpy
import sys


def main() -> int:
    # Only a handler can send the private refusal signal (12) to the batch file.
    # In particular, CPython itself can exit 2 when a file cannot be opened.
    handlers = ("contract_gate.py", "raw_guard.py", "audit_on_write.py", "finish_check.py")
    if len(sys.argv) != 2 or sys.argv[1] not in handlers:
        return 3
    target = Path(__file__).with_name(sys.argv[1])
    sys.argv = [str(target)]
    try:
        if not target.is_file():
            return 3
        runpy.run_path(str(target), run_name="__main__")
    except SystemExit as exc:
        code = 0 if exc.code is None else exc.code
        if code == 2:
            return 12
        return code if isinstance(code, int) and code in (0, 1) else 3
    except Exception:
        # Leave startup reporting to the model-aware fallback in run_windows.cmd.
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
