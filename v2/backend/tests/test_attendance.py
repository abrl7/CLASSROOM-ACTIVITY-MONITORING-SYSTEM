def create_classroom(client, name="BoCE8"):
    response = client.post("/classrooms", json={"name": name, "capacity": 40})
    assert response.status_code == 201
    return response.json()["id"]


def create_student(client, name):
    response = client.post("/students", json={"name": name})
    assert response.status_code == 201
    return response.json()["id"]


def enroll(client, classroom_id, student_id, roll_number):
    response = client.post(
        f"/classrooms/{classroom_id}/students",
        json={"student_id": student_id, "roll_number": roll_number},
    )
    assert response.status_code == 201


def start_session(client, classroom_id, title="DBMS lecture 1"):
    response = client.post(f"/classrooms/{classroom_id}/sessions", json={"title": title})
    assert response.status_code == 201
    return response.json()["id"]


def mark_present(client, session_id, student_id):
    return client.post(f"/sessions/{session_id}/attendance", json={"student_id": student_id})


def test_new_session_is_running(make_client):
    asha = make_client("asha")
    classroom = create_classroom(asha)

    session = start_session(asha, classroom)

    response = asha.get(f"/sessions/{session}")
    assert response.status_code == 200
    assert response.json()["ended_at"] is None
    assert [s["id"] for s in asha.get(f"/classrooms/{classroom}/sessions").json()] == [session]


def test_session_can_only_be_ended_once(make_client):
    asha = make_client("asha")
    session = start_session(asha, create_classroom(asha))

    first = asha.post(f"/sessions/{session}/end")
    second = asha.post(f"/sessions/{session}/end")

    assert first.status_code == 200
    assert first.json()["ended_at"] is not None
    assert second.status_code == 409


def test_absent_student_is_listed_without_a_time(make_client):
    asha = make_client("asha")
    classroom = create_classroom(asha)
    sita = create_student(asha, "Sita")
    ram = create_student(asha, "Ram")
    enroll(asha, classroom, sita, "1")
    enroll(asha, classroom, ram, "2")
    session = start_session(asha, classroom)

    assert mark_present(asha, session, sita).status_code == 201

    response = asha.get(f"/sessions/{session}/attendance")
    assert response.status_code == 200
    rows = response.json()
    assert [row["name"] for row in rows] == ["Sita", "Ram"]
    assert rows[0]["first_seen_at"] is not None
    assert rows[1]["first_seen_at"] is None


def test_attendance_belongs_to_one_session(make_client):
    asha = make_client("asha")
    classroom = create_classroom(asha)
    sita = create_student(asha, "Sita")
    enroll(asha, classroom, sita, "1")
    monday = start_session(asha, classroom, "Monday")
    tuesday = start_session(asha, classroom, "Tuesday")

    assert mark_present(asha, monday, sita).status_code == 201

    assert asha.get(f"/sessions/{monday}/attendance").json()[0]["first_seen_at"] is not None
    assert asha.get(f"/sessions/{tuesday}/attendance").json()[0]["first_seen_at"] is None


def test_marking_returns_the_roll_number_for_this_classroom(make_client):
    asha = make_client("asha")
    sita = create_student(asha, "Sita")
    first = create_classroom(asha, "BoCE8")
    second = create_classroom(asha, "BoCE9")
    enroll(asha, first, sita, "12")
    enroll(asha, second, sita, "3")

    in_first = mark_present(asha, start_session(asha, first), sita)
    in_second = mark_present(asha, start_session(asha, second), sita)

    assert in_first.json()["roll_number"] == "12"
    assert in_second.json()["roll_number"] == "3"


def test_student_who_is_not_enrolled_cannot_be_marked(make_client):
    asha = make_client("asha")
    session = start_session(asha, create_classroom(asha))
    outsider = create_student(asha, "Hari")

    response = mark_present(asha, session, outsider)

    assert response.status_code == 404
    assert response.json()["detail"] != "Not Found"  # our own message, not a missing route


def test_student_cannot_be_marked_twice(make_client):
    asha = make_client("asha")
    classroom = create_classroom(asha)
    sita = create_student(asha, "Sita")
    enroll(asha, classroom, sita, "1")
    session = start_session(asha, classroom)

    assert mark_present(asha, session, sita).status_code == 201
    assert mark_present(asha, session, sita).status_code == 409

    assert len(asha.get(f"/sessions/{session}/attendance").json()) == 1


def test_attendance_can_be_undone(make_client):
    asha = make_client("asha")
    classroom = create_classroom(asha)
    sita = create_student(asha, "Sita")
    enroll(asha, classroom, sita, "1")
    session = start_session(asha, classroom)
    assert mark_present(asha, session, sita).status_code == 201

    response = asha.delete(f"/sessions/{session}/attendance/{sita}")

    assert response.status_code == 204
    assert asha.get(f"/sessions/{session}/attendance").json()[0]["first_seen_at"] is None
    assert asha.delete(f"/sessions/{session}/attendance/{sita}").status_code == 404


def test_other_teacher_cannot_use_my_session(make_client):
    asha = make_client("asha")
    bikash = make_client("bikash")
    classroom = create_classroom(asha)
    sita = create_student(asha, "Sita")
    enroll(asha, classroom, sita, "1")
    session = start_session(asha, classroom)

    assert bikash.get(f"/classrooms/{classroom}/sessions").status_code == 404
    assert bikash.get(f"/sessions/{session}").status_code == 404
    assert bikash.post(f"/sessions/{session}/end").status_code == 404
    assert bikash.get(f"/sessions/{session}/attendance").status_code == 404
    assert mark_present(bikash, session, sita).status_code == 404

    assert asha.get(f"/sessions/{session}").json()["ended_at"] is None
    assert asha.get(f"/sessions/{session}/attendance").json()[0]["first_seen_at"] is None


def test_classroom_with_sessions_cannot_be_deleted(make_client):
    asha = make_client("asha")
    classroom = create_classroom(asha)
    start_session(asha, classroom)

    response = asha.delete(f"/classrooms/{classroom}")

    assert response.status_code == 409
    assert asha.get(f"/classrooms/{classroom}").status_code == 200
