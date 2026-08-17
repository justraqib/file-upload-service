from fastapi import FastAPI
from app.routes.upload import router as upload_router
from fastapi.staticfiles import StaticFiles


app = FastAPI()

app.mount(
    "/frontend",
    StaticFiles(directory="frontend"),
    name="frontend"
)



app.include_router(upload_router)


@app.get("/health")
def health():
    return {"message": "API is working"}