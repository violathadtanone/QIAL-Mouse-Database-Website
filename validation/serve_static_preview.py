"""Serve compiled static assets locally under a GitHub Pages-style prefix.

Run: python -m validation.serve_static_preview --port 4174
Then: QIAL_PREVIEW_URL=http://127.0.0.1:4174/qial-preview/ npm run test:browser
This is a local verification tool, not an application backend or deployment.
"""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from .http_client import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4174)
    parser.add_argument("--prefix", default="/qial-preview/")
    args = parser.parse_args()
    directory = ROOT / "frontend/dist"
    if not (directory / "index.html").exists():
        parser.error("Run the frontend production build first")
    prefix = "/" + args.prefix.strip("/") + "/"

    class PreviewHandler(SimpleHTTPRequestHandler):
        def translate_path(self, path):
            path = urlsplit(path).path
            if not path.startswith(prefix):
                return str(directory / "__outside_preview_prefix__")
            return super().translate_path(path[len(prefix) - 1 :])

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(
        ("127.0.0.1", args.port), partial(PreviewHandler, directory=str(directory))
    )
    print(f"Static preview: http://127.0.0.1:{args.port}{prefix}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
