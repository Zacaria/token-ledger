import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SNAPSHOTS = Path(__file__).parent / "snapshots"
OFFERS = {
    data["model"]["id"]: data
    for p in sorted(SNAPSHOTS.glob("*.json"))
    if (data := json.loads(p.read_bytes()))
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        if url.path == "/models":
            term = query.get("search", [""])[0].casefold()
            rows = [
                {"id": key, "name": value["model"]["name"]}
                for key, value in OFFERS.items()
                if term in (key + " " + value["model"]["name"]).casefold()
            ]
            body = json.dumps({"count": len(rows), "models": rows[:50]}).encode()
        elif url.path == "/history" and query.get("model", [""])[0] in OFFERS:
            model = query["model"][0]
            history_file = Path(__file__).parent / "history" / "deepseek-v3.2.json"
            history = (
                json.loads(history_file.read_text()) if model == "deepseek/deepseek-v3.2" else []
            )
            body = json.dumps(
                {
                    "model": OFFERS[model]["model"],
                    "days": 90,
                    "granularity": "day",
                    "history": history,
                }
            ).encode()
        elif (
            url.path == "/cheapest"
            and query.get("limit") == ["1"]
            and query.get("model", [""])[0] in OFFERS
        ):
            body = json.dumps(OFFERS[query["model"][0]]).encode()
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8081), Handler).serve_forever()
