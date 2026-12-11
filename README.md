# Hackathon shuttle | IT 4320

## Run with Docker Desktop
Unzip the project. Open Terminal in the folder containing compose.yaml.
Run `docker compose up --build` and open http://localhost:5050.
Stop with Ctrl+C and run `docker compose down`. The data folder persists.
Keep this local to your machine. The supplied passwords are classroom examples.

## Run without Docker (Mac, Python 3.12)
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python app.py

Use the same URL. To run the four integration tests with the original course
database present, run `python -m unittest -v` from this folder.
Tests use temporary copies. The original file stays unchanged.

## Course data and login
The private ZIP contains the original reservations.db. After a GitHub clone,
copy reservations.db from final_project_files.zip next to app.py before startup.
Use any supplied admin account. To look up admin1 locally with the virtual
environment activated, run

    python -c "from app import Admin,Session,create_engine; print(Session(create_engine('sqlite:///reservations.db')).get(Admin,'admin1').password)"

First launch copies the original to data/reservations.db, hashes passwords
and adds unique seat and ticket indexes. To start over, stop the app and move
the data directory to a backup location. Never run schema.sql on live data.
If the original database is unavailable, set ADMIN_PASSWORD and run python
app.py for an empty demo with username admin. Move the demo data folder aside
before using the course database.

## Demo
Check 39 open seats. Reserve row 1 column 1 and print the ticket.
Log in and verify $800, delete the new booking and verify $700.
The UI counts from 1. SQLite counts from 0. Sales sum current reservations.
