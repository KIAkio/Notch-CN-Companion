"""Safe updater for the source-run Windows desktop companion."""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath


def wait_for_pid(pid):
    if os.name == "nt":
        import ctypes
        SYNCHRONIZE = 0x00100000
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(SYNCHRONIZE, False, pid)
        if handle:
            try:
                kernel32.WaitForSingleObject(handle, 0xFFFFFFFF)
                return
            finally:
                kernel32.CloseHandle(handle)
    for _ in range(300):
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.1)


def find_prefix(zf):
    matches = [n for n in zf.namelist() if n.endswith("/desktop-v2/app.py")]
    if not matches:
        raise RuntimeError("更新包中缺少 desktop-v2/app.py")
    return matches[0][:-len("app.py")]


def safe_relative(name, prefix):
    relative = name[len(prefix):]
    path = PurePosixPath(relative)
    if not relative or path.is_absolute() or ".." in path.parts:
        return None
    if "__pycache__" in path.parts or relative.endswith(".pyc"):
        return None
    if path.parts and path.parts[0] == "user_data":
        return None
    return Path(*path.parts)


def apply_update(archive, target, version):
    target = Path(target).resolve()
    repo_root = target.parent
    log_path = target / "update.log"
    with zipfile.ZipFile(archive, "r") as zf:
        prefix = find_prefix(zf)
        repo_prefix = prefix[:-len("desktop-v2/")]
        required = [prefix + item for item in ("app.py", "updater.py", "run_windows.bat", "VERSION")]
        missing = [item for item in required if item not in zf.namelist()]
        if missing:
            raise RuntimeError("更新包不完整：" + ", ".join(missing))

        with tempfile.TemporaryDirectory(prefix="notch_cn_stage_", dir=str(repo_root)) as stage_name:
            stage = Path(stage_name)
            staged_desktop = stage / "desktop-v2"
            staged_glossary = stage / "docs" / "glossary"
            staged_desktop.mkdir(parents=True)
            staged_glossary.mkdir(parents=True)

            roots = [
                (prefix, staged_desktop),
                (repo_prefix + "docs/glossary/", staged_glossary),
            ]
            for archive_prefix, stage_root in roots:
                for name in zf.namelist():
                    if not name.startswith(archive_prefix) or name.endswith("/"):
                        continue
                    rel = safe_relative(name, archive_prefix)
                    if rel is None:
                        continue
                    destination = stage_root / rel
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(name) as src, destination.open("wb") as dst:
                        shutil.copyfileobj(src, dst)

            for source_root, destination_root in (
                (staged_desktop, target),
                (staged_glossary, repo_root / "docs" / "glossary"),
            ):
                if source_root.exists():
                    for source in source_root.rglob("*"):
                        if source.is_file():
                            relative = source.relative_to(source_root)
                            destination = destination_root / relative
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(source, destination)

    installed = (target / "VERSION").read_text(encoding="utf-8-sig").strip()
    if installed != version.strip():
        raise RuntimeError(f"版本校验失败：期望 {version}，实际 {installed}")
    log_path.write_text(f"Update installed successfully: {installed}\\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()

    target = Path(args.target).resolve()
    log_path = target / "update.log"
    try:
        wait_for_pid(args.pid)
        apply_update(args.archive, target, args.version)
        try:
            os.remove(args.archive)
        except OSError:
            pass

        launcher = target / "run_windows.bat"
        if os.name == "nt" and launcher.exists():
            subprocess.Popen(["cmd.exe", "/c", "start", "", str(launcher)], cwd=str(target))
        else:
            raise RuntimeError("更新完成，但找不到 run_windows.bat，无法自动重启")
    except Exception as exc:
        try:
            log_path.write_text(f"Update failed: {exc}\\n", encoding="utf-8")
        except OSError:
            pass
        raise


if __name__ == "__main__":
    main()
