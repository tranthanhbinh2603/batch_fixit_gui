import ast
import contextlib
import io
import os
import py_compile
import shutil
import subprocess
import sys
import tokenize
from pathlib import Path

if sys.platform == "win32":
    if isinstance(sys.stdout, io.TextIOWrapper):
        with contextlib.suppress(AttributeError, OSError, io.UnsupportedOperation):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if isinstance(sys.stderr, io.TextIOWrapper):
        with contextlib.suppress(AttributeError, OSError, io.UnsupportedOperation):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "build",
    "dist",
    "node_modules",
}

SCRIPT_PATH = Path(__file__).resolve()
SCRIPT_NAME = SCRIPT_PATH.name
REQ_DEV = SCRIPT_PATH.parent / "requirements-dev.txt"
REQ_STD = SCRIPT_PATH.parent / "requirements.txt"


def ensure_dependencies() -> None:
    missing = []
    try:
        subprocess.run(
            [sys.executable, "-m", "ruff", "--version"],
            check=True,
            capture_output=True,
        )
    except (subprocess.SubprocessError, OSError):
        missing.append("ruff")

    if not shutil.which("pyright"):
        try:
            subprocess.run(
                [sys.executable, "-m", "pyright", "--version"],
                check=True,
                capture_output=True,
            )
        except (subprocess.SubprocessError, OSError):
            missing.append("pyright")

    if missing:
        target_req = (
            REQ_DEV if REQ_DEV.exists() else (REQ_STD if REQ_STD.exists() else None)
        )
        if target_req:
            cmd = [
                sys.executable,
                "-m",
                "pip",
                "install",
                "-r",
                str(target_req),
                "--quiet",
            ]
        else:
            cmd = [
                sys.executable,
                "-m",
                "pip",
                "install",
                *missing,
                "--quiet",
            ]
        try:
            subprocess.run(cmd, check=True)
        except subprocess.SubprocessError as e:
            print(f"  [FAIL] Failed to auto-install dependencies: {e}")


class DocstringRemover(ast.NodeTransformer):
    @staticmethod
    def _strip(node):
        if not node.body:
            return node
        first = node.body[0]
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            if len(node.body) == 1:
                node.body[0] = ast.Pass()
            else:
                node.body.pop(0)
        return node

    def visit_Module(self, node):
        self.generic_visit(node)
        return self._strip(node)

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        return self._strip(node)

    def visit_AsyncFunctionDef(self, node):
        self.generic_visit(node)
        return self._strip(node)

    def visit_ClassDef(self, node):
        self.generic_visit(node)
        return self._strip(node)


def find_py_files(root_dir: Path) -> list[Path]:
    py_files = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [
            d for d in dirnames if d not in EXCLUDED_DIRS and not d.startswith(".")
        ]
        for filename in filenames:
            if filename.endswith(".py") and filename != SCRIPT_NAME:
                py_files.append(Path(dirpath) / filename)
    return py_files


def remove_comments_and_docstrings(source: str) -> tuple[str, int, int]:
    comments_count = 0
    try:
        tokens = list(tokenize.tokenize(io.BytesIO(source.encode("utf-8")).readline))
        comments_count = sum(1 for t in tokens if t.type == tokenize.COMMENT)
    except (tokenize.TokenError, UnicodeEncodeError):
        pass

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return source, comments_count, 0

    docstrings_count = 0
    for node in ast.walk(tree):
        if (
            isinstance(
                node,
                (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef),
            )
            and node.body
        ):
            first = node.body[0]
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                docstrings_count += 1

    remover = DocstringRemover()
    cleaned_tree = remover.visit(tree)
    ast.fix_missing_locations(cleaned_tree)
    unparsed = ast.unparse(cleaned_tree)

    if not unparsed.endswith("\n") and unparsed.strip():
        unparsed += "\n"

    return unparsed, comments_count, docstrings_count


def process_clean_files(py_files: list[Path]) -> tuple[int, int]:
    total_comments = 0
    total_docstrings = 0
    for file_path in py_files:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                original = f.read()

            cleaned, c_count, d_count = remove_comments_and_docstrings(original)
            total_comments += c_count
            total_docstrings += d_count

            if c_count > 0 or d_count > 0:
                ast.parse(cleaned)
                with open(file_path, "w", encoding="utf-8", newline="") as f:
                    f.write(cleaned)
        except SyntaxError as e:
            print(f"  [FAIL] Syntax error while parsing {file_path.name}: {e}")
        except (OSError, UnicodeDecodeError) as e:
            print(f"  [FAIL] Error reading/writing {file_path.name}: {e}")
    return total_comments, total_docstrings


