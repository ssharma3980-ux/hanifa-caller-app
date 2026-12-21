# hanifa-caller-app

## Hanifa Fee Desk

A single-school fee register. Python 3.12 with FastAPI and SQLite stores accounts, fees, fee slip photos and a status history. The JavaScript browser interface uses an embedded C++17 library on the server for dashboard totals. The database starts empty. No passwords or student records are included.

## Android Fee Desk 2

Open Fee register to enter a fee or select an upright printed image or PDF (10 pages and 15 MB maximum). The bundled Latin OCR model looks for one Indian mobile number per row. For best results use student name, class and section, phone, whole rupees, then a date in DD/MM/YYYY or YYYY-MM-DD format. A row with missing or ambiguous numbers may be skipped. Compare the count and every field against the source. No scan authorizes calls.

Saved rows stay in private app storage. Use fictional data on this debug build. Local records are not encrypted by the application. Removing the app removes its local register. For optional submission enter a trusted school HTTPS origin under Connect to school server. Submit a checked row using a staff login. Only the reviewed fields are submitted. The server deduplicates repeated submissions by import key. Use the web dashboard for approval, consent, scheduling, opt-outs and payment updates. Updates on one device do not synchronize automatically. Marking paid locally does not cancel a server call.

See the [two-way voice agent instructions and webhook setup](VOICEBOT.md). The deployed provider flow determines whether calls are interactive or play a greeting.

## Automatic due-date calls with Exotel

The always-on Fee Desk server handles these calls independently of the Android app. Calls are **off by default**. This version connects the parent to a school-controlled Exotel flow. It does not synthesize an interactive conversation or send student information into a speech model.

1. Have the school confirm that its account, caller ID, call classification, hours, consent and opt-out handling are approved for this use. This adapter uses Exotel's transactional flow endpoint. Leave calls off if the provider has not approved that classification. Provider charges may apply.
2. Configure an Exotel greeting flow for each language you use. For a natural voice, use a reviewed human or synthetic recording of the script in [greeting.json](greeting.json). Identify the automated assistant, avoid student names and fee amounts, and include an opt-out route to the school. Optionally route a keypress to a staffed accounts number. Local recordings are for preview and are not uploaded automatically. Check each flow against the actual recording before enabling.
3. Use a separate test database and a consenting staff phone first. Set the values below in the server's private environment or Docker secrets management. Never commit credentials or parent data. Flow IDs are numeric. Omit an unconfigured language. The Mumbai region is the default.
4. As a reviewer, open an approved record with a verified Indian mobile number, choose **Reminder**, select a language under **Due-date voice call**, enter the school's consent record reference and confirm permission. A paused plan becomes eligible when its provider settings go live. Check all pending plans before activation.
5. Only after approval, change DUE_CALLS to live and restart the server. Run a single always-on instance with persistent storage. To pause all new calls set DUE_CALLS to off and restart. This cannot recall a request already sent.

```ini
DUE_CALLS=off
EXOTEL_REGION=mumbai
EXOTEL_SID=
EXOTEL_KEY=
EXOTEL_TOKEN=
EXOTEL_CALLER_ID=
EXOTEL_FLOW_HI=
EXOTEL_FLOW_GU=
EXOTEL_FLOW_EN=
```

The scheduler checks at least once a minute when idle and processes one eligible number at a time between 10 AM and 5 PM IST on the due date. It skips previous days, paid or edited fees, unapproved records, missing consent and blocked numbers. Editing requires fresh approval and scheduling. **Cancel scheduled call** removes one plan. **Opt out this number** cancels all pending plans for the number and blocks future scheduling. Keep the school opt-out register current.

One attempt is reserved per number and due date across siblings. A reservation survives restarts and prevents automatic retries. Submitted means the provider returned a call ID, not that the parent answered. Check the Exotel dashboard against the stored provider SID for outcomes, including rejected, unconfirmed or interrupted requests. A payment or cancellation after dispatch cannot stop a call already in progress. Back up the database and avoid running duplicate copies with live credentials.

[Exotel integration reference](https://docs.exotel.com/voice-apis/outbound-call-to-connect-a-customer-to-an-app)

## Android direct calls

The standalone Android companion in [android](android) runs on Android 8 or later. It can be used without the server. Open Hanifa Caller, choose a phone contact or type one number, check the displayed destination and tap **Call parent**. Grant Phone permission if asked. The system may prompt for the SIM. You speak directly on the cellular call. Carrier rates apply. Set the outgoing SIM in Android settings if needed. You cannot enter an arbitrary caller ID.

On Android Chrome, **Open Hanifa Caller** from Quick dial or an approved parent number passes just that number to the installed app. The link only prefills the number. Use **Dial** for the ordinary system dialer, including when the companion is missing. No automatic calls on launch, background dialing, recording, or playback into the call. The app uses Internet permission for optional server access and uses the system contact picker. Calling can create an entry in Android's phone history.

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
- Choose Reminder on an approved record to copy an English, Hindi or Gujarati message for WhatsApp. The recording follows the selected language and uses a fixed script without student data. No automatic WhatsApp delivery, payment processing or OCR is connected.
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
