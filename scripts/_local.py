"""Local paths and process helpers shared by direct CLI and module entry points."""
from contextlib import contextmanager, suppress
import os
from pathlib import Path
import shutil
import stat


def local_path(value):
    try:
        return Path(value).expanduser()
    except RuntimeError as exc:
        raise ValueError("Could not resolve the home directory.") from exc


def is_link(path):
    """os.walk(followlinks=False) still follows Windows directory junctions."""
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def executable(command):
    """Resolve PATH, PATHEXT (.bat/.cmd) and explicit paths without invoking a shell."""
    name = str(local_path(command))
    if os.path.dirname(command):
        # Path normalisation can remove an explicit ./ before which() sees it.
        name = os.path.abspath(name)
    if os.name == "nt":
        # Python 3.9-3.11 skip PATHEXT for paths and implicitly search the
        # current directory for bare names. Use explicit candidates on all versions.
        folders = [os.path.dirname(name)] if os.path.dirname(name) else os.get_exec_path()
        filename = os.path.basename(name)
        suffixes = [s for s in os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";")
                    if s.lower() in (".com", ".exe", ".bat", ".cmd")]
        for entry in folders:
            entry = entry.strip('"')
            if not os.path.isabs(entry):
                continue
            for suffix in ([""] if os.path.splitext(filename)[1] else suffixes):
                candidate = os.path.join(entry, filename + suffix)
                if os.path.isfile(candidate) and shutil.which(candidate):
                    return candidate
        raise FileNotFoundError("Tool not found on PATH.")
    found = shutil.which(name)
    if not found:
        raise FileNotFoundError("Tool not found on PATH.")
    return found


def command_args(command, *args):
    tool = executable(command)
    # Windows may run batch launchers through cmd even with shell=False. Paths
    # containing shell operators or expansions are not reliable batch arguments.
    if os.name == "nt" and tool.lower().endswith((".cmd", ".bat")):
        for value in (tool, *args):
            text = str(value)
            # list2cmdline quotes space-containing paths, but expansions still apply.
            invalid = '%!\r\n"' if " " in text else '&|<>^%!\r\n"()'
            if any(c in text for c in invalid):
                raise ValueError("Use paths without command metacharacters with Windows batch tools.")
    return [tool, *args]


@contextmanager
def new_file(path):
    """Never overwrite an existing file or leave our failed write behind."""
    stream = path.open("xb")
    try:
        with stream:
            yield stream
    except BaseException:
        path.unlink(missing_ok=True)
        raise


@contextmanager
def new_tree(root):
    """Create only a new leaf, rolling back our own writes on errors."""
    root.mkdir()
    files, folders = [], [root]

    @contextmanager
    def output(item):
        relative = Path(item)
        if relative.anchor or ".." in relative.parts:
            raise ValueError("Expected a path inside the new directory.")
        parent = root
        for component in relative.parts[:-1]:
            parent = parent / component
            if parent not in folders:
                parent.mkdir()
                folders.append(parent)
        target = root / relative
        with new_file(target) as stream:
            yield stream
        files.append(target)

    try:
        yield output
    except BaseException:
        # Leave files created concurrently by others in place.
        for path in reversed(files):
            with suppress(OSError):
                path.unlink()
        for folder in reversed(folders):
            with suppress(OSError):
                folder.rmdir()
        raise