def run_pep8_format(py_files: list[Path]) -> bool:
    file_strs = [str(p) for p in py_files]
    try:
        res = subprocess.run(
            [sys.executable, "-m", "ruff", "format", *file_strs],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            print("  [WARN] ruff format reported errors.")
            return False
        return True
    except (subprocess.SubprocessError, OSError) as e:
        print(f"  [WARN] Failed to execute ruff format: {e}")
        return False


def run_ruff_linter(py_files: list[Path]) -> bool:
    file_strs = [str(p) for p in py_files]
    try:
        res = subprocess.run(
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                "--preview",
                "--select",
                "E,W,F,BLE,A,ARG,B,SIM,S,RUF,PLR6301,RET",
                "--ignore",
                "F401,S404,S603,S607",
                *file_strs,
            ],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            print("Ruff linter issues found:")
            output = (res.stdout or "").strip()
            for line in output.splitlines():
                if line.strip():
                    print(f"  {line}")
            return False
        return True
    except (subprocess.SubprocessError, OSError) as e:
        print(f"  [WARN] Failed to run ruff check: {e}")
        return False


def run_deep_ast_inspections(py_files: list[Path]) -> bool:
    all_ok = True
    for file_path in py_files:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                src = f.read()
            tree = ast.parse(src)
        except (SyntaxError, OSError):
            continue

        file_issues = []

        for func in ast.walk(tree):
            if isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for i, stmt in enumerate(func.body[:-1]):
                    if (
                        isinstance(stmt, ast.Assign)
                        and len(stmt.targets) == 1
                        and isinstance(stmt.targets[0], ast.Name)
                    ):
                        var_name = getattr(stmt.targets[0], "id", "")
                        next_stmt = func.body[i + 1]
                        if isinstance(next_stmt, ast.If):
                            has_b = any(
                                isinstance(s, ast.Assign)
                                and any(
                                    isinstance(t, ast.Name)
                                    and getattr(t, "id", None) == var_name
                                    for t in s.targets
                                )
                                for s in next_stmt.body
                            )
                            has_o = any(
                                isinstance(s, ast.Assign)
                                and any(
                                    isinstance(t, ast.Name)
                                    and getattr(t, "id", None) == var_name
                                    for t in s.targets
                                )
                                for s in next_stmt.orelse
                            )
                            if has_b and has_o:
                                msg = f"Local variable '{var_name}' value is not used"
                                file_issues.append((stmt.lineno, msg))

        getattr_none_vars = set()
        for stmt in ast.walk(tree):
            if (
                isinstance(stmt, ast.Assign)
                and isinstance(stmt.value, ast.Call)
                and getattr(stmt.value.func, "id", None) == "getattr"
                and len(stmt.value.args) >= 3
                and isinstance(stmt.value.args[2], ast.Constant)
                and getattr(stmt.value.args[2], "value", 1) is None
            ):
                for t in stmt.targets:
                    if isinstance(t, ast.Name):
                        getattr_none_vars.add(getattr(t, "id", ""))
            if (
                isinstance(stmt, ast.Call)
                and isinstance(stmt.func, ast.Name)
                and getattr(stmt.func, "id", None) in getattr_none_vars
            ):
                call_id = getattr(stmt.func, "id", "")
                msg = f"'None' object is not callable (variable '{call_id}')"
                file_issues.append((stmt.lineno, msg))

        funcs_returning_none = set()
        for fnode in ast.walk(tree):
            if isinstance(fnode, ast.FunctionDef):
                for r in ast.walk(fnode):
                    if (
                        isinstance(r, ast.Return)
                        and isinstance(r.value, ast.Constant)
                        and r.value.value is None
                    ):
                        funcs_returning_none.add(fnode.name)
        var_from_none = {}
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Assign)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
                and getattr(node.value.func, "id", None) in funcs_returning_none
            ):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        var_from_none[getattr(t, "id", "")] = getattr(
                            node.value.func, "id", ""
                        )
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and getattr(node.value, "id", None) in var_from_none
            ):
                msg = (
                    "Member 'None' of 'Any | None' does not have attribute"
                    f" '{node.attr}'"
                )
                file_issues.append((node.lineno, msg))

        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and node.attr == "value"
                and isinstance(node.value, ast.Subscript)
                and isinstance(node.value.value, ast.Attribute)
                and node.value.value.attr == "body"
            ):
                msg = "Unresolved attribute reference 'value' for class 'stmt'"
                file_issues.append((node.lineno, msg))

        if file_path.name != SCRIPT_NAME:
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Attribute)
                    and isinstance(node.value, ast.Attribute)
                    and isinstance(node.value.value, ast.Attribute)
                    and getattr(node.value.value, "attr", None) == "windll"
                ):
                    msg = f"Cannot find reference '{node.attr}' in '_DLLT'"
                    file_issues.append((node.lineno, msg))

            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Constant)
                    and isinstance(node.value, str)
                    and "\\}" in node.value
                ):
                    msg = "Redundant character escape '\\}' in RegExp"
                    file_issues.append((node.lineno, msg))

            for fnode in ast.walk(tree):
                if isinstance(fnode, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    rets = [r for r in ast.walk(fnode) if isinstance(r, ast.Return)]
                    has_expr = any(r.value is not None for r in rets)
                    has_bare = any(r.value is None for r in rets)
                    if has_expr and has_bare:
                        msg = "'return' without value is inconsistent with other paths"
                        for r in rets:
                            if r.value is None:
                                file_issues.append((r.lineno, msg))

            for fnode in ast.walk(tree):
                if isinstance(fnode, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    outer_vars = set()
                    for c in ast.walk(fnode):
                        if isinstance(c, ast.Assign) and c != fnode:
                            for t in c.targets:
                                if isinstance(t, ast.Name):
                                    outer_vars.add(t.id)
                    for inner in ast.walk(fnode):
                        if (
                            isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef))
                            and inner != fnode
                        ):
                            for arg in inner.args.args:
                                if arg.arg in outer_vars:
                                    msg = f"Shadows name '{arg.arg}' from outer scope"
                                    file_issues.append((arg.lineno, msg))

        try:
            tokens = list(tokenize.tokenize(io.BytesIO(src.encode("utf-8")).readline))
            for tok_i, tok in enumerate(tokens[:-1]):
                if tok.type == tokenize.NAME and tok.string == "return":
                    next_tok = tokens[tok_i + 1]
                    if (
                        next_tok.type == tokenize.OP
                        and next_tok.string == "("
                        and next_tok.start[0] == tok.start[0]
                    ):
                        same_line_toks = [
                            t for t in tokens if t.start[0] == tok.start[0]
                        ]
                        if any(t.string == ")" for t in same_line_toks):
                            file_issues.append(
                                (
                                    tok.start[0],
                                    "Remove redundant parentheses",
                                )
                            )
        except (tokenize.TokenError, UnicodeEncodeError):
            pass

        if file_issues:
            all_ok = False
            print(f"Deep code inspection issues found in {file_path.name}:")
            for line, msg in file_issues:
                print(f"  Line {line}: {msg}")

    return all_ok


