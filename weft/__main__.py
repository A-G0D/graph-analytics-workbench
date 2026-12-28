import argparse
import uvicorn

parser = argparse.ArgumentParser(description="Start Weft on the loopback interface.")
parser.add_argument("--port", type=int, default=8765)
args = parser.parse_args()
uvicorn.run(
    "weft.server:app",
    host="127.0.0.1",
    port=args.port,
    access_log=False,
    proxy_headers=False,
)
