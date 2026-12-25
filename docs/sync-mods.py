"""Copy the packaged mods and the layout into a Herdr home for local development."""

import argparse
from fnmatch import fnmatch
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
EXCLUDE = (".*", "*.d.ts", "jsconfig.json", "node_modules", "__pycache__")
LAYOUT = Path("layouts/herdr-powertools.json")
# A home's own executable, run after each sync (a personal layout built on this one, say).
HOOK = "post-sync"
LOCAL_EDITOR = "powertools-file-editor"
EDITOR_CLIENTS = {
    "tabs-names", "git-panel", "file-explorer", "project-search", "go-to-file", "git-diff", "editor-links", "pane-names",
}
EDITOR_REF = re.compile(rb"(?<!powertools-)file-editor")


def default_home():
    return Path(os.environ.get("HERDR_APP_HOME") or "~/.config/herdr-app").expanduser()


def sources(skip=()):
    mods = {}
    for manifest in sorted((ROOT / "packages").glob("*/mods/*/mod.json")):
        source = manifest.parent
        if source.name in skip:
            continue
        if source.name in mods:
            raise ValueError(f"More than one package contains {source.name}")
        mods[source.name] = source
    if not mods:
        raise ValueError("No packaged mods found")
    return mods


def stat_of(path):
    st = path.stat()
    return (st.st_ino, st.st_size, st.st_mtime_ns, st.st_mode)


def snapshot(mods):
    files = {}
    for source in mods.values():
        for folder, dirs, names in os.walk(source):
            dirs[:] = [name for name in dirs if included(name)]
            for name in filter(included, names):
                path = Path(folder, name)
                try:
                    files[path] = stat_of(path)
                except FileNotFoundError:
                    continue  # An editor can replace a file during a scan.
    try:
        files[ROOT / LAYOUT] = stat_of(ROOT / LAYOUT)
    except FileNotFoundError:
        pass
    return files


def included(name):
    return not any(fnmatch(name, pattern) for pattern in EXCLUDE)



def mirror(source, dest, dry_run=False, transform=None, transform_extensions=(".js",)):
    """rsync -rc --delete-after with EXCLUDE, in Python, for a machine without rsync (Windows).

    Copies every file whose content differs, then deletes what the source no longer has.
    Excluded names are neither copied nor deleted, as with rsync's --exclude. Returns
    rsync-like lines, one per change."""
    changes, wanted = [], set()
    for folder, dirs, names in os.walk(source):
        dirs[:] = sorted(name for name in dirs if included(name))
        rel = Path(folder).relative_to(source)
        for name in dirs:
            wanted.add(rel / name)
            if not (dest / rel / name).is_dir():
                changes.append(f"cd+++++++++ {(rel / name).as_posix()}/")
                if not dry_run:
                    (dest / rel / name).mkdir(parents=True, exist_ok=True)
        for name in sorted(filter(included, names)):
            wanted.add(rel / name)
            src, dst = Path(folder, name), dest / rel / name
            data = src.read_bytes()
            if transform and (rel / name).suffix in transform_extensions:
                data = transform(data)
            if dst.is_file() and not dst.is_symlink() and dst.read_bytes() == data:
                continue
            changes.append(f"{'>f+++++++++' if not dst.exists() else '>fc.......'} {(rel / name).as_posix()}")
            if not dry_run:
                if dst.is_dir() and not dst.is_symlink():
                    shutil.rmtree(dst)
                # Whole file at once, over the old one: Herdr reloads a mod as soon as one of its
                # files changes, and a file removed first could be found missing.
                stage = dst.with_name(f".sync-{name}")
                if transform and (rel / name).suffix in transform_extensions:
                    stage.write_bytes(data)
                    shutil.copystat(src, stage)
                else:
                    shutil.copy2(src, stage)
                os.replace(stage, dst)
    if dest.is_dir():
        for folder, dirs, names in os.walk(dest, topdown=False):
            rel = Path(folder).relative_to(dest)
            if any(not included(part) for part in rel.parts):
                continue
            for name in [*names, *dirs]:
                if not included(name) or (rel / name) in wanted:
                    continue
                changes.append(f"*deleting   {(rel / name).as_posix()}")
                if not dry_run:
                    target = dest / rel / name
                    shutil.rmtree(target) if target.is_dir() and not target.is_symlink() else target.unlink()
    return changes


def editor_transform(home, name):
    """Adapt editor clients when this Herdr home installs the renamed local editor."""
    if name not in EDITOR_CLIENTS:
        return None
    return local_editor_transform(home)


