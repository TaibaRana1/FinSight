"""Run the existing pytest-style test modules without installing pytest.

    python tests/run_pytest_style.py                     # every tests/test_*.py
    python tests/run_pytest_style.py tests/test_mid2_core.py

pytest is not installed in this environment, and the project asks for no new
dependencies. This runner installs a small ``pytest`` stand-in module covering only what
these test files use: ``fixture`` (function and module scope, fixtures depending on
fixtures), ``mark.parametrize``, ``mark.skipif``, ``skip``, ``raises`` and ``approx``. It
then calls every ``test_*`` function.

It is NOT pytest. There is no assertion rewriting, conftest discovery or plugins. A
module that needs any other pytest feature reports an ERROR here instead of silently
passing.
"""
from __future__ import annotations

import importlib.util
import inspect
import math
import sys
import traceback
import types
from pathlib import Path

TESTS = Path(__file__).resolve().parent
FFI = TESTS.parent


class _Skip(Exception):
    pass


def _skip(reason: str = "") -> None:
    raise _Skip(reason)


class _Raises:
    def __init__(self, expected, match=None):
        self.expected, self.match = expected, match
        self.value = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            raise AssertionError(f"DID NOT RAISE {self.expected}")
        if not issubclass(exc_type, self.expected):
            return False
        if self.match is not None:
            import re
            if not re.search(self.match, str(exc)):
                raise AssertionError(f"{exc!r} does not match {self.match!r}")
        self.value = exc
        return True


class _Approx:
    def __init__(self, expected, rel=None, abs=None):  # noqa: A002 - pytest signature
        self.expected, self.rel, self.abs = expected, rel, abs

    def __eq__(self, other):
        rel = 1e-6 if self.rel is None else self.rel
        tol = max(rel * abs(self.expected), 1e-12 if self.abs is None else self.abs)
        return math.isclose(other, self.expected, rel_tol=0, abs_tol=tol)

    def __repr__(self):
        return f"approx({self.expected!r})"


class _MonkeyPatch:
    """Minimal stand-in for pytest's monkeypatch: setattr / setenv / delenv, undone after
    each test."""

    _MISSING = object()

    def __init__(self):
        self._undo = []

    def setattr(self, target, name, value):
        old = getattr(target, name, self._MISSING)
        self._undo.append(lambda: delattr(target, name) if old is self._MISSING
                          else setattr(target, name, old))
        setattr(target, name, value)

    def setenv(self, name, value):
        import os
        old = os.environ.get(name)
        self._undo.append(lambda: os.environ.pop(name, None) if old is None
                          else os.environ.__setitem__(name, old))
        os.environ[name] = str(value)

    def delenv(self, name, raising=True):
        import os
        if name not in os.environ:
            if raising:
                raise KeyError(name)
            return
        old = os.environ.pop(name)
        self._undo.append(lambda: os.environ.__setitem__(name, old))

    def undo(self):
        while self._undo:
            self._undo.pop()()


def _fixture(func=None, *, scope="function", **_kw):
    def wrap(f):
        f._fixture_scope = scope
        return f
    return wrap(func) if func is not None else wrap


class _Mark:
    @staticmethod
    def parametrize(names, values):
        names = [n.strip() for n in names.split(",")] if isinstance(names, str) else list(names)

        def wrap(f):
            cases = getattr(f, "_params", [])
            f._params = [(names, values)] + cases
            return f
        return wrap

    @staticmethod
    def skipif(condition, reason=""):
        def wrap(f):
            if condition:
                f._skip_reason = reason or "skipif"
            return f
        return wrap


def install_stub() -> None:
    stub = types.ModuleType("pytest")
    stub.fixture = _fixture
    stub.mark = _Mark()
    stub.skip = _skip
    stub.raises = _Raises
    stub.approx = _Approx
    stub.__finsight_stub__ = True
    sys.modules["pytest"] = stub


def _expand(func):
    """Yield (label, kwargs) for each parametrize combination."""
    combos = [({}, "")]
    for names, values in getattr(func, "_params", []):
        nxt = []
        for base, label in combos:
            for value in values:
                vals = value if len(names) > 1 else (value,)
                kw = dict(base, **dict(zip(names, vals)))
                nxt.append((kw, f"{label}[{'-'.join(map(str, vals))}]"))
        combos = nxt
    return [(label, kw) for kw, label in combos]


def run_module(path: Path) -> dict[str, int]:
    counts = {"passed": 0, "failed": 0, "skipped": 0, "error": 0}
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except _Skip as exc:
        print(f"SKIP  {path.name} (module): {exc}")
        counts["skipped"] += 1
        return counts
    except Exception:  # noqa: BLE001 - test-runner boundary: report and continue
        print(f"ERROR {path.name} (import)\n{traceback.format_exc()}")
        counts["error"] += 1
        return counts

    fixtures = {n: f for n, f in vars(module).items() if hasattr(f, "_fixture_scope")}
    module_cache: dict[str, object] = {}

    def resolve(name, call_cache):
        if name in call_cache:
            return call_cache[name]
        if name == "tmp_path" and name not in fixtures:  # pytest built-in: fresh temp dir
            import tempfile
            call_cache[name] = Path(tempfile.mkdtemp(prefix="finsight_test_"))
            return call_cache[name]
        if name == "monkeypatch" and name not in fixtures:  # pytest built-in (minimal)
            call_cache[name] = _MonkeyPatch()
            return call_cache[name]
        fx = fixtures.get(name)
        if fx is None:
            raise LookupError(f"fixture {name!r} is not supported by this runner")
        if fx._fixture_scope == "module" and name in module_cache:
            return module_cache[name]
        args = {p: resolve(p, call_cache) for p in inspect.signature(fx).parameters}
        value = fx(**args)
        if inspect.isgenerator(value):
            value = next(value)
        (module_cache if fx._fixture_scope == "module" else call_cache)[name] = value
        return value

    for name, func in vars(module).items():
        if not name.startswith("test_") or not callable(func):
            continue
        for label, params in _expand(func):
            test_id = f"{path.name}::{name}{label}"
            if getattr(func, "_skip_reason", None):
                print(f"SKIP  {test_id}: {func._skip_reason}")
                counts["skipped"] += 1
                continue
            call_cache: dict[str, object] = {}
            try:
                kwargs = {
                    p: params[p] if p in params else resolve(p, call_cache)
                    for p in inspect.signature(func).parameters
                }
                func(**kwargs)
            except _Skip as exc:
                print(f"SKIP  {test_id}: {exc}")
                counts["skipped"] += 1
            except AssertionError:
                print(f"FAIL  {test_id}\n{traceback.format_exc()}")
                counts["failed"] += 1
            except Exception:  # noqa: BLE001 - test-runner boundary
                print(f"ERROR {test_id}\n{traceback.format_exc()}")
                counts["error"] += 1
            else:
                print(f"PASS  {test_id}")
                counts["passed"] += 1
            finally:
                patcher = call_cache.get("monkeypatch")
                if isinstance(patcher, _MonkeyPatch):
                    patcher.undo()
    return counts


def main(argv: list[str]) -> int:
    install_stub()
    for extra in (FFI, TESTS):
        if str(extra) not in sys.path:
            sys.path.insert(0, str(extra))
    paths = [Path(a).resolve() for a in argv] or sorted(TESTS.glob("test_*.py"))
    total = {"passed": 0, "failed": 0, "skipped": 0, "error": 0}
    for path in paths:
        for key, value in run_module(path).items():
            total[key] += value
    print("\n" + ", ".join(f"{v} {k}" for k, v in total.items()))
    return 0 if not (total["failed"] or total["error"]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
