import os

import uvicorn


def main() -> None:
    port = int(os.environ.get("QIAL_BACKEND_PORT", "8000"))
    if not 1 <= port <= 65535:
        raise ValueError("QIAL_BACKEND_PORT must be between 1 and 65535.")
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
