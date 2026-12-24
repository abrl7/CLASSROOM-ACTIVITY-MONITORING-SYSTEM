# Database design

PostgreSQL database `cam_v2`. Tables are created by Alembic migrations, never by hand.

```
users ──1:N──▶ classrooms ──1:N──▶ sessions ──1:N──▶ attendance
                   │                   │                 ▲
                  1:N                 1:N               N:1
                   ▼                   ▼                 │
              enrollments       behaviour_events         │
                   ▲                   ▲                 │
                  N:1            N:1 (optional)          │
                   └─────────────── students ────────────┘
```

Also: users 1:N students (`students.owner_id`).

"FK" means foreign key: the value must exist in the other table.

## users
A teacher or organiser who can log in.

| Column | Type | Rules | Why |
|---|---|---|---|
| id | integer | primary key | |
| name | string(100) | not null | |
| email | string(255) | not null, unique | Used to log in, so two users can't share one |
| password_hash | string(255) | not null | The real password is never stored |
| created_at | timestamp | not null, default now | |

## classrooms
One class or group, owned by one teacher.

| Column | Type | Rules | Why |
|---|---|---|---|
| id | integer | primary key | |
| owner_id | integer | FK → users.id, not null, on delete restrict | Teachers see only their own classrooms |
| name | string(100) | not null | |
| capacity | integer | not null, > 0 | |
| created_at | timestamp | not null, default now | |

Unique together: `(owner_id, name)`. Two teachers can both have "BoCE8", but one teacher can't have it twice.

## students
A person who can be marked present. Students do not log in.

| Column | Type | Rules | Why |
|---|---|---|---|
| id | integer | primary key | |
| owner_id | integer | FK → users.id, not null, on delete restrict | Keeps each teacher's student list private |
| name | string(100) | not null | |
| created_at | timestamp | not null, default now | |

## enrollments
Junction table: which student is in which classroom (many-to-many).

| Column | Type | Rules | Why |
|---|---|---|---|
| id | integer | primary key | |
| classroom_id | integer | FK → classrooms.id, not null, on delete cascade | |
| student_id | integer | FK → students.id, not null, on delete cascade | |
| roll_number | string(20) | not null | A student can have a different roll number in each class |

Unique together:
- `(classroom_id, student_id)`: nobody is enrolled twice in the same class.
- `(classroom_id, roll_number)`: no two students in a class share a roll number.

## sessions
One class or seminar that was monitored.

| Column | Type | Rules | Why |
|---|---|---|---|
| id | integer | primary key | |
| classroom_id | integer | FK → classrooms.id, not null, on delete restrict | A classroom with history can't be deleted by accident |
| title | string(200) | not null | For example "DBMS lecture 4" |
| started_at | timestamp | not null, default now | |
| ended_at | timestamp | null while running, otherwise after started_at | |

There is no teacher_id: the classroom already leads to the teacher.

## attendance
One row means "this student was present in this session".

| Column | Type | Rules | Why |
|---|---|---|---|
| id | integer | primary key | |
| session_id | integer | FK → sessions.id, not null, on delete cascade | |
| student_id | integer | FK → students.id, not null, on delete cascade | |
| first_seen_at | timestamp | not null, default now | Shows who arrived late |

Unique together: `(session_id, student_id)`. Nobody can be marked present twice.

Absent students have no row. Absent = enrolled in the classroom, but no attendance row for the session.

## behaviour_events
One continuous stretch of a behaviour, not one row per frame.

| Column | Type | Rules | Why |
|---|---|---|---|
| id | integer | primary key | |
| session_id | integer | FK → sessions.id, not null, on delete cascade | |
| student_id | integer | FK → students.id, can be null, on delete cascade | Null when the face isn't recognised |
| track_id | integer | not null | The tracker's temporary number for a person in this session |
| behaviour | string(50) | not null | For example "using_phone" |
| confidence | float | not null, between 0 and 1 | How sure the model was |
| started_at | timestamp | not null | |
| ended_at | timestamp | not null, not before started_at | The row is saved when the behaviour stops |

Start and end times are stored instead of a frame count, because the same number of frames means a different duration at a different FPS.

## What happens on delete

- **Remove a student from a class:** delete the enrollment. Their history stays.
- **Delete a student completely:** their enrollments, attendance and behaviour events are deleted too.
- **Delete a classroom that has sessions, or a user who owns classrooms or students:** blocked.
