# Agrisaathi (कृषिसाथी)

**A farming helper that works out what you will actually take home, and changes its advice when your situation changes.**

- [What is this app for?](#what-is-this-app-for)
- [How it works](#how-it-works)
- [Set it up on your laptop](#set-it-up-on-your-laptop)
- [Using the app](#using-the-app)
- [Problems and fixes](#problems-and-fixes)
- [For developers](#for-developers)

---

## What is this app for?

A farmer often has to answer questions like these:

- Should I sell my potatoes today, or keep them in cold storage?
- Is the government's guaranteed price (MSP) better than the market (mandi) price?
- Should I water or spray my field today?
- Is there a government scheme I could use?

A higher price later does not always mean more money. Storage rent, spoilage and commission reduce what you keep, and you may need cash now. Agrisaathi takes these into account.

It is made for farmers in **Kanpur Dehat, Uttar Pradesh**, growing **wheat, paddy or potato**. It works in **Hindi** and **English**, in a web browser on a phone or a computer.

> **This is a prototype.** It starts with made-up **DEMO DATA**. Do not make real money or farming decisions from it without checking with official sources.

---

## How it works

1. **You describe your farm:** your crop, land size and district.
2. **The app gives you an advice card.** It shows what to consider doing, the risk involved, how confident it is, and where the information came from.
3. **You respond:** accept it, ask to be reminded, or reject it and say why. For example, "I need ₹25,000 now" or "My pump is broken".
4. **The advice changes** to fit your reason. The app remembers that reason for a limited time.
5. **Later, you can record what you actually sold for**, and compare it with the advice.

You can also ask questions in a chat, by typing or speaking.

### Where the answers come from

| Information | Source |
|---|---|
| Money calculations and field rules | Fixed formulas inside the app |
| Mandi prices | Government data (AGMARKNET), or saved/demo prices |
| Weather | Open-Meteo, a weather service that is not run by the government |
| Chat replies | Google's Gemini AI, which uses the information above |

The AI can make mistakes. Check important answers.

---

## Set it up on your laptop

"Localhost" means the app runs on your own laptop and is opened from that same laptop. The default Compose configuration publishes ports on all host network interfaces. This does not deploy the app to the public internet by itself, but other devices on your Wi-Fi or office network may be able to connect, depending on your firewall and network settings. Use this setup only on a trusted network; in particular, do not expose the development database to an untrusted network.

Allow extra time for the first run, because it downloads several large files.

### What you need

| Item | Needed? | Cost and notes |
|---|---|---|
| A Windows, Mac or Linux laptop with internet | Yes | Keep a few GB of disk space free |
| Google Chrome | Yes | Voice features work best here |
| Docker Desktop | Yes | Runs all parts of the app for you. Check its licence terms if using it at a company |
| Gemini API key | For AI chat | A "key" is like a password for an online service |
| data.gov.in API key | Optional | For live mandi prices |

You do **not** need to install Python, Node.js or a database.

### Step 1: Install Docker Desktop

1. Download it from https://www.docker.com/products/docker-desktop/
2. Install it, accepting the default choices. On Windows, allow **WSL 2** if asked.
3. Restart the laptop if asked.
4. Open Docker Desktop and wait until it says it is running. **Keep it open** whenever you use Agrisaathi.

### Step 2: Get the project folder

Copy the whole project folder to your laptop. If you received a `.zip` file, unzip it first (right-click, then **Extract All**).

Open the folder. You should see `docker-compose.yml`, a folder called `backend` and a folder called `frontend`.

### Step 3: Open a terminal in that folder

A terminal is a window where you type commands.

- **Windows:** open the project folder, click the address bar at the top, type `powershell` and press Enter.
- **Mac:** open the **Terminal** app, type `cd ` (with a space), drag the project folder into the window and press Enter.
- **Linux:** right-click inside the folder and choose **Open in Terminal**.

For every command below: copy it, paste it into the terminal and press **Enter**.

### Step 4: Create the settings file

**Windows:**

```powershell
copy backend\.env.example backend\.env
notepad backend\.env
```

**Mac:**

```bash
cp backend/.env.example backend/.env
open -e backend/.env
```

**Linux:**

```bash
cp backend/.env.example backend/.env
nano backend/.env
```

Find these two lines. Put your keys after the `=` sign, with no spaces or quotation marks:

```
GEMINI_API_KEY=paste_your_gemini_key_here
DATA_GOV_API_KEY=paste_your_data_gov_key_here
```

- **Gemini key:** sign in at https://aistudio.google.com/apikey and create an API key.
- **data.gov.in key:** register at https://data.gov.in and copy the key from your account page.
- **Geoapify key (optional):** create a free key at https://myprojects.geoapify.com/ for named-place distance searches. Set it as `GEOAPIFY_API_KEY` in `backend\.env` locally and in the backend service's Render environment. Phone GPS capture and distances to supplied coordinates do not require this key.

If you don't have a key, leave that line empty after the `=`. Save the file and close it.

**Never share this file or your keys.**

### Step 5: Start the app

```
docker compose up --build
```

Lots of text will scroll past. This is normal. Wait until you see that the backend has started (`Application startup complete`) and the frontend is ready (a line showing `5173`).

**Leave this window open.** Closing it or stopping it stops the app.

### Step 6: Load the sample data (first time only)

Open a **second** terminal in the same folder (repeat Step 3) and run:

```
docker compose exec backend python -m app.db.seed
```

### Step 7: Open the app

In Chrome, go to **http://localhost:5173**

Log in with the demo account:

- **Mobile number:** `9999900001`
- **PIN:** `123456`

You can also create your own account.

### Stopping and starting again

| To do this | Do this |
|---|---|
| Stop the app | Click the first terminal and press **Ctrl + C** |
| Start it next time | Open Docker Desktop, then run `docker compose up` in the project folder |
| Erase **all** app data and start fresh | Run `docker compose down -v`, then repeat Steps 5 and 6 |

---

## Using the app

### First screen

Choose **Hindi** or **English** (the speaker button reads a sample aloud), then **Continue**. Choose **Log in** or **Create account & add farm**.

Creating an account takes 5 steps: name, mobile number, 6-digit PIN, main crop and land size. You can speak your answers or type them. **Never say your PIN aloud**; tap it in yourself.

"Pucca bigha" and "kachcha bigha" are different land sizes. Pick the one used in your area, or "Not sure".

### The main sections

| Section | What you can do there |
|---|---|
| **Home** | See your advice card and chat with the assistant |
| **Markets** | See mandi prices and use the **Sell vs Store Calculator** |
| **My Farm** | Add or edit your fields |
| **Weather** | See the forecast and whether it suits watering or spraying |
| **History** | See past advice and record actual sales |
| **Schemes** | See government schemes you may be eligible for |
| **Profile & Settings** | Change language, text size, speech speed or PIN; download or delete your data |

### Responding to an advice card

- **Accept:** you agree with it.
- **Reject / Give reason:** pick a reason, then **Save & revise advice** to get a new card.
- **Remind later:** come back to it another time.
- **Read aloud:** listen to the card.

### Asking questions

Type in the box, or press the microphone and speak. Try:

- "What is today's mandi price for my crop?"
- "Should I irrigate my field today?"
- "What should I expect from today's weather?"

If the assistant wants to change something, such as saving a reminder or editing a field, it asks you first. Press **Yes, save** or **Cancel**. The request expires after 5 minutes.

### Labels you may see

- **DEMO DATA:** made-up sample values, not real ones.
- **Stale data:** the information is old.
- **Limited service:** the AI is unavailable, so you get a simpler reply.
- **Confidence:** how much the app trusts that advice card.

### Emergency numbers

- Poisoning or injury: **108**
- Emotional distress (Tele-MANAS): **14416**
- Farming questions (Kisan Call Centre): **1800-180-1551**

---

## Problems and fixes

| Problem | What to try |
|---|---|
| `docker` is not recognized | Install Docker Desktop, then close and reopen the terminal |
| "Cannot connect to the Docker daemon" | Open Docker Desktop and wait until it is running |
| "env file ... .env not found" | Do Step 4. The file must be named `.env`, not `.env.txt` |
| "port is already allocated" | Another program is using port 5173, 8000 or 5432. Close it (often an installed PostgreSQL) or restart the laptop |
| The page does not open | Wait a little, check the first terminal is still running, then refresh |
| Demo login does not work | Run the command in Step 6 |
| Account is locked | Too many wrong PINs. Wait 15 minutes |
| Chat says "Limited service" | Check your Gemini key and internet. Your free usage limit may also be used up |
| Prices look old | See "Update prices and weather" below |
| Microphone does not work | Use Chrome and allow microphone access |
| Something else | Run `docker compose logs backend` and send the output to your developer. Check it for private details first |

There is no "forgot PIN" option in this version.

### Update prices and weather

With the app running, in the second terminal:

```
docker compose exec backend python -m scripts.sync_external
```

Live prices need the data.gov.in key.

### Privacy

When you run the app as described here, your account and farm data are stored in a database on your laptop. Some information is sent to outside services:

| Service | What may be sent |
|---|---|
| Google (AI chat and voice) | Your questions, audio and related farm details |
| Open-Meteo (weather) | The map coordinates of your field |
| AGMARKNET / data.gov.in (live prices) | Your district |
| Geoapify (optional place-distance search) | The destination name and district; farm coordinates are used locally for distance calculation |

Phone GPS is requested only after the farmer taps the location button. Coordinates are saved with the plot and used for weather and distance calculations. If GPS permission is declined, Agrisaathi uses an approximate district-center location and labels it as approximate. Place-distance answers are straight-line distances, not driving routes, and include Geoapify/OpenStreetMap attribution.

If the app is put on an online server, the data is stored on that server instead.

---

## For developers

**Parts:** React + TypeScript frontend (port 5173), FastAPI (Python 3.12) backend (port 8000), PostgreSQL 16 with `pgvector` (port 5432), Gemini for AI. `pgvector` powers semantic retrieval of approved knowledge documents; it is not a geographic index. Plot latitude/longitude are stored as coordinates, and named-place distances are calculated with a great-circle formula after geocoding. The backend Docker image runs migrations and seeds reference data before starting the API; Docker Compose runs migrations, and local sample data is loaded separately in Step 6. Set `MIGRATION_DATABASE_URL` to a direct database URL when the runtime `DATABASE_URL` uses a transaction-pooled endpoint. Both Docker images honor `PORT`; the frontend image also needs `API_UPSTREAM` set to the backend service origin (without a path). The default Compose port mappings publish all three ports on all host network interfaces.

When deploying the backend on Render, leave its Docker Command unset to use the Dockerfile startup sequence. If you set a custom command, it must run migrations and `python -m app.db.seed` before starting Uvicorn.

- API docs (development only): http://localhost:8000/api/docs
- Health check: http://localhost:8000/api/v1/ready
- More detail: [Architecture](docs/ARCHITECTURE.md), [API](docs/API.md)

**Tests**

```bash
# Backend (local Python 3.12 environment with test tools installed)
cd backend
python -m pytest tests/unit

# Frontend (app running)
docker compose exec frontend npm test
```

**Import prices from a CSV file** (app running; put `agmarknet.csv` in the project folder)

```
docker compose cp agmarknet.csv backend:/tmp/agmarknet.csv
docker compose exec backend python -m scripts.import_agmarknet_csv /tmp/agmarknet.csv
```

**Add official advisories:** put verified `.txt` files in `backend/knowledge/docs/` and list them in `backend/knowledge/manifest.csv` with `approved=yes` (official domains only). Then run:

```
docker compose exec backend python -m scripts.ingest
```

**Production:** this README covers local setup only. The project does not currently include a production deployment configuration.

Before real farmers use it, verify MSP rates, procurement dates, subsidy limits, scheme details and helpline numbers on official portals, and replace all demo data.
