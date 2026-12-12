# Blood League Online (legacy)

Legacy reference copy of the **Blood League Online** v1.2 backend. The matching identity guide is `Blood_League_Online_v12_Identity_Guide.pdf`. This tree is kept for reference and is not a current production server.

`server.py` is a FastAPI app that stores chat messages in MongoDB. On an empty database it seeds a few messages at startup. The HTTP API is mounted at `/api`:

- `GET /api/` — liveness (`Blood League Online API alive`)
- `GET /api/rooms` — themed rooms (General, Confessional Box, Classic Memories, Screenshot Uploader)
- `GET /api/messages?room=` — messages for a room (text, and optional video or audio)
- `POST /api/messages` — post a message
- `DELETE /api/messages/{room}` — clear a room

Earlier AI routes (`/api/oracle`, `/api/art`) are not part of this server. `test_blood_league.py` is an integration suite for that post-removal API: it calls a running server and checks rooms, seeded video messages, text/audio/video posts, room clearing, and that those old routes respond with 404.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

`server.py` reads `MONGO_URL` and `DB_NAME` from `.env`. The tests read `EXPO_PUBLIC_BACKEND_URL` (the base URL of a running server, with no trailing path). Do not commit `.env`.

```bash
uvicorn server:app --host 0.0.0.0 --port 8000
```

With the server up and `EXPO_PUBLIC_BACKEND_URL` set (for example `http://localhost:8000`):

```bash
pytest test_blood_league.py
```
