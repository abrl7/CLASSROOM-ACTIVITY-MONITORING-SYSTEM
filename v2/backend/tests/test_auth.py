def test_register_response_hides_password(make_client):
    client = make_client()

    response = client.post(
        "/auth/register",
        json={"name": "asha", "email": "asha@test.example.com", "password": "test-password"},
    )

    assert response.status_code == 201
    assert response.json()["email"] == "asha@test.example.com"
    assert "password" not in response.json()
    assert "password_hash" not in response.json()


def test_register_same_email_in_capitals_gives_conflict(make_client):
    make_client("asha")
    visitor = make_client()

    response = visitor.post(
        "/auth/register",
        json={"name": "other", "email": "ASHA@TEST.EXAMPLE.COM", "password": "test-password"},
    )

    assert response.status_code == 409


def test_login_with_wrong_password_is_rejected(make_client):
    make_client("asha")
    visitor = make_client()

    response = visitor.post(
        "/auth/login",
        json={"email": "asha@test.example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert visitor.get("/auth/me").status_code == 401


def test_logout_ends_the_login(make_client):
    asha = make_client("asha")
    assert asha.get("/auth/me").status_code == 200

    response = asha.post("/auth/logout")

    assert response.status_code == 204
    assert asha.get("/auth/me").status_code == 401
