# Companion — Real-Time AI Voice Chat

A real-time voice conversation app powered by Django, WebSockets, and the OpenAI Realtime API. Speak into your browser microphone and get live audio responses from an AI companion that acts as an empathetic friend and therapist.

## Features

- **Real-time voice conversations** — Streams audio to and from OpenAI's `gpt-4o-realtime-preview` model over WebSockets with server-side voice activity detection.
- **Live transcription** — Uses Whisper to transcribe user speech in real time.
- **Natural language database queries** — Say things like "show me all customers" or "how many orders are there" and the app converts your speech to SQL, executes it, and returns the results.
- **Configurable TTS** — Voice, language, speaking rate, and pitch are stored in the database and editable via the Django admin panel.

## Tech Stack

- **Backend:** Django 5.2, Django Channels (ASGI/WebSockets), Daphne
- **AI:** OpenAI Realtime API, GPT-4o, Whisper
- **Database:** PostgreSQL
- **Frontend:** Vanilla HTML/JS with browser MediaRecorder API

## Project Structure

```
companion/
├── companion/          # Django project settings & routing
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── voice_chat/         # Main application
│   ├── consumers.py    # WebSocket consumer (OpenAI Realtime relay)
│   ├── db_utils.py     # Natural language → SQL query service
│   ├── models.py       # TTSConfiguration model
│   ├── routing.py      # WebSocket URL routing
│   ├── views.py        # Page views
│   └── templates/
│       └── voice_chat/
│           └── index.html
├── db_setup.py         # Seeds sample data (products, customers, orders)
├── manage.py
├── requirements.txt
└── .env                # Environment variables (not committed)
```

## Prerequisites

- Python 3.10+
- PostgreSQL
- An OpenAI API key with access to the Realtime API

## Setup

1. **Clone the repository:**

   ```bash
   git clone <repository-url>
   cd companion
   ```

2. **Create and activate a virtual environment:**

   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**

   Copy the example below into a `.env` file in the project root:

   ```env
   # Django
   DJANGO_SECRET_KEY=your-secret-key
   DEBUG=True

   # OpenAI
   OPENAI_API_KEY=your-openai-api-key

   # Database
   DB_NAME=companion
   DB_USER=postgres
   DB_PASSWORD=your-db-password
   DB_HOST=localhost
   DB_PORT=5432
   ```

5. **Run database migrations:**

   ```bash
   python manage.py migrate
   ```

6. **Seed sample data (optional):**

   ```bash
   python db_setup.py
   ```

   This creates `voice_products`, `voice_customers`, and `voice_orders` tables with sample records for testing natural language queries.

7. **Create a superuser (for Django admin):**

   ```bash
   python manage.py createsuperuser
   ```

## Running the Server

```bash
python manage.py runserver
```

Since the project uses Django Channels with Daphne, this runs an ASGI server that supports both HTTP and WebSocket connections.

- **Voice chat UI:** http://localhost:8000/voice-chat/
- **Admin panel:** http://localhost:8000/admin/

## Usage

1. Open the voice chat page in your browser.
2. Allow microphone access when prompted.
3. Start speaking — the app streams your audio to OpenAI and plays back the AI's audio response in real time.
4. To query the database by voice, use phrases like:
   - "Show me all products"
   - "How many customers are there?"
   - "Find orders with a total over 100"

## Configuration

TTS settings can be adjusted through the Django admin panel at `/admin/`:

| Setting        | Default | Description                                      |
| -------------- | ------- | ------------------------------------------------ |
| Voice ID       | alloy   | OpenAI voice (alloy, echo, fable, onyx, nova, shimmer) |
| Language Code  | en      | ISO 639-1 language code                          |
| Speaking Rate  | 1.0     | Speed of speech (0.25–4.0)                       |
| Pitch          | 1.0     | Voice pitch (-20.0–20.0)                         |