def local_editor_transform(home):
    """Adapt the source file-editor package when mirroring it to its renamed local mod."""
    if not (home / "mods" / LOCAL_EDITOR / "mod.json").is_file():
        return None
    return lambda data: EDITOR_REF.sub(b"powertools-file-editor", data)


def ensure_skillshare_bare(home, dry_run=False):
    """Keep the locally installed Skillshare panel bare and idle while hidden."""
    target = home / "mods" / "skillshare" / "main.js"
    if not target.is_file():
        return []
    original = target.read_bytes()
    try:
        text = original.decode("utf-8")
    except UnicodeDecodeError:
        print(f"warning: could not apply Skillshare bare patch to {target}: main.js is not UTF-8",
              file=sys.stderr)
        return ["bare patch not applied: main.js is not UTF-8"]

    newline = "\r\n" if "\r\n" in text else "\n"
    patched = text
    def replace_one(before, after, label):
        nonlocal patched
        if patched.count(after) == 1:
            return True
        if patched.count(before) != 1:
            print(f"warning: could not apply Skillshare bare patch to {target}: {label} pattern changed; file left untouched",
                  file=sys.stderr)
            return False
        patched = patched.replace(before, after, 1)
        return True

    declaration_before = newline.join((
        '    if (this.role === "toggle") return toggle(blockProps()?.side);',
        '    if (this.role !== "panel") return this.renderDialog(cx);',
        "    const t = theme();",
    ))
    declaration_after = declaration_before + newline + "    const bare = blockProps()?.bare === true;"
    if not replace_one(declaration_before, declaration_after, "bare declaration"):
        return ["bare patch not applied: upstream patterns changed"]

    shown_before = newline.join((
        "    const node = find(layout(), PANEL);",
        "    const shownNow = !node?.hidden;",
    ))
    shown_after = newline.join((
        "    const node = find(layout(), PANEL);",
        '    const panel = find(layout(), "panel");',
        '    const body = find(layout(), "panel-body");',
        "    const shownNow = bare",
        '      ? (panel && body ? !panel.hidden && body.active === "skillshare" : !node?.hidden)',
        "      : !node?.hidden;",
    ))
    if not replace_one(shown_before, shown_after, "shown-state"):
        return ["bare patch not applied: upstream patterns changed"]

    root_before = newline.join((
        '    return v_flex().id("skillshare").track_focus(this.handle).size_full().min_h(0).rounded(10).overflow_hidden()',
        "      .bg(t.background).border_1().border_color(t.border).text_color(t.foreground).text_size(S().body)",
    ))
    root_after = newline.join((
        '    return v_flex().id("skillshare").track_focus(this.handle).size_full().min_h(0).overflow_hidden()',
        "      .when(!bare, (el) => el.rounded(10).border_1().border_color(t.border))",
        "      .bg(t.background).text_color(t.foreground).text_size(S().body)",
    ))
    if not replace_one(root_before, root_after, "bare container"):
        return ["bare patch not applied: upstream patterns changed"]
    if not replace_one(
        '        .when(Boolean(node), (el) => el.child(h_flex().id("close")',
        '        .when(!bare && Boolean(node), (el) => el.child(h_flex().id("close")',
        "bare close button",
    ):
        return ["bare patch not applied: upstream patterns changed"]

    hidden_before = "    const hidden = () => Boolean(find(layout(), PANEL)?.hidden);"
    hidden_after = newline.join((
        "    const hidden = () => {",
        "      const bare = blockProps()?.bare === true;",
        "      if (!bare) return Boolean(find(layout(), PANEL)?.hidden);",
        '      const panel = find(layout(), "panel"), body = find(panel, "panel-body");',
        '      return Boolean(!panel || panel.hidden || body?.active !== "skillshare");',
        "    };",
    ))
    if not replace_one(hidden_before, hidden_after, "hidden-panel check"):
        return ["bare patch not applied: upstream patterns changed"]

    ctx_line = '    const ctx = this.context(), key = ctx ? `${ctx.on}|${ctx.folder}|${ctx.spaceFolder}` : null;'
    if patched.count(ctx_line) != 1 or patched.count(shown_after) != 1:
        print(f"warning: could not apply Skillshare bare patch to {target}: render context pattern changed; file left untouched",
              file=sys.stderr)
        return ["bare patch not applied: upstream patterns changed"]
    if f"{ctx_line}{newline}{shown_after}" not in patched:
        patched = patched.replace(newline + shown_after, "", 1)
        patched = patched.replace(ctx_line, ctx_line + newline + shown_after, 1)

    refresh_before = "      if (ctx) later(cx, (cx) => this.refresh(cx, false));"
    refresh_after = "      if (ctx && shownNow) later(cx, (cx) => this.refresh(cx, false));"
    if not replace_one(refresh_before, refresh_after, "context refresh guard"):
        return ["bare patch not applied: upstream patterns changed"]

    if patched == text:
        return []
    if dry_run:
        return ["would apply local bare/panel-visibility patch"]

    stage = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".sync-skillshare-", dir=target.parent, delete=False) as file:
            stage = Path(file.name)
            file.write(patched.encode("utf-8"))
        shutil.copystat(target, stage)
        os.replace(stage, target)
    except OSError:
        if stage is not None:
            try:
                stage.unlink()
            except FileNotFoundError:
                pass
        raise
    return ["patched"]


