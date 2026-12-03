import json

from freereport import cli
from test_pipeline import SAMPLE, FakeBackend


def test_assistant_mode_hands_out_tasks_then_writes_the_report(tmp_path, capsys):
    """Each run names one task; once every answer is saved, the report is written."""
    work, out, fake = tmp_path / "work", tmp_path / "reports", FakeBackend()
    argv = ["assistant", str(SAMPLE), "--work", str(work), "--out", str(out), "--blindspot"]
    steps = []
    while (code := cli.main(argv)) == 3:
        label = capsys.readouterr().out.split("NEXT STEP")[1].split("): ")[1].split("\n")[0]
        name = label.replace(" ", "_")
        task = (work / "tasks" / f"{name}.md").read_text()
        assert "## Your task" in task and str(work / "answers" / f"{name}.json") in task and "paper.pdf" in task
        (work / "answers" / f"{name}.json").write_text(json.dumps(fake.ask(label, "", task, {})))
        steps.append(label)
        assert len(steps) < 20
    assert code == 0 and steps == ["adversary", "adversary_blindspot", "data_auditor", "data_auditor_blindspot", "synthesis"]
    assert "DONE. 2 issue(s) found." in capsys.readouterr().out
    assert (out / "sample_paper.pdf").exists() and "Missing 2ab term" in (out / "sample_paper.md").read_text()


def test_assistant_mode_explains_a_bad_answer(tmp_path, capsys):
    work = tmp_path / "work"
    argv = ["assistant", str(SAMPLE), "--work", str(work), "--out", str(tmp_path)]
    assert cli.main(argv) == 3
    (work / "answers" / "adversary.json").write_text('{"findings": [{"id": "M1"}]}')
    assert cli.main(argv) == 2
    assert "does not follow the schema" in capsys.readouterr().err


def test_assistant_mode_runs_the_council_with_a_journal(tmp_path, capsys):
    work, fake = tmp_path / "work", FakeBackend()
    argv = ["assistant", str(SAMPLE), "--work", str(work), "--out", str(tmp_path / "r"), "--journal", "JIE"]
    steps = []
    while (code := cli.main(argv)) == 3:
        label = capsys.readouterr().out.split("NEXT STEP")[1].split("): ")[1].split("\n")[0]
        name = label.replace(" ", "_")
        task = (work / "tasks" / f"{name}.md").read_text()
        (work / "answers" / f"{name}.json").write_text(json.dumps(fake.ask(label, "", task, {})))
        steps.append(label)
    assert code == 0 and steps[-1] == "council_executive" and len(steps) == 9
    assert "JIE" in (work / "tasks" / "council_executive.md").read_text()
    assert "### Fit with JIE" in (tmp_path / "r" / "sample_paper.md").read_text()


def test_assistant_keeps_the_verification_file_beside_the_report(tmp_path, capsys):
    work, out, fake = tmp_path / "work", tmp_path / "reports", FakeBackend()
    argv = ["assistant", str(SAMPLE), "--work", str(work), "--out", str(out)]
    while cli.main(argv) == 3:
        label = capsys.readouterr().out.split("NEXT STEP")[1].split("): ")[1].split("\n")[0]
        answer = fake.ask(label, "", "", {})
        if label == "synthesis":
            answer["checked_correct"] = ["the expansion in Eq. (2)"]
        (work / "answers" / f"{label}.json").write_text(json.dumps(answer))
        (work / "verification.md").write_text("## adversary M1\n    print((1+2)**2)\n    9\n")
    md = (out / "sample_paper.md").read_text()
    assert (out / "sample_paper_verification.md").read_text().startswith("## adversary M1")
    assert "sample_paper_verification.md" in md and "print(" not in md
    assert "### Checked and found correct\n\n- the expansion in Eq. (2)" in md
    assert md.index("### Main comments") < md.index("Missing 2ab term")


def test_first_step_shows_the_privacy_note(tmp_path, capsys):
    main, paper = cli.main, SAMPLE
    work = tmp_path / "work"
    assert main(["assistant", str(paper), "--work", str(work), "--out", str(tmp_path / "out")]) == 3
    first = capsys.readouterr().out
    assert "PRIVACY" in first and "Improve the model for everyone" in first
    (work / "answers").mkdir(exist_ok=True)
    (work / "answers" / "dummy.json").write_text("{}")
    main(["assistant", str(paper), "--work", str(work), "--out", str(tmp_path / "out")])
    assert "PRIVACY" not in capsys.readouterr().out
