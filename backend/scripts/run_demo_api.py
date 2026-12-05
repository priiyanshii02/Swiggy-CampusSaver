"""Run the backend against the isolated demo database and local signing key."""
from scripts.demo_support import load_demo_environment
import argparse

load_demo_environment()

import uvicorn

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    arguments = parser.parse_args()
    uvicorn.run("app.main:app", host="127.0.0.1", port=arguments.port, reload=False)
