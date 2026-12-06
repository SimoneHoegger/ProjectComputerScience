"""Scores how well two students fit together and returns the
best matches for the logged-in student.

Score breakdown (0 to 100 points):
  Courses        30  shared courses        (full at 3)
  Interests      25  shared interests      (full at 3)
  Availability   20  shared time slots     (full at 4)
  Goals          15  shared goals          (full at 2)
  Working style  10  same style, or one of them likes both

Students without any common language are never suggested,
because they could not talk to each other.
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import (
    AvailabilitySlot,
    ContactRequest,
    Course,
    Goal,
    Interest,
    Language,
    Programme,
    Student,
    WorkStyleOptions,
    student_availability,
    student_courses,
    student_goals,
    student_interests,
    student_languages,
)
from logic.profiles import DAYS, TIME_SLOTS, WORK_STYLE_LABELS

# (label, maximum points, number of shared items for full points)
CATEGORIES = [
    ("Courses", 30, 3),
    ("Interests", 25, 3),
    ("Availability", 20, 4),
    ("Goals", 15, 2),
    ("Working style", 10, None),
]
CATEGORY_ATTR = {
    "Courses": "courses",
    "Interests": "interests",
    "Availability": "availability",
    "Goals": "goals",
}

AVATAR_COLORS = ["#2F5D8A", "#8A3E00", "#6B3E8C", "#00692A", "#9C2B4A", "#3D5A3F", "#5A4A1E", "#1F5F6B"]
DAY_SHORT = {d: d[:3] for d in DAYS}


@dataclass
class Candidate:
    student_id: int
    first_name: str
    last_name: str
    age: int
    semester: int
    exchange_student: bool
    work_style: WorkStyleOptions
    programme_name: str
    study_level: str
    courses: set[int] = field(default_factory=set)
    interests: set[int] = field(default_factory=set)
    languages: set[int] = field(default_factory=set)
    goals: set[int] = field(default_factory=set)
    availability: set[int] = field(default_factory=set)


def load_candidates(db: Session) -> dict[int, Candidate]:
    """Loads every student with all their selections (6 queries)."""
    rows = db.execute(
        select(Student, Programme).join(Programme, Student.programme_id == Programme.programme_id)
    ).all()
    candidates = {
        s.student_id: Candidate(
            student_id=s.student_id,
            first_name=s.first_name,
            last_name=s.last_name,
            age=s.age,
            semester=s.semester,
            exchange_student=s.exchange_student,
            work_style=s.work_style,
            programme_name=p.programme_name,
            study_level=p.study_level.value,
        )
        for s, p in rows
    }
    links = {
        "courses": student_courses.c.course_id,
        "interests": student_interests.c.interest_id,
        "languages": student_languages.c.language_id,
        "goals": student_goals.c.goal_id,
        "availability": student_availability.c.slot_id,
    }
    for attr, column in links.items():
        for student_id, option_id in db.execute(select(column.table.c.student_id, column)):
            if student_id in candidates:
                getattr(candidates[student_id], attr).add(option_id)
    return candidates


def work_styles_fit(a: WorkStyleOptions, b: WorkStyleOptions) -> bool:
    return a == b or WorkStyleOptions.BOTH in (a, b)


def score_pair(me: Candidate, other: Candidate) -> dict | None:
    """Points per category, or None if the two share no language."""
    if not me.languages & other.languages:
        return None
    breakdown = []
    for label, max_points, full_at in CATEGORIES:
        if label == "Working style":
            points = max_points if work_styles_fit(me.work_style, other.work_style) else 0
        else:
            attr = CATEGORY_ATTR[label]
            shared = len(getattr(me, attr) & getattr(other, attr))
            points = round(max_points * min(shared / full_at, 1.0))
        breakdown.append({"category": label, "points": points, "max": max_points})
    return {"score": sum(b["points"] for b in breakdown), "breakdown": breakdown}


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _reasons(me: Candidate, other: Candidate, names: dict) -> list[str]:
    reasons = []
    shared_courses = me.courses & other.courses
    if shared_courses:
        if len(shared_courses) == 1:
            reasons.append(f"You both take {names['courses'][next(iter(shared_courses))]}")
        else:
            reasons.append(f"You share {_plural(len(shared_courses), 'course')} this semester")
    shared_interests = sorted(names["interests"][i] for i in me.interests & other.interests)
    if shared_interests:
        reasons.append("You both like " + _join(shared_interests[:3]))
    shared_goals = sorted(names["goals"][g] for g in me.goals & other.goals)
    if shared_goals:
        reasons.append("Both looking to " + _join([g.lower() for g in shared_goals[:2]]))
    shared_slots = me.availability & other.availability
    if shared_slots:
        days = sorted({names["slots"][s][0] for s in shared_slots}, key=DAYS.index)
        reasons.append("Free at the same time on " + _join([DAY_SHORT[d] for d in days[:3]]))
    if me.work_style == other.work_style and me.work_style != WorkStyleOptions.BOTH:
        reasons.append("Same working style: " + WORK_STYLE_LABELS[me.work_style].lower())
    shared_languages = sorted(names["languages"][l] for l in me.languages & other.languages)
    reasons.append("You can talk in " + _join(shared_languages[:3]))
    return reasons[:3]


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _availability_text(slot_ids: set[int], names: dict) -> str:
    if not slot_ids:
        return "Not specified"
    slots = [names["slots"][s] for s in slot_ids]
    days = sorted({d for d, _ in slots}, key=DAYS.index)
    times = sorted({t for _, t in slots}, key=TIME_SLOTS.index)
    day_text = _join([DAY_SHORT[d] for d in days]).replace(" and ", " & ")
    return day_text + " · " + _join([t.lower() for t in times])


def _lookup_names(db: Session) -> dict:
    return {
        "courses": dict(db.execute(select(Course.course_id, Course.course_name)).all()),
        "interests": dict(db.execute(select(Interest.interest_id, Interest.interest_name)).all()),
        "languages": dict(db.execute(select(Language.language_id, Language.language_name)).all()),
        "goals": dict(db.execute(select(Goal.goal_id, Goal.goal_name)).all()),
        "slots": {
            s.slot_id: (s.day, s.time_slot) for s in db.scalars(select(AvailabilitySlot))
        },
    }


def find_matches(db: Session, me_id: int, limit: int = 20) -> list[dict]:
    """Best matches for the student `me_id`, highest score first."""
    candidates = load_candidates(db)
    me = candidates.get(me_id)
    if me is None:
        return []
    names = _lookup_names(db)
    contacted = set(db.scalars(
        select(ContactRequest.to_student_id).where(ContactRequest.from_student_id == me_id)
    ))

    scored = []
    for other in candidates.values():
        if other.student_id == me_id:
            continue
        result = score_pair(me, other)
        if result is not None:
            scored.append((result, other))
    scored.sort(key=lambda r: (-r[0]["score"], r[1].last_name, r[1].first_name))

    matches = []
    for result, other in scored[:limit]:
        matches.append({
            "student_id": other.student_id,
            "name": f"{other.first_name} {other.last_name[:1]}.",
            "initials": (other.first_name[:1] + other.last_name[:1]).upper(),
            "color": AVATAR_COLORS[other.student_id % len(AVATAR_COLORS)],
            "age": other.age,
            "programme": f"{other.study_level} · {other.programme_name}",
            "semester": other.semester,
            "exchange_student": other.exchange_student,
            "score": result["score"],
            "breakdown": result["breakdown"],
            "reasons": _reasons(me, other, names),
            "interests": sorted(names["interests"][i] for i in other.interests),
            "goals": sorted(names["goals"][g] for g in other.goals),
            "common_courses": sorted(names["courses"][c] for c in me.courses & other.courses),
            "languages": sorted(names["languages"][l] for l in other.languages),
            "work_style": WORK_STYLE_LABELS[other.work_style],
            "availability": _availability_text(other.availability, names),
            "contacted": other.student_id in contacted,
        })
    return matches
