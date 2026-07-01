from fastapi.testclient import TestClient
from app.main import app
import os

client = TestClient(app)
response = client.get("/health")
print(f"Health status: {response.status_code}")
print(f"Health response: {response.json()}")
