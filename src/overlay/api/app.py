from fastapi import FastAPI


app = FastAPI(title="Overlay API")


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
