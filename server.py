from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import Optional
import uuid
from datetime import datetime, timezone

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")

ROOMS = [
    {"id": "general", "name": "General", "desc": "The main hall. All initiates welcome."},
    {"id": "confessional-box", "name": "Confessional Box", "desc": "Pour out your digital sins."},
    {"id": "classic-memories", "name": "Classic Memories", "desc": "Old reels, dusty tapes, nostalgic loops."},
    {"id": "screenshot-uploader", "name": "Screenshot Uploader", "desc": "Old bets, wrong takes, receipts of regret."},
]


class Message(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    room: str
    sender: str
    sender_presence: Optional[str] = "online"
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_system: bool = False
    video_uri: Optional[str] = None
    video_filter: Optional[str] = None
    video_title: Optional[str] = None
    audio_uri: Optional[str] = None
    audio_title: Optional[str] = None


class MessageCreate(BaseModel):
    room: str
    sender: str
    sender_presence: Optional[str] = "online"
    content: str
    video_uri: Optional[str] = None
    video_filter: Optional[str] = None
    video_title: Optional[str] = None
    audio_uri: Optional[str] = None
    audio_title: Optional[str] = None


@api_router.get("/")
async def root():
    return {"message": "Blood League Online API alive"}


@api_router.get("/rooms")
async def list_rooms():
    return ROOMS


async def _seed_messages():
    existing = await db.messages.count_documents({})
    if existing > 0:
        return
    seeds = [
        Message(room="general", sender="VALERIUS_9", content="All initiates welcome. Prepare your terminals. Transmission secure."),
        Message(room="general", sender="SYSTEM_DAEMON", content="V1.2 PROTOCOL ONLINE. Uplink your transmissions, sync the channel.", is_system=True),
        Message(
            room="general", sender="NEO_GOTH_404",
            content="Basement corridor feed, raw straight from the server room.",
            video_uri="https://assets.mixkit.co/videos/preview/mixkit-cyberpunk-street-with-neon-lights-and-rain-31626-large.mp4",
            video_filter="vhs", video_title="Basement_Corridor.raw",
        ),
        Message(
            room="general", sender="GRAVE_ROBBER",
            content="Late-night drive through the dead districts.",
            video_uri="https://assets.mixkit.co/videos/preview/mixkit-a-young-skull-with-bright-blue-flames-44849-large.mp4",
            video_filter="bloodshed", video_title="Dead_Districts.feed",
        ),
        Message(room="confessional-box", sender="GRAVE_ROBBER", content="Gathering assets for the midnight drone compilation. Post links."),
        Message(room="classic-memories", sender="CODE_COVEN", content="Rewatching old reels. Drop your dusty tapes here."),
        Message(room="cyber-crypt", sender="SYSTEM_DAEMON", content="Vault unlocked. Speak in code, sorcery flows here.", is_system=True),
    ]
    docs = [m.model_dump() for m in seeds]
    await db.messages.insert_many(docs)


@app.on_event("startup")
async def on_startup():
    await _seed_messages()


@api_router.get("/messages")
async def get_messages(room: str):
    cursor = db.messages.find({"room": room}, {"_id": 0}).sort("timestamp", 1).limit(500)
    items = await cursor.to_list(500)
    for it in items:
        if isinstance(it.get("timestamp"), datetime):
            it["timestamp"] = it["timestamp"].isoformat()
    return items


@api_router.post("/messages")
async def create_message(payload: MessageCreate):
    msg = Message(**payload.model_dump())
    doc = msg.model_dump()
    await db.messages.insert_one(doc.copy())
    if isinstance(doc.get("timestamp"), datetime):
        doc["timestamp"] = doc["timestamp"].isoformat()
    return doc


@api_router.delete("/messages/{room}")
async def clear_room(room: str):
    res = await db.messages.delete_many({"room": room})
    return {"deleted": res.deleted_count}


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