def run_pyright_type_checker(py_files: list[Path]) -> bool:
    file_strs = [str(p) for p in py_files]
    cmd = (
        ["pyright", "--warnings", *file_strs]
        if shutil.which("pyright")
        else [sys.executable, "-m", "pyright", "--warnings", *file_strs]
    )

    try:
        res = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            print("Pyright type checker issues found:")
            output = (res.stdout or "").strip()
            for line in output.splitlines():
                if line.strip():
                    print(f"  {line}")
            return False
        return True
    except (subprocess.SubprocessError, OSError) as e:
        print(f"  [WARN] Failed to run pyright: {e}")
        return False


def run_byte_compile(py_files: list[Path]) -> bool:
    all_compiled = True
    for file_path in py_files:
        try:
            py_compile.compile(str(file_path), doraise=True)
        except py_compile.PyCompileError as e:
            print(f"  [FAIL] Bytecode compilation error in {file_path.name}: {e}")
            all_compiled = False
    return all_compiled


def main() -> None:
    root_dir = Path(__file__).resolve().parent
    ensure_dependencies()
    py_files = find_py_files(root_dir)
    _comments, _docstrings = process_clean_files(py_files)

    all_py_files = [*py_files, SCRIPT_PATH]
    format_ok = run_pep8_format(all_py_files)
    ruff_ok = run_ruff_linter(all_py_files)
    deep_ok = run_deep_ast_inspections(all_py_files)
    pyright_ok = run_pyright_type_checker(all_py_files)
    compile_ok = run_byte_compile(all_py_files)

    if not (format_ok and ruff_ok and deep_ok and pyright_ok and compile_ok):
        print("\nVerification FAILED: Errors or warnings detected.")
        sys.exit(1)

    print(
        "\nVerification PASSED: 0 errors, 0 warnings, all files compiled successfully."
    )


if __name__ == "__main__":
    main()
