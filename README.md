## Folder Copy Synchronizer

Simple Streamlit-based tool to synchronize files from a **Source** folder to a **Target** folder on macOS.

### Behavior

- Recursively scans all files under the **Source** folder.
- For each file, the corresponding path under the **Target** folder is checked:
  - If the file **does not exist** in the target → it is **copied**.
  - If the file **exists but is 0 bytes** → it is **overwritten** (copied again).
  - If the file **exists and is non-zero bytes** → it is **skipped** (never overwritten).
- Progress bar shows:
  - Percentage complete
  - Processed / total files
  - Counts of copied and skipped files
- Logs are shown in the UI for each file:
  - `Copying (new): ...`
  - `Copying (overwrite zero-byte): ...`
  - `Skipped (exists non-zero): ...`
  - Permission or unexpected errors are logged and the sync continues.

### Requirements

- macOS
- Python 3.8+

Install dependencies:

```bash
cd /Users/mow/Documents/Projects/CopyFolders/Cursor
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Run the App

From the project directory:

```bash
streamlit run sync_app.py
```

Then open the URL shown in the terminal (usually `http://localhost:8501`) in your browser.

### Using the App

1. In the **Source folder path** field, enter or paste the full path to the folder you want to copy from.
2. In the **Target folder path** field, enter or paste the full path to the folder you want to copy into.
3. Click **Start Sync**.
4. Watch the progress bar and logs update in real time as files are processed.


