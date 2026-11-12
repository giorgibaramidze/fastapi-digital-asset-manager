from fastapi import FastAPI

app = FastAPI(title="Asset Manager API")


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return health status."""
    return {"status": "ok"}