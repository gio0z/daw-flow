"""Launch the shell scripts used as disposable agents in real Git repositories."""
import json
import os
from pathlib import Path
import shlex
import shutil


def shell_path(path: Path) -> str:
    return shlex.quote(path.as_posix())


def agent_command(script: Path, *args: str) -> str:
    argv = [script.as_posix(), "{prompt_file}", *args]
    if os.name == "nt":
        # CreateProcess does not interpret a shebang. Prefer the shell shipped
        # with Git for Windows over any unrelated bash or WSL installation.
        git = Path(shutil.which("git") or "git")
        shell = git.parent.parent / "bin" / "sh.exe"
        argv.insert(0, str(shell) if shell.is_file() else "sh.exe")
    return json.dumps(argv)
