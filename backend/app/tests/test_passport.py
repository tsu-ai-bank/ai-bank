from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from src.schemas.passport import ProjectPassport
from src.schemas.passport_generation import PassportGenerationResult, PassportSource


def test_passport_has_title_and_seven_sections(
    passport_payload: dict[str, Any],
) -> None:
    passport = ProjectPassport.model_validate(passport_payload)
    assert set(passport.model_dump()) == {
        "title",
        "backlog",
        "roles",
        "effort",
        "course_routing",
        "stack",
        "business_value",
        "custdev_guide",
    }
    assert passport.title == passport_payload["title"]
    assert ProjectPassport.model_validate_json(passport.model_dump_json()) == passport


@pytest.mark.parametrize(
    "section",
    [
        "title",
        "backlog",
        "roles",
        "effort",
        "course_routing",
        "stack",
        "business_value",
        "custdev_guide",
    ],
)
def test_every_section_is_required(
    passport_payload: dict[str, Any], section: str
) -> None:
    passport_payload.pop(section)
    with pytest.raises(ValidationError):
        ProjectPassport.model_validate(passport_payload)


@pytest.mark.parametrize(
    "path,value",
    [
        (("roles",), []),
        (("business_value",), "   "),
        (("custdev_guide",), []),
        (("effort", "total_hours"), 0),
        (("effort", "total_hours"), True),
        (("backlog", 0, "number"), 2),
        (("backlog", 0, "tasks"), []),
        (("stack", "web"), []),
        (("stack", "unknown"), "unexpected"),
    ],
)
def test_invalid_nested_content_is_rejected(
    passport_payload: dict[str, Any], path: tuple, value: Any
) -> None:
    payload = deepcopy(passport_payload)
    target = payload
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValidationError):
        ProjectPassport.model_validate(payload)


@pytest.mark.parametrize("title", ["", "   ", "\t\n"])
def test_blank_title_is_rejected(passport_payload: dict[str, Any], title: str) -> None:
    passport_payload["title"] = title
    with pytest.raises(ValidationError) as error:
        ProjectPassport.model_validate(passport_payload)
    assert error.value.errors()[0]["loc"] == ("title",)
    assert error.value.errors()[0]["type"] == "string_too_short"


@pytest.mark.parametrize("courses", [[1], [1, 2, 3, 4], [1, 3]])
def test_course_routing_accepts_one_to_four_distinct_courses(
    passport_payload: dict[str, Any], courses: list[int]
) -> None:
    passport_payload["course_routing"] = [
        {"course": course, "rationale": f"Подходит для {course} курса"}
        for course in courses
    ]
    passport = ProjectPassport.model_validate(passport_payload)
    assert [route.course for route in passport.course_routing] == courses


@pytest.mark.parametrize(
    "courses,error_type", [([], "too_short"), ([1, 2, 3, 4, 1], "too_long")]
)
def test_course_routing_rejects_invalid_length(
    passport_payload: dict[str, Any], courses: list[int], error_type: str
) -> None:
    passport_payload["course_routing"] = [
        {"course": course, "rationale": f"Подходит для {course} курса"}
        for course in courses
    ]
    with pytest.raises(ValidationError) as error:
        ProjectPassport.model_validate(passport_payload)
    assert error.value.errors()[0]["loc"] == ("course_routing",)
    assert error.value.errors()[0]["type"] == error_type


def test_course_routing_rejects_duplicate_course_with_different_rationales(
    passport_payload: dict[str, Any],
) -> None:
    passport_payload["course_routing"] = [
        {"course": 2, "rationale": "Нужны основы программирования"},
        {"course": 2, "rationale": "Нужны навыки проектирования API"},
    ]
    with pytest.raises(ValidationError) as error:
        ProjectPassport.model_validate(passport_payload)
    assert error.value.errors()[0]["type"] == "value_error"


@pytest.mark.parametrize("course", [0, 5, -1, True, 1.0, "1", None])
def test_course_routing_requires_integer_course_from_one_to_four(
    passport_payload: dict[str, Any], course: Any
) -> None:
    passport_payload["course_routing"][0]["course"] = course
    with pytest.raises(ValidationError) as error:
        ProjectPassport.model_validate(passport_payload)
    assert error.value.errors()[0]["loc"] == ("course_routing", 0, "course")


@pytest.mark.parametrize("status", ["GENERATED", "ERROR"])
def test_result_cannot_have_an_incomplete_outcome(
    passport_source: PassportSource, status: str
) -> None:
    with pytest.raises(ValidationError):
        PassportGenerationResult(source=passport_source, status=status)
