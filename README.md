# ChainTrace — Evidence Chain-of-Custody Manager

ChainTrace is a **local, Linux-friendly** web application for managing digital forensics cases, evidence items, hash verification, and chain-of-custody history.

It is designed to feel like a realistic internal workflow tool:
- No cloud services
- No external APIs
- SQLite database
- File hashing performed locally

A small, realistic demo dataset is included so the app is useful immediately after first run.

## Why this is useful

Evidence handling and custody tracking are fundamental to defensible forensic workflows. ChainTrace helps you:
- Maintain consistent evidence metadata
- Record transfers and custody purpose over time
- Store original hashes and verify later copies
- Generate print-friendly reports for case files

## Major features

- **Case management**
  - Create cases (case ID, title, investigator, status, notes)
- **Evidence item management**
  - Add evidence to a case with collection and custodian metadata
- **Hashing & verification**
  - Upload an original file to store MD5 + SHA-256
  - Re-upload later for verification (clear match/mismatch)
- **Chain-of-custody log**
  - Record custody transfers with purpose + notes
  - Timeline per evidence item
- **Dashboard**
  - Totals, recent evidence, verification summary, and recent custody events
- **Reports**
  - Printable evidence chain-of-custody report
  - Printable case summary report
- **Search & filters**
  - Search by case ID, evidence ID, item name, or custodian
  - Filter evidence by type and verification status
- **Demo data**
  - Automatically seeded on first run (can be disabled)

## Architecture summary

- **Backend**: FastAPI (server-side rendered HTML)
- **Frontend**: Jinja2 templates + Bootstrap (dark theme)
- **Database**: SQLite via SQLAlchemy
- **Uploads**: Stored locally under `uploads/` (not committed)

On startup:
- The database is created automatically under `instance/chaintrace.db`
- Demo data is seeded if demo mode is enabled

## Folder structure

```
ChainTrace/
  app/
    main.py
    models.py
    db.py
    init_app.py
    services/
    web/
  templates/
  static/
  instance/
  sample_data/
  uploads/
  tests/
  requirements.txt
  run.sh
  Makefile
  .gitignore
  README.md
```

## Linux setup (exact commands)

Clone and run locally:

```bash
git clone <your-repo-url>
cd ChainTrace

python3 -m venv .venv
source .venv/bin/activate

make install
make run
```

Then open:

- `http://127.0.0.1:8000`

## Demo mode

Demo mode is enabled by default.

To disable demo seeding:

```bash
export CHAINTRACE_DEMO_MODE=0
make run
```

To keep demo mode enabled explicitly:

```bash
export CHAINTRACE_DEMO_MODE=1
make run
```

## Troubleshooting

- **Port already in use**
  - Change the port in `run.sh` (or stop the process using that port).

- **SQLite file permission errors**
  - Ensure the `instance/` folder is writable.

- **Uploads fail or hashing errors**
  - Try a smaller file to validate the workflow.
  - Confirm the `uploads/` folder exists and is writable.

## Future improvements

- Role-based access control for multi-user lab environments
- Evidence sealing/labels and barcode/QR printing
- Export/import of case bundles
- Audit log export to PDF
- More granular evidence type templates
