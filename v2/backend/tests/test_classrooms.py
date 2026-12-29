def test_list_requires_login(make_client):
    client = make_client()

    response = client.get("/classrooms")

    assert response.status_code == 401


def test_user_cannot_delete_another_users_classroom(make_client):
    asha = make_client("asha")
    bikash = make_client("bikash")
    classroom = asha.post("/classrooms", json={"name": "BoCE8", "capacity": 40}).json()

    response = bikash.delete(f"/classrooms/{classroom['id']}")

    assert response.status_code == 404
    assert asha.get(f"/classrooms/{classroom['id']}").status_code == 200
    
def test_owner_can_delete_their_classroom(make_client):
    asha = make_client("asha")
    classroom = asha.post("/classrooms", json={"name": "BoCE8", "capacity": 40}).json()

    response = asha.delete(f"/classrooms/{classroom['id']}")

    assert response.status_code == 204
    assert asha.get(f"/classrooms/{classroom['id']}").status_code == 404
    
def test_list_classrooms_returns_only_users_classrooms(make_client):
    asha = make_client("asha")
    bikash = make_client("bikash")

    asha.post("/classrooms", json={"name": "BoCE8", "capacity": 40})
    bikash.post("/classrooms", json={"name": "BoCE9", "capacity": 50})

    response = asha.get("/classrooms")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "BoCE8"
    
def test_patch_with_partial_data(make_client):
    asha = make_client("asha")
    classroom = asha.post("/classrooms", json={"name": "BoCE8", "capacity": 40}).json()

    response = asha.patch(f"/classrooms/{classroom['id']}", json={"capacity": 50})

    assert response.status_code == 200
    assert response.json()["capacity"] == 50
    assert response.json()["name"] == "BoCE8"
    
def test_same_classroom_name_gives_conflict_different_users_can_have_same_classroom_name(make_client):
    asha = make_client("asha")
    bikash = make_client("bikash")

    asha.post("/classrooms", json={"name": "BoCE8", "capacity": 40})
    response = bikash.post("/classrooms", json={"name": "BoCE8", "capacity": 50})

    assert response.status_code == 201
    
    response2= asha.post("/classrooms", json={"name": "BoCE8", "capacity": 60})
    assert response2.status_code == 409