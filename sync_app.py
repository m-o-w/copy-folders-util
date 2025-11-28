import json
import os
import shutil
from pathlib import Path
from typing import List, Tuple, Dict

import streamlit as st


def get_config_path() -> Path:
    """Return the path to the config file."""
    # Store config in the same directory as the script
    script_dir = Path(__file__).parent
    return script_dir / "sync_app_config.json"


def load_config() -> Dict[str, str]:
    """Load configuration from file. Returns empty dict if file doesn't exist or is invalid."""
    config_path = get_config_path()
    if not config_path.exists():
        return {}
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
            # Ensure we have the expected keys with default values
            return {
                "source_folder": config.get("source_folder", ""),
                "target_folder": config.get("target_folder", ""),
                "folder_filters": config.get("folder_filters", ""),
            }
    except (json.JSONDecodeError, IOError) as e:
        # If config file is corrupted, return empty dict
        return {}


def save_config(source_folder: str, target_folder: str, folder_filters: str) -> None:
    """Save configuration to file."""
    config_path = get_config_path()
    config = {
        "source_folder": source_folder,
        "target_folder": target_folder,
        "folder_filters": folder_filters,
    }
    
    try:
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except IOError as e:
        # Log error but don't crash the app
        st.warning(f"Could not save config: {e}")


def add_log_line(line: str, log_placeholder, *, max_lines: int = 1000) -> None:
    """Append a line to the in-memory log and refresh the UI display."""
    if "log_lines" not in st.session_state:
        st.session_state.log_lines: List[str] = []

    st.session_state.log_lines.append(line)
    # Keep only the last max_lines entries
    if len(st.session_state.log_lines) > max_lines:
        st.session_state.log_lines = st.session_state.log_lines[-max_lines:]

    log_placeholder.text("\n".join(st.session_state.log_lines))


def count_files(source_dir: Path, skip_folders: List[str] = None) -> int:
    """Return the total number of regular files under source_dir (recursive), excluding skipped folders."""
    if skip_folders is None:
        skip_folders = []
    
    # Normalize skip folder names (strip whitespace, convert to lowercase for comparison)
    skip_folders = [folder.strip().lower() for folder in skip_folders if folder.strip()]
    
    total = 0
    for root, dirs, files in os.walk(source_dir):
        root_path = Path(root)
        
        # Check if any folder in the current path matches a skip folder
        should_skip = False
        for part in root_path.parts:
            if part.lower() in skip_folders:
                should_skip = True
                break
        
        if should_skip:
            # Skip this entire directory tree by preventing os.walk from descending
            dirs[:] = []  # Clear dirs list to prevent descending into subdirectories
            continue
        
        # Also filter out subdirectories that match skip folders to prevent descending into them
        dirs[:] = [d for d in dirs if d.lower() not in skip_folders]
        
        if not should_skip:
            total += len(files)
    return total


def sync_directories(
    source_dir: Path,
    target_dir: Path,
    progress_bar,
    status_placeholder,
    log_placeholder,
    skip_folders: List[str] = None,
) -> Tuple[int, int, int]:
    """
    Synchronize files from source_dir to target_dir.

    Rules:
    - If the file does not exist in target -> copy it.
    - If the file exists but is 0 bytes -> overwrite it.
    - If the file exists and is non-zero bytes -> skip it.
    - If any folder in the path matches a name in skip_folders -> skip it.

    Returns:
        processed_count, copied_count, skipped_count
    """
    if skip_folders is None:
        skip_folders = []
    
    # Normalize skip folder names (strip whitespace, convert to lowercase for comparison)
    skip_folders = [folder.strip().lower() for folder in skip_folders if folder.strip()]
    
    total_files = count_files(source_dir, skip_folders=skip_folders)
    if total_files == 0:
        add_log_line("No files found in source directory. Nothing to do.", log_placeholder)
        progress_bar.progress(0.0)
        status_placeholder.write("No files to process.")
        return 0, 0, 0

    processed = 0
    copied = 0
    skipped = 0

    for root, dirs, files in os.walk(source_dir):
        root_path = Path(root)
        
        # Check if any folder in the current path matches a skip folder
        should_skip = False
        for part in root_path.parts:
            if part.lower() in skip_folders:
                should_skip = True
                break
        
        if should_skip:
            # Skip this entire directory tree by preventing os.walk from descending
            dirs[:] = []  # Clear dirs list to prevent descending into subdirectories
            add_log_line(f"Skipped folder (filtered): {root_path}", log_placeholder)
            continue
        
        # Also filter out subdirectories that match skip folders to prevent descending into them
        dirs[:] = [d for d in dirs if d.lower() not in skip_folders]
        
        for file_name in files:
            processed += 1
            rel_path = (root_path / file_name).relative_to(source_dir)
            src_file = root_path / file_name
            dst_file = target_dir / rel_path

            try:
                # Ensure destination directory exists
                dst_file.parent.mkdir(parents=True, exist_ok=True)

                if not dst_file.exists():
                    # File does not exist in target -> copy
                    add_log_line(f"Copying (new): {src_file} -> {dst_file}", log_placeholder)
                    shutil.copy2(src_file, dst_file)
                    copied += 1
                else:
                    # File exists, inspect size
                    try:
                        dst_size = dst_file.stat().st_size
                    except OSError as e:
                        add_log_line(
                            f"Skipped (stat failed for target, treating as exists): {dst_file} "
                            f"Error: {e}",
                            log_placeholder,
                        )
                        skipped += 1
                    else:
                        if dst_size == 0:
                            add_log_line(
                                f"Copying (overwrite zero-byte): {src_file} -> {dst_file}",
                                log_placeholder,
                            )
                            shutil.copy2(src_file, dst_file)
                            copied += 1
                        else:
                            add_log_line(
                                f"Skipped (exists non-zero): {dst_file}", log_placeholder
                            )
                            skipped += 1

            except PermissionError as e:
                add_log_line(
                    f"Skipped (permission error): {src_file} -> {dst_file} | Error: {e}",
                    log_placeholder,
                )
                skipped += 1
            except Exception as e:
                # Catch-all: log and continue
                add_log_line(
                    f"Skipped (unexpected error): {src_file} -> {dst_file} | Error: {e}",
                    log_placeholder,
                )
                skipped += 1

            # Update progress bar and status after each file
            progress = processed / total_files
            progress_bar.progress(progress)
            status_placeholder.write(
                f"Processed: {processed}/{total_files} | "
                f"Copied: {copied} | Skipped: {skipped}"
            )

    summary = (
        f"Completed: {processed} files processed, {copied} copied, {skipped} skipped."
    )
    add_log_line(summary, log_placeholder)
    status_placeholder.write(summary)

    return processed, copied, skipped


def main():
    st.set_page_config(page_title="Folder Copy Sync", layout="wide")
    st.title("Folder Copy Synchronizer")
    st.write(
        "Synchronize files from a **Source** folder to a **Target** folder.\n\n"
        "- Only files that **do not exist** in the target or that are **zero bytes** "
        "in the target will be copied.\n"
        "- Existing non-zero-byte files in the target are **never overwritten**."
    )

    # Load saved config on startup
    if "config_loaded" not in st.session_state:
        saved_config = load_config()
        st.session_state.saved_source = saved_config.get("source_folder", "")
        st.session_state.saved_target = saved_config.get("target_folder", "")
        st.session_state.saved_filters = saved_config.get("folder_filters", "")
        st.session_state.config_loaded = True

    st.markdown("---")

    st.subheader("1. Select Folders")
    col1, col2 = st.columns(2)

    with col1:
        source_input = st.text_input(
            "Source folder path",
            value=st.session_state.get("saved_source", ""),
            help="Enter the full path to the source folder "
                 "(e.g. /Users/yourname/Documents/source)",
        )

    with col2:
        target_input = st.text_input(
            "Target folder path",
            value=st.session_state.get("saved_target", ""),
            help="Enter the full path to the target folder "
                 "(e.g. /Volumes/Backup/target)",
        )

    st.markdown("---")

    st.subheader("2. Folder Filters (Optional)")
    filter_input = st.text_input(
        "Folders to skip (comma-separated)",
        value=st.session_state.get("saved_filters", ""),
        help="Enter folder names separated by commas. Any folder with these names "
             "will be skipped during sync, regardless of their location in the source path. "
             "Example: node_modules, .git, __pycache__",
    )

    st.markdown("---")

    st.subheader("3. Sync Controls & Progress")
    start_button = st.button("Start Sync", type="primary")

    progress_bar = st.progress(0.0)
    status_placeholder = st.empty()

    st.markdown("---")
    st.subheader("4. Logs")
    log_placeholder = st.empty()

    # Initialize log storage on first load
    if "log_lines" not in st.session_state:
        st.session_state.log_lines = []

    # Render any existing logs (e.g. from previous run in same session)
    if st.session_state.log_lines:
        log_placeholder.text("\n".join(st.session_state.log_lines))

    if start_button:
        # Clear logs for this run
        st.session_state.log_lines = []
        log_placeholder.text("")  # Clear log area
        progress_bar.progress(0.0)
        status_placeholder.write("Starting sync...")

        # Validate inputs
        source_path = Path(source_input).expanduser()
        target_path = Path(target_input).expanduser()

        if not source_input.strip() or not target_input.strip():
            st.error("Please provide both source and target folder paths.")
            return

        if not source_path.exists() or not source_path.is_dir():
            st.error(f"Source folder is invalid or does not exist: {source_path}")
            add_log_line(
                f"Error: Source folder is invalid or does not exist: {source_path}",
                log_placeholder,
            )
            return

        if not target_path.exists() or not target_path.is_dir():
            st.error(f"Target folder is invalid or does not exist: {target_path}")
            add_log_line(
                f"Error: Target folder is invalid or does not exist: {target_path}",
                log_placeholder,
            )
            return

        if source_path.resolve() == target_path.resolve():
            st.error("Source and target folders must be different.")
            add_log_line(
                "Error: Source and target folders are the same. Aborting.", log_placeholder
            )
            return

        # Save config after validation passes
        save_config(source_input.strip(), target_input.strip(), filter_input.strip())
        
        # Update session state with saved values
        st.session_state.saved_source = source_input.strip()
        st.session_state.saved_target = target_input.strip()
        st.session_state.saved_filters = filter_input.strip()

        # Parse folder filters
        skip_folders = []
        if filter_input.strip():
            skip_folders = [folder.strip() for folder in filter_input.split(",")]
            add_log_line(
                f"Folder filters active: {', '.join(skip_folders)}", log_placeholder
            )

        try:
            sync_directories(
                source_path,
                target_path,
                progress_bar,
                status_placeholder,
                log_placeholder,
                skip_folders=skip_folders,
            )
        except Exception as e:
            # Top-level guard: log and show in UI but avoid crashing app
            st.error(f"Unexpected error during sync: {e}")
            add_log_line(f"Fatal error during sync: {e}", log_placeholder)


if __name__ == "__main__":
    main()


