import uvicorn
from backend.config import HOST, PORT

if __name__ == "__main__":
    print(f"\n=== Praja Connect running at http://{HOST}:{PORT} ===")
    print(f"API Swagger Docs: http://{HOST}:{PORT}/docs\n")
    uvicorn.run("backend.main:app", host=HOST, port=PORT, reload=False)
