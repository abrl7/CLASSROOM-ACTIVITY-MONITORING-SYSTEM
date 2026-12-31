def test_teacher_cannot_enroll_another_teachers_student(make_client):
    asha = make_client("asha")
    bikash = make_client("bikash")
    classroom = asha.post("/classrooms", json={"name": "BoCE8", "capacity": 40}).json()
    student = bikash.post("/students", json={"name": "Sita"}).json()

    response = asha.post(
        f"/classrooms/{classroom['id']}/students",
        json={"student_id": student["id"], "roll_number": "1"},
    )

    assert response.status_code == 404
    assert asha.get(f"/classrooms/{classroom['id']}/students").json() == []
    
    
def test_same_student_cannot_be_enrolled_twice(make_client):
    client=make_client("asha")
    classroom=client.post("/classrooms",json={"name":"BoCE8","capacity":40}).json()
    student=client.post("/students",json={"name":"Sita"}).json()
    response1=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student["id"],"roll_number":"1"})
    assert response1.status_code==201
    response2=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student["id"],"roll_number":"2"})
    assert response2.status_code==409
    
def test_one_student_can_join_two_classrooms(make_client):
    client=make_client("ahsa")
    classroom1=client.post("/classrooms",json={"name":"bce1","capacity":40}).json()
    classroom2=client.post("/classrooms",json={"name":"bse1","capacity":40}).json()
    student=client.post("/students",json={"name":"abiral"}).json()
    response1=client.post(f"/classrooms/{classroom1['id']}/students",json={"student_id":student["id"],"roll_number":"1"})
    assert response1.status_code==201
    response2=client.post(f"/classrooms/{classroom2['id']}/students",json={"student_id":student["id"],"roll_number":"2"})
    assert response2.status_code==201
    
    
def test_unrolling_student_removes_from_the_enrollment_list_but_not_from_students_list(make_client):
    client=make_client("asha")
    classroom=client.post("/classrooms", json={"name":"bce1","capacity":40}).json()
    student=client.post("/students",json={"name":"abiral"}).json()
    response1=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student["id"],"roll_number":"1"})
    assert response1.status_code==201
    response2=client.delete(f"/classrooms/{classroom['id']}/students/{student['id']}")
    assert response2.status_code==204
    response3=client.get(f"/students/{student['id']}")
    assert response3.status_code==200
    
def test_deleting_student_removes_from_the_enrollment_list_but_classroom_still_exists(make_client):
    
    client=make_client("asha")
    classroom=client.post("/classrooms", json={"name":"bce1","capacity":40}).json()
    student=client.post("/students",json={"name":"abiral"}).json()
    response1=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student["id"],"roll_number":"1"})
    assert response1.status_code==201
    response2=client.delete(f"/students/{student['id']}")
    assert response2.status_code==204
    response3=client.get(f"/classrooms/{classroom['id']}/students")
    assert response3.status_code==200
    assert response3.json()==[]
    response4=client.get(f"/classrooms/{classroom['id']}")
    assert response4.status_code==200
    
def test_duplicate_roll_number_in_same_classroom_is_not_allowed(make_client):
    client=make_client("asha")
    classroom=client.post("/classrooms", json={"name":"bce1","capacity":40}).json()
    student1=client.post("/students",json={"name":"abiral"}).json()
    student2=client.post("/students",json={"name":"sita"}).json()
    response1=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student1["id"],"roll_number":"1"})
    assert response1.status_code==201
    response2=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student2["id"],"roll_number":"1"})
    assert response2.status_code==409
    
def test_maximum_capacity_of_classroom_is_enforced(make_client):
    client=make_client("asha")
    classroom=client.post("/classrooms", json={"name":"bce1","capacity":1}).json()
    student1=client.post("/students",json={"name":"abiral"}).json()
    student2=client.post("/students",json={"name":"sita"}).json()
    response1=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student1["id"],"roll_number":"1"})
    assert response1.status_code==201
    response2=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student2["id"],"roll_number":"2"})
    assert response2.status_code==409
   
   
def test_capacity_patch(make_client):
    client=make_client("ahsa")
    classroom=client.post("/classrooms",json={"name":"bce1","capacity":5}).json()
    student1=client.post("/students",json={"name":"abiral"}).json()
    student2=client.post("/students",json={"name":"sita"}).json()
    response1=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student1["id"],"roll_number":"1"})
    assert response1.status_code==201
    response2=client.post(f"/classrooms/{classroom['id']}/students",json={"student_id":student2["id"],"roll_number":"2"})
    assert response2.status_code==201
    response3=client.patch(f"/classrooms/{classroom['id']}",json={"capacity":1})
    assert response3.status_code==409
    response5=client.get(f"/classrooms/{classroom['id']}")
    assert response5.json()["capacity"]==5
    response4=client.patch(f"/classrooms/{classroom['id']}",json={"capacity":2})
    assert response4.status_code==200
    