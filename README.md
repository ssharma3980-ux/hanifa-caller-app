# hanifa-caller-app

## Hanifa Fee Desk

A single-school fee register. Python 3.12 with FastAPI and SQLite stores accounts, fees, fee slip photos and a status history. The JavaScript browser interface uses an embedded C++17 library on the server for dashboard totals. The database starts empty. No passwords or student records are included.

## Run locally using Docker

From the extracted folder, run these commands in a terminal. Choose a password of at least 12 characters when prompted. Keep the volume for future runs.

```sh
docker build -t hanifa-desk .
docker run --rm -it -v hanifa-data:/store hanifa-desk python server.py accounts reviewer
docker run --rm -it -v hanifa-data:/store hanifa-desk python server.py clerk staff
docker run --rm -p 127.0.0.1:8000:8000 -v hanifa-data:/store hanifa-desk
```

Open http://127.0.0.1:8000 in a browser on that computer. Sign in as clerk to enter a sample fee. Sign out and use accounts to approve or return it. Repeating an account command resets that user's password and expires their sessions.

## Run from source on Linux or WSL

Install Python 3.12 with venv, GNU Make and g++. Run from the project directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
make
python server.py accounts reviewer
python server.py clerk staff
make run
```

Run tests with `python -m pip install httpx==0.28.1` and `make test`. JavaScript syntax can be checked with `node --check desk.js`.

## Workflow

- Both roles can read the school register, enter whole rupees, attach a photo and resubmit edits. Any edit returns the fee to review. Reviewers can approve, return with a reason, or record full payment. Paid entries are final in this version.
- Outstanding includes every unpaid record, even those awaiting correction. Overdue includes only approved unpaid fees due before today in India. Refresh to see changes by other users. Stale edits are rejected.
- Choose Reminder on an approved record to copy an English, Hindi or Gujarati message for WhatsApp. The voice panel uses a separate fixed Hindi recording. No automatic WhatsApp delivery, outbound phone calls, payment processing or OCR is connected.
- Use fictional records during evaluation. The default database is data/desk.sqlite or the FEE_DATA directory. Keep the database and backups private and outside Git. The events table logs the user, fee ID, status and UTC time of each change.

## Reusable ElevenLabs voice

The preferred voice is Shivani. See greeting.json for the exact Hindi greeting, voice ID and model. The recording has not been included. No automatic synthesis, per-play API calls or browser voice fallback occur. No student data goes to ElevenLabs. The player always uses the installed MP3, so verify the voice and pronunciation before use.

Save the reviewed ElevenLabs audio as hanifa-hi.mp3 inside FEE_DATA (default data/) on the running server. For Docker, put the file in the current directory and run:

```sh
docker run --rm -v hanifa-data:/store -v "$PWD/hanifa-hi.mp3:/tmp/voice.mp3:ro" hanifa-desk cp /tmp/voice.mp3 /store/hanifa-hi.mp3
```

Open an approved record and select Play school recording. Each new request checks that the fee is still approved. A missing file displays a setup message. Retain the data volume and a backup of the recording when updating the app.

## Hosting

This requires a running Python server with persistent storage. GitHub Pages alone cannot run the API. For a school deployment, arrange restricted access, HTTPS with HTTPS_ONLY=1, login throttling, database backups, retention rules, and a privacy and security review before handling real data. The app has no public sign-up. The Docker example binds only to the local computer.
