# hanifa-caller-app

## Hanifa Fee Desk

A single-school fee register. Python 3.12 with FastAPI and SQLite stores accounts, fees, fee slip photos and a status history. The JavaScript browser interface uses an embedded C++17 library on the server for dashboard totals. The database starts empty. No passwords or student records are included.

## Android direct calls

The standalone Android companion in [android](android) runs on Android 8 or later. It can be used without the server. Open Hanifa Caller, choose a phone contact or type one number, check the displayed destination and tap **Call parent**. Grant Phone permission if asked. The system may prompt for the SIM. You speak directly on the cellular call. Carrier rates apply. Set the outgoing SIM in Android settings if needed. You cannot enter an arbitrary caller ID.

On Android Chrome, **Open Hanifa Caller** from Quick dial or an approved parent number passes just that number to the installed app. The link only prefills the number. Use **Dial** for the ordinary system dialer, including when the companion is missing. No automatic calls on launch, background dialing, recording, or playback into the call. The companion requests no Internet or full contact-list permission. Calling can create an entry in Android's phone history.

To build locally, use JDK 17, Android SDK platform 35, Android build tools and Gradle 8.9. Set ANDROID_HOME to your SDK directory and run:

```sh
gradle -p android :app:assembleDebug
```

The test build is written to `android/app/build/outputs/apk/debug/app-debug.apk`. Verify on a test device with a consenting recipient before school use. A distribution build needs a separate signing setup.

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

Install Python 3.12 with venv, GNU Make, g++, FFmpeg and eSpeak NG. On Debian or Ubuntu install the audio tools with `sudo apt install ffmpeg espeak-ng`. Run from the project directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
make
python server.py accounts reviewer
python server.py clerk staff
make run
```

Run tests with `python -m pip install httpx==0.28.1` and `make test`. JavaScript syntax can be checked with `node --check desk.js && node test_dial.js`.

## Workflow

- Both roles can read the school register, enter whole rupees, attach a photo and resubmit edits. Any edit returns the fee to review. Reviewers can approve, return with a reason, or record full payment. Paid entries are final in this version.
- Outstanding includes every unpaid record, even those awaiting correction. Overdue includes only approved unpaid fees due before today in India. Refresh to see changes by other users. Stale edits are rejected.
- Choose Reminder on an approved record to copy an English, Hindi or Gujarati message for WhatsApp. The recording follows the selected language and uses a fixed script without student data. No automatic WhatsApp delivery, outbound phone calls, payment processing or OCR is connected.
- Use fictional records during evaluation. The default database is data/desk.sqlite or the FEE_DATA directory. Keep the database and backups private and outside Git. The events table logs the user, fee ID, status and UTC time of each change.

## Dial a parent

Sign in and tap **Quick dial**. Pick one contact or enter a number manually. If the contact has multiple valid numbers, choose the right one. Check the displayed number and tap **Dial**. The tel link hands off to the phone app. Confirm the call on your phone. Audio plays locally only and is never injected into calls. Quick dial does not save a number to the register.

For ongoing use, add a parent number when entering a fee. Confirm it before approval. Approved entries show a dial link and the register can be searched by phone. Editing a number returns the entry to review. Existing records start with a blank phone field. The database migration runs at startup. Back up existing data before upgrading.

The contact picker requests phone numbers only and needs a compatible browser and secure context. Use HTTPS on a phone. If the picker is unavailable, paste or type a number. Indian mobile numbers default to +91. Enter other numbers in international format. Avoid shared devices and verify the intended contact before discussing fees.

## Offline school recordings

After installation, the server uses eSpeak NG with a female voice variant and FFmpeg. No cloud voice account is needed. On first playback, the server synthesizes and saves the selected generic reminder. English can also use FFmpeg with Flite when eSpeak NG is absent. The voice is synthetic. Check pronunciation before use. Run `python voices.py all` to precompute audio on a configured machine. The Docker image installs both tools. The language codes are hi, gu and en.

Reviewers can open **School recordings** at the bottom of the dashboard, select a language, and play its current voice. Choose a school-approved MP3 or WAV, review the preview and confirm Save to replace the recording for that language. Use 1–60 seconds, at most 2.9 MB, and no personal information. The text shown is the suggested script, not an automatic transcript. The saved MP3 takes priority over synthesis. Back up the data volume, including hanifa-hi.mp3, hanifa-gu.mp3 and hanifa-en.mp3. An administrator can move a custom file out of the data folder to restore synthesis.

## Hosting

This requires a running Python server with persistent storage. GitHub Pages alone cannot run the API. For a school deployment, arrange restricted access, HTTPS with HTTPS_ONLY=1, login throttling, database backups, retention rules, and a privacy and security review before handling real data. The app has no public sign-up. The Docker example binds only to the local computer.
