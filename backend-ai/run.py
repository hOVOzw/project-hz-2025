import logging
import uvicorn

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s %(message)s", force=True)
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=False,
                timeout_graceful_shutdown=3, log_level="info")
