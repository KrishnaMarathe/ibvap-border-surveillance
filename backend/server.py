"""Compatibility launcher. Run `python -m backend.server` from the project root."""
from .app import app
from .config import HOST, PORT
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
