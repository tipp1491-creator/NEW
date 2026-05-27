"""Backend API tests for Blood League Online (post-AI removal)."""
import os
import pytest
import requests

BASE_URL = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') if os.environ.get('EXPO_PUBLIC_BACKEND_URL') else None
if not BASE_URL:
    # Fallback to frontend/.env value loaded via test harness
    from pathlib import Path
    env_path = Path('/app/frontend/.env')
    for line in env_path.read_text().splitlines():
        if line.startswith('EXPO_PUBLIC_BACKEND_URL'):
            BASE_URL = line.split('=', 1)[1].strip().strip('"').rstrip('/')
            break

EXPECTED_ROOMS = {"general", "confessional-box", "classic-memories", "cyber-crypt"}
FORBIDDEN_TERMS = ["gemini", "oracle", "openai", "anthropic"]


@pytest.fixture(scope="module")
def client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# Root sanity
class TestRoot:
    def test_root_alive(self, client):
        r = client.get(f"{BASE_URL}/api/", timeout=30)
        assert r.status_code == 200
        assert "Blood League" in r.json().get("message", "")


# Rooms
class TestRooms:
    def test_list_rooms_returns_four(self, client):
        r = client.get(f"{BASE_URL}/api/rooms", timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        ids = {x['id'] for x in data}
        assert EXPECTED_ROOMS == ids, f"Expected {EXPECTED_ROOMS}, got {ids}"
        for r_ in data:
            assert {"id", "name", "desc"}.issubset(r_.keys())

    def test_classic_memories_room_renamed(self, client):
        """Metal Forge -> Classic Memories rename (id: classic-memories, name: 'Classic Memories')."""
        r = client.get(f"{BASE_URL}/api/rooms", timeout=30)
        assert r.status_code == 200
        rooms = r.json()
        ids = {x['id'] for x in rooms}
        assert "classic-memories" in ids, "Room id 'classic-memories' missing"
        assert "metal-forge" not in ids, "Old 'metal-forge' room must be removed"
        cm = next(x for x in rooms if x['id'] == "classic-memories")
        assert cm['name'] == "Classic Memories", f"Expected name 'Classic Memories', got {cm['name']!r}"


# General room must have >=2 video messages for the main reel
class TestGeneralReelSeed:
    def test_general_has_at_least_two_video_messages(self, client):
        r = client.get(f"{BASE_URL}/api/messages?room=general", timeout=30)
        assert r.status_code == 200
        msgs = r.json()
        videos = [m for m in msgs if m.get('video_uri')]
        assert len(videos) >= 2, f"Expected >=2 seeded video messages in general for the main reel, got {len(videos)}"
        for v in videos:
            assert isinstance(v['video_uri'], str) and v['video_uri'].startswith("http")


# Messages GET
class TestMessagesGet:
    def test_get_general_messages_no_ai_terms(self, client):
        r = client.get(f"{BASE_URL}/api/messages?room=general", timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list) and len(data) >= 1
        for m in data:
            assert '_id' not in m
            assert 'timestamp' in m and 'T' in m['timestamp']
            blob = (m.get('content') or '').lower() + ' ' + (m.get('sender') or '').lower()
            for term in FORBIDDEN_TERMS:
                assert term not in blob, f"Forbidden AI term '{term}' found in seeded msg: {m}"

    def test_all_rooms_messages_no_ai_terms(self, client):
        for room in EXPECTED_ROOMS:
            r = client.get(f"{BASE_URL}/api/messages?room={room}", timeout=30)
            assert r.status_code == 200
            for m in r.json():
                blob = (m.get('content') or '').lower()
                for term in FORBIDDEN_TERMS:
                    assert term not in blob, f"Forbidden term '{term}' in {room}"


# Messages POST text
class TestPostText:
    def test_post_text_message_persists(self, client):
        payload = {
            "room": "general",
            "sender": "TEST_USER_077",
            "content": "TEST_transmission ping",
            "sender_presence": "online",
        }
        r = client.post(f"{BASE_URL}/api/messages", json=payload, timeout=30)
        assert r.status_code == 200
        created = r.json()
        assert created['content'] == payload['content']
        assert created['sender'] == payload['sender']
        assert created['room'] == "general"
        assert created.get('video_uri') is None
        assert '_id' not in created
        msg_id = created['id']

        r2 = client.get(f"{BASE_URL}/api/messages?room=general", timeout=30)
        ids = [m['id'] for m in r2.json()]
        assert msg_id in ids


# Messages POST audio (new field coverage)
class TestPostAudio:
    def test_post_audio_message_persists(self, client):
        payload = {
            "room": "confessional-box",
            "sender": "TEST_AUDIO_USER",
            "content": "TEST_audio confessional",
            "sender_presence": "online",
            "audio_uri": "file:///tmp/TEST_audio.mp3",
            "audio_title": "TEST_confession.mp3",
        }
        r = client.post(f"{BASE_URL}/api/messages", json=payload, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d['audio_uri'] == payload['audio_uri']
        assert d['audio_title'] == payload['audio_title']
        assert d.get('video_uri') is None
        assert '_id' not in d
        msg_id = d['id']

        # Verify via GET
        r2 = client.get(f"{BASE_URL}/api/messages?room=confessional-box", timeout=30)
        assert r2.status_code == 200
        found = [m for m in r2.json() if m['id'] == msg_id]
        assert len(found) == 1
        assert found[0]['audio_uri'] == payload['audio_uri']
        assert found[0]['audio_title'] == payload['audio_title']

    def test_post_audio_plus_video_message(self, client):
        """Confessional flow: audio with optional video attached."""
        payload = {
            "room": "confessional-box",
            "sender": "TEST_AV_USER",
            "content": "TEST_audio+video confessional",
            "audio_uri": "file:///tmp/TEST_av.m4a",
            "audio_title": "TEST_av.m4a",
            "video_uri": "file:///tmp/TEST_av.mp4",
            "video_filter": "bloodshed",
            "video_title": "TEST_av.mp4",
        }
        r = client.post(f"{BASE_URL}/api/messages", json=payload, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d['audio_uri'] == payload['audio_uri']
        assert d['video_uri'] == payload['video_uri']
        assert d['video_filter'] == "bloodshed"


# Messages POST video
class TestPostVideo:
    def test_post_video_message(self, client):
        payload = {
            "room": "cyber-crypt",
            "sender": "TEST_VID_USER",
            "content": "TEST_video uplink",
            "sender_presence": "online",
            "video_uri": "file:///tmp/TEST_video.mp4",
            "video_filter": "vhs",
            "video_title": "TEST_clip.mp4",
        }
        r = client.post(f"{BASE_URL}/api/messages", json=payload, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d['video_uri'] == payload['video_uri']
        assert d['video_filter'] == "vhs"
        assert d['video_title'] == "TEST_clip.mp4"

        # Verify via GET
        r2 = client.get(f"{BASE_URL}/api/messages?room=cyber-crypt", timeout=30)
        found = [m for m in r2.json() if m['id'] == d['id']]
        assert len(found) == 1
        assert found[0]['video_filter'] == "vhs"


# Delete
class TestDeleteRoom:
    def test_delete_clears_room(self, client):
        # Seed a TEST_ message in classic-memories
        client.post(f"{BASE_URL}/api/messages", json={
            "room": "classic-memories", "sender": "TEST_DEL", "content": "TEST_to_be_purged"
        }, timeout=30)

        r = client.delete(f"{BASE_URL}/api/messages/classic-memories", timeout=30)
        assert r.status_code == 200
        assert "deleted" in r.json()

        r2 = client.get(f"{BASE_URL}/api/messages?room=classic-memories", timeout=30)
        assert r2.status_code == 200
        # After delete, only TEST_ message removed; original seed already gone or refreshed by startup
        assert all(m.get('sender') != 'TEST_DEL' for m in r2.json())


# Removed endpoints should 404
class TestRemovedAIEndpoints:
    def test_oracle_404(self, client):
        r = client.post(f"{BASE_URL}/api/oracle", json={"prompt": "x"}, timeout=30)
        assert r.status_code == 404, f"Expected 404 but got {r.status_code}"

    def test_art_404(self, client):
        r = client.post(f"{BASE_URL}/api/art", json={"prompt": "x"}, timeout=30)
        assert r.status_code == 404, f"Expected 404 but got {r.status_code}"
