import re
import httpx

BACKEND = "http://127.0.0.1:8000"
FRONTEND = "http://127.0.0.1:3000"

def identifier(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        raise ValueError("Invalid identifier")
    return value

def get(path: str, frontend: bool = False):
    patterns = [r"/api/projects"] if frontend else [
        r"/api/system/(health|comfyui-check)",
        r"/api/story/(?:[A-Za-z0-9_-]{1,128})?",
        r"/api/characters/[A-Za-z0-9_-]{1,128}",
        r"/api/generations/(?:[A-Za-z0-9_-]{1,128})?"
    ]
    if not any(re.fullmatch(p, path) for p in patterns) or path.endswith("/clear-finished"):
        raise ValueError("Endpoint not allowed")
    with httpx.Client(timeout=15, follow_redirects=False, trust_env=False) as client:
        with client.stream("GET", (FRONTEND if frontend else BACKEND) + path) as response:
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > 8_000_000:
                    raise ValueError("Response exceeds size limit")
    import json
    return json.loads(data)
