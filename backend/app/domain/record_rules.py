# Disciplines that have club records, per stroke code
RECORD_DISCIPLINES = [
    ("M", [50, 100, 200]),
    ("Z", [50, 100, 200]),
    ("P", [50, 100, 200]),
    ("K", [50, 100, 200, 400, 800, 1500]),
    ("O", [100, 200, 400]),
]

# (discipline_code, course_length) combinations that are skipped
EXCLUDED_DISCIPLINE_COURSES = {("100 O", 50)}