def rsync_command(rsync):
    command = [rsync, "-rcp", "--delete-after", "--delay-updates", "--itemize-changes"]
    command.extend(f"--exclude={pattern}" for pattern in EXCLUDE)
    return command


def layout_differs(home):
    dest = home / LAYOUT
    return dest.is_symlink() or not dest.is_file() or dest.read_bytes() != (ROOT / LAYOUT).read_bytes()


def check(mods, home, rsync):
    """What differs in <home> from the checkout, each with what a sync would change."""
    stale = {}
    for name, source in mods.items():
        dest = home / "mods" / name
        transform = editor_transform(home, name)
        if dest.is_symlink() or not dest.is_dir():
            stale[f"mods/{name}"] = ["no copy"]
            continue
        if transform:
            lines = mirror(source, dest, dry_run=True, transform=transform)
        elif rsync:
            out = subprocess.check_output(
                [*rsync_command(rsync), "--dry-run", str(source) + "/", str(dest) + "/"], text=True
            )
            lines = [line for line in out.splitlines() if line.strip()]
        else:
            lines = mirror(source, dest, dry_run=True)
        if lines:
            stale[f"mods/{name}"] = lines
    alias = home / "mods" / "powertools-editor-links"
    source = mods.get("editor-links")
    if source and (home / "mods" / LOCAL_EDITOR / "mod.json").is_file() and alias.exists():
        if alias.is_symlink() or not alias.is_dir():
            stale["mods/powertools-editor-links"] = ["no copy"]
        else:
            lines = mirror(source, alias, dry_run=True, transform=editor_transform(home, "editor-links"))
            if lines:
                stale["mods/powertools-editor-links"] = lines
    source = mods.get("file-editor")
    if source and (home / "mods" / LOCAL_EDITOR / "mod.json").is_file():
        alias_editor = home / "mods" / LOCAL_EDITOR
        if alias_editor.is_symlink() or not alias_editor.is_dir():
            stale[f"mods/{LOCAL_EDITOR}"] = ["no copy"]
        else:
            lines = mirror(source, alias_editor, dry_run=True, transform=local_editor_transform(home), transform_extensions=(".js", ".json"))
            if lines:
                stale[f"mods/{LOCAL_EDITOR}"] = lines
    skillshare = ensure_skillshare_bare(home, dry_run=True)
    if skillshare:
        stale["mods/skillshare/main.js"] = skillshare
    if layout_differs(home):
        stale[str(LAYOUT)] = ["not the checkout's file"]
    return stale


def key_differences(home):
    """The checkout's shortcuts the home binds to something else, or not at all. On Windows
    those are keys.windows.json's, the ones install-windows.py adds."""
    keys = "keys.windows.json" if os.name == "nt" else "keys.json"
    try:
        ours = json.loads((ROOT / keys).read_text(encoding="utf-8"))
        theirs = json.loads((home / "keys.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [
        f"{section}: {key}"
        for section, bindings in ours.items()
        for key, action in bindings.items()
        if theirs.get(section, {}).get(key) != action
    ]


def sync(mods, home, rsync):
    if not home.is_dir():
        raise ValueError(f"No Herdr home at {home}: start Herdr once, or pass --home")
    runtime = home / "mods"
    if runtime.is_symlink():
        raise ValueError(f"Expected a real directory at {runtime}")
    runtime.mkdir(exist_ok=True)
    for name in mods:
        dest = runtime / name
        if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
            raise ValueError(f"Expected a real directory at {dest}")

    for name, source in mods.items():
        dest = runtime / name
        transform = editor_transform(home, name)

        def copy_to(folder):
            if transform or not rsync:
                return "\n".join(mirror(source, folder, transform=transform))
            return subprocess.check_output(
                [*rsync_command(rsync), str(source) + "/", str(folder) + "/"], text=True
            )

        if dest.exists():
            changed = copy_to(dest)
        else:
            # Let Herdr see the new mod only once its manifest and files are ready.
            with tempfile.TemporaryDirectory(prefix=".sync-", dir=runtime) as stage:
                folder = Path(stage) / name
                folder.mkdir()
                changed = copy_to(folder)
                folder.rename(dest)
        if changed:
            print(f"Synced {name}", flush=True)

    alias = runtime / "powertools-editor-links"
    source = mods.get("editor-links")
    if source and (runtime / LOCAL_EDITOR / "mod.json").is_file() and alias.exists():
        if alias.is_symlink() or not alias.is_dir():
            raise ValueError(f"Expected a real directory at {alias}")
        if mirror(source, alias, transform=editor_transform(home, "editor-links")):
            print("Synced powertools-editor-links", flush=True)

    source = mods.get("file-editor")
    alias_editor = runtime / LOCAL_EDITOR
    if source and (alias_editor / "mod.json").is_file():
        if alias_editor.is_symlink() or not alias_editor.is_dir():
            raise ValueError(f"Expected a real directory at {alias_editor}")
        if mirror(source, alias_editor, transform=local_editor_transform(home), transform_extensions=(".js", ".json")):
            print(f"Synced {LOCAL_EDITOR}", flush=True)

    if ensure_skillshare_bare(home) == ["patched"]:
        print("Patched mods/skillshare/main.js for bare embedding", flush=True)

    if layout_differs(home):
        dest = home / LAYOUT
        if dest.is_symlink():
            raise ValueError(f"Expected a real file at {dest}")
        dest.parent.mkdir(exist_ok=True)
        # Herdr reads the layout as soon as it changes: give it the whole file at once.
        with tempfile.NamedTemporaryFile(prefix=".sync-", dir=dest.parent, delete=False) as stage:
            stage.write((ROOT / LAYOUT).read_bytes())
        os.replace(stage.name, dest)
        print(f"Synced {LAYOUT}", flush=True)

    hook = home / HOOK
    # Windows has no executable bit (every file passes X_OK) and can't start a script itself:
    # there a post-sync is run by Git Bash's sh, from the PATH, or skipped without one.
    if hook.is_file() and os.name == "nt":
        if not shutil.which("sh"):
            print(f"{hook} skipped: no sh on the PATH (run the sync from Git Bash)", file=sys.stderr, flush=True)
            return
        result = subprocess.run([shutil.which("sh"), str(hook)], cwd=home, env={**os.environ, "POWERTOOLS_REPO": str(ROOT)})
        if result.returncode:
            print(f"{hook} failed ({result.returncode})", file=sys.stderr, flush=True)
    elif hook.is_file() and os.access(hook, os.X_OK):
        result = subprocess.run([str(hook)], cwd=home, env={**os.environ, "POWERTOOLS_REPO": str(ROOT)})
        if result.returncode:
            print(f"{hook} failed ({result.returncode})", file=sys.stderr, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=default_home(),
                        help="destination app home (default: $HERDR_APP_HOME, else ~/.config/herdr-app)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true", help="sync when the sources change")
    mode.add_argument("--check", action="store_true", help="change nothing; fail if a copy differs from the checkout")
    parser.add_argument("--skip", action="append", default=[], metavar="MOD",
                        help="leave this mod out (spotify-mini, which works on macOS only); repeatable")
    args = parser.parse_args()
    # rsync where there is one; else the same mirror in Python (Windows has no rsync).
    rsync = shutil.which("rsync")
    home = args.home.expanduser().resolve()
    if home == ROOT:
        parser.error("the checkout is not a Herdr home: pass --home, or set HERDR_APP_HOME")

    try:
        mods = sources(args.skip)
        if args.check:
            stale = check(mods, home, rsync)
            for name, lines in stale.items():
                print(f"{name} in {home} differs from the checkout:", file=sys.stderr)
                for line in lines[:10]:
                    print(f"  {line}", file=sys.stderr)
                if len(lines) > 10:
                    print(f"  and {len(lines) - 10} more", file=sys.stderr)
            if stale:
                parser.exit(1, "Run python3 docs/sync-mods.py to copy the checkout into the Herdr home.\n")
            differences = key_differences(home)
            if differences:
                print(f"note: {home / 'keys.json'} binds {len(differences)} of keys.json's shortcuts differently:",
                      file=sys.stderr)
                for line in differences[:10]:
                    print(f"  {line}", file=sys.stderr)
            return
        previous = snapshot(mods) if args.watch else None
        sync(mods, home, rsync)
        if args.watch:
            print("Watching the packaged mods and the layout. Press Ctrl+C to stop.", flush=True)
            while True:
                time.sleep(1)
                mods = sources(args.skip)
                current = snapshot(mods)
                if current != previous:
                    sync(mods, home, rsync)
                    previous = current
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
