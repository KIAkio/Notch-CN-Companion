"""Self-updater for the source-run Windows desktop companion.

The helper is copied to the temporary directory before it is launched, waits
for the main UI process to exit, then replaces desktop-v2 files and restarts.
"""
import argparse
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path


def wait_for_pid(pid):
    if os.name == "nt":
        import ctypes
        SYNCHRONIZE = 0x00100000
        WAIT_OBJECT_0 = 0
        WAIT_FAILED = 0xFFFFFFFF
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(SYNCHRONIZE, False, pid)
        if handle:
            try:
                kernel32.WaitForSingleObject(handle, 0xFFFFFFFF)
                return
            finally:
                kernel32.CloseHandle(handle)
    # Fallback for unusual environments.
    for _ in range(300):
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.1)


def locate_desktop_folder(archive):
    with zipfile.ZipFile(archive, "r") as zf:
        candidates = [n for n in zf.namelist()
                      if n.endswith("/desktop-v2/app.py")]
        if not candidates:
            raise RuntimeError("下载包中没有找到 desktop-v2/app.py")
        prefix = candidates[0][:-len("app.py")]
        return prefix


def apply_update(archive, target, commit):
    target = Path(target).resolve()
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "r") as zf:
        prefix = locate_desktop_folder(archive)
        repo_prefix = prefix[:-len("desktop-v2/")]
        update_roots = [
            (prefix, target),
            (repo_prefix + "docs/glossary/", target.parent / "docs" / "glossary"),
        ]
        for archive_prefix, destination_root in update_roots:
            for name in zf.namelist():
                if not name.startswith(archive_prefix) or name.endswith("/"):
                    continue
                relative = name[len(archive_prefix):]
                if not relative or "__pycache__" in relative.split("/") or relative.endswith(".pyc"):
                    continue
                if relative == ".update_state" or relative.startswith("user_data/"):
                    continue
                destination = (destination_root / Path(relative)).resolve()
                destination_root = destination_root.resolve()
                if destination_root not in destination.parents and destination != destination_root:
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(name) as source, destination.open("wb") as output:
                    shutil.copyfileobj(source, output)
    (target / ".update_state").write_text(commit.strip(), encoding="utf-8")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()

    wait_for_pid(args.pid)
    apply_update(args.archive, args.target, args.commit)
    try:
        os.remove(args.archive)
    except OSError:
        pass

    launcher = Path(args.target) / "run_windows.bat"
    if launcher.exists() and os.name == "nt":
        os.startfile(str(launcher))
    else:
        raise RuntimeError("更新完成，但没有找到 run_windows.bat，无法自动重启")


if __name__ == "__main__":
    main()
