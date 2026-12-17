import json
import shutil
import sqlite3
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "templates/business-resilience.v1.json"
V1 = json.loads((ROOT / SOURCE).read_text(encoding="utf8"))
PROBE = """
require 'src/Database.php';
require 'src/ScoringEngine.php';
$request = json_decode(stream_get_contents(STDIN), true, 512, JSON_THROW_ON_ERROR);
try {
    $engine = new ScoringEngine(Database::connect(), $request['template'], $request['version']);
    echo json_encode($engine->score($request['answers']), JSON_THROW_ON_ERROR);
} catch (InvalidArgumentException | OutOfBoundsException | UnexpectedValueException $e) {
    echo json_encode(['error' => get_class($e), 'message' => $e->getMessage()]);
}
"""


@pytest.fixture
def project(tmp_path):
    for name in [SOURCE, "database/schema.sql", "tools/init_db.py", "src/Database.php",
                 "src/ScoringEngine.php", "public/scoring.php"]:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / name, tmp_path / name)
    subprocess.run([sys.executable, "tools/init_db.py"], cwd=tmp_path, check=True)
    return tmp_path


def answers(default="ready", **overrides):
    return [{"question_id": q["id"], "option_id": overrides.get(q["id"], default)}
            for q in V1["questions"]]


def score(project, rows, version=1, template=V1["id"]):
    payload = {"version": version, "template": template, "answers": rows, "score": 99}
    result = subprocess.run(["php", "-r", PROBE], cwd=project, text=True, check=True,
                            input=json.dumps(payload), capture_output=True)
    assert not result.stderr
    return json.loads(result.stdout)


def publish(project, definition, version=2, published=True):
    db = sqlite3.connect(project / "var/development.sqlite")
    try:
        db.execute("""INSERT INTO assessment_versions(template_id, version, definition, published_at)
                      VALUES (?, ?, ?, CASE WHEN ? THEN CURRENT_TIMESTAMP END)""",
                   (V1["id"], version, json.dumps(definition), published))
        db.commit()
    finally:
        db.close()


@pytest.mark.parametrize("ready,expected,band", [
    (0, 0, "Highly vulnerable"), (3, 20, "Significant exposure"),
    (6, 40, "Room for improvement"), (9, 60, "Generally resilient"),
    (12, 80, "Strong resilience"), (15, 100, "Strong resilience"),
])
def test_bands(project, ready, expected, band):
    result = score(project, answers()[:ready] + answers("unknown")[ready:])
    assert (result["score"], result["band"]) == (expected, band)
    if ready == 0:
        assert set(result["category_scores"].values()) == {0}
        assert [r["question_id"] for r in result["priority_risks"]] == ["backup", "cash", "mfa"]
    if ready == 15:
        assert set(result["category_scores"].values()) == {100}
        assert result["priority_risks"] == result["recommendations"] == []


def test_exclusions_and_personalised_actions(project):
    rows = answers(employee="na", owner="partial", supplier="na", premises="na",
                   backup="unknown", customer="unprepared", plan="partial")
    result = score(project, rows[::-1])
    assert result["score"] == 78  # 28/36 applicable points
    assert result["category_scores"] == dict(technology=67, people=83, finance=67,
                                             operations=100, preparedness=89)
    assert result["priority_risks"] == [
        dict(question_id="backup", option_id="unknown", recommendation=V1["questions"][1]["recommendation"])
    ]
    assert [a["question_id"] for a in result["recommendations"]] == ["customer", "owner", "plan"]
    assert result["recommendations"][0]["recommendation"] == V1["questions"][7]["recommendation"]
    strong = score(project, answers(mfa="unprepared"))
    assert strong["score"] == 93 and strong["priority_risks"][0]["question_id"] == "mfa"


@pytest.mark.parametrize("rows,reason", [
    (answers()[1:], "Missing"), (answers() + answers()[:1], "Duplicate"),
    (answers()[:-1] + answers()[:1], "Duplicate"),
    (answers() + [dict(question_id="extra", option_id="ready")], "unexpected"),
    (answers(computer="na"), "Invalid option"), (answers(employee="other"), "Invalid option"),
    (answers(computer=0), "Malformed"), (answers(computer=None), "Malformed"),
    ([None], "Malformed"), ([{"question_id": "computer"}], "Malformed"),
    ([dict(answers()[0], score=100)] + answers()[1:], "Malformed"),
    ({"computer": "ready"}, "list"),
])
def test_invalid(project, rows, reason):
    result = score(project, rows)
    assert result["error"] == "InvalidArgumentException"
    assert reason in result["message"]


def test_published_version_isolation(project):
    second = deepcopy(V1)
    second["version"] = 2
    second["questions"] = second["questions"][:1]
    question = second["questions"][0]
    question["options"][0]["points"] = 8
    question["options"][1].update(id="new", points=5)
    question["options"].append(dict(id="na", points=None))
    second["scoring"]["bands"][3]["label"] = "Version two"
    publish(project, second)
    publish(project, dict(second, version=3), 3, published=False)
    result = score(project, answers(computer="new")[:1], 2)
    assert (result["version"], result["score"], result["band"]) == (2, 63, "Version two")
    assert result["category_scores"]["technology"] == 63  # 62.5 rounds up
    assert result["category_scores"]["people"] is None
    result = score(project, answers(computer="na")[:1], 2)
    assert result["score"] is None and result["band"] == "Unscored"
    assert not result["recommendations"] and not result["priority_risks"]
    assert score(project, answers(computer="new"))["error"] == "InvalidArgumentException"
    assert score(project, answers()[:1], 3)["error"] == "OutOfBoundsException"
    assert score(project, answers(), 4)["error"] == "OutOfBoundsException"
    assert score(project, answers(), template="other")["error"] == "OutOfBoundsException"
    assert score(project, answers())["score"] == 100


def test_invalid_definitions(project):
    wrong = deepcopy(V1)
    publish(project, wrong)
    wrong["version"] = 3
    wrong["questions"].append(wrong["questions"][0])
    publish(project, wrong, 3)
    wrong["questions"].pop()
    wrong["version"] = 4
    wrong["scoring"]["bands"][1]["min"] = 19
    publish(project, wrong, 4)
    for version in [2, 3, 4]:
        assert score(project, answers(), version)["error"] == "UnexpectedValueException"


def test_demo_ignores_supplied_results(project):
    code = "$_GET = ['score'=>100, 'version'=>99]; require 'public/scoring.php';"
    html = subprocess.check_output(["php", "-r", code], cwd=project).decode()
    assert "72%" in html and "Generally resilient" in html
    assert "Priority risks" in html and "Other actions" in html
