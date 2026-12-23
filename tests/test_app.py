import pytest
import tempfile
import os
from app.app import app, init_db


@pytest.fixture
def client():
    fd, db_path = tempfile.mkstemp()
    os.close(fd)

    app.config["DATABASE"] = db_path
    app.config["TESTING"] = True

    init_db()

    with app.test_client() as client:
        yield client

    os.unlink(db_path)


def test_home(client):
    assert client.get("/").status_code == 200


def test_health(client):
    assert client.get("/health").status_code == 200


def test_register_invalid(client):
    response = client.post("/register", json={
        "username": "test",
        "password": "123"
    })
    assert response.status_code == 400


def test_register_success(client):
    response = client.post("/register", json={
        "username": "sohayb",
        "password": "SecurePass123!"
    })
    assert response.status_code == 201


def test_login_success(client):
    client.post("/register", json={
        "username": "sohayb",
        "password": "SecurePass123!"
    })

    response = client.post("/login", json={
        "username": "sohayb",
        "password": "SecurePass123!"
    })

    assert response.status_code == 200
