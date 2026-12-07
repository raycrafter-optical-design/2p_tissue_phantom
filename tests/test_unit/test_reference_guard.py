"""Tests for the hook that keeps Zemax reference output from being edited.

Adapted from evaluation's ``test_reference_guard.py`` to this repository's layout, where a set's
old runs are kept in ``<set>/superseded/<stamp>/<point>/`` inside ``Zemax_reference_output``.
"""

import subprocess

from phantom_tools.reference_guard import kept_in_superseded, reference_problems, staged_changes

SET = "zemax_runs/z1_sample_only/Zemax_reference_output/quick"
POINT = "fresnel/ls_097.90um/depth_0400um"
REFERENCE = f"{SET}/{POINT}/meta.json"


def git(repo, *arguments):
    subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True)


def make_repo_with_reference(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    reference = tmp_path / REFERENCE
    reference.parent.mkdir(parents=True)
    reference.write_text('{"escape_fraction": 0.123}\n' * 20, encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "first run")
    return reference


def test_adding_reference_output_is_allowed():
    assert reference_problems([["A", REFERENCE]]) == []


def test_other_files_may_change_freely():
    assert reference_problems([["M", "phantom_tools/zemax/scatter_layout.py"]]) == []


def test_editing_or_deleting_reference_output_is_refused(tmp_path):
    reference = make_repo_with_reference(tmp_path)
    reference.write_text('{"escape_fraction": 0.999}\n', encoding="utf-8")
    other = tmp_path / "zemax_runs" / "z0_capability_check" / "Zemax_reference_output" / "p.json"
    other.parent.mkdir(parents=True)
    other.write_text("{}\n", encoding="utf-8")
    git(tmp_path, "add", ".")

    assert reference_problems(staged_changes(tmp_path)) == [f"modified: {REFERENCE}"]

    git(tmp_path, "rm", "-q", "--cached", REFERENCE)
    assert reference_problems(staged_changes(tmp_path)) == [f"deleted: {REFERENCE}"]


def test_any_folder_ending_reference_output_is_guarded():
    assert reference_problems([["M", "somewhere/Authors_reference_output/x.csv"]]) != []
    assert reference_problems([["M", "somewhere/reference_output_notes/x.csv"]]) == []


def test_moving_output_into_superseded_is_allowed_but_elsewhere_is_not(tmp_path):
    make_repo_with_reference(tmp_path)
    superseded = f"{SET}/superseded/20261207T100000Z/{POINT}/meta.json"
    (tmp_path / superseded).parent.mkdir(parents=True)
    git(tmp_path, "mv", REFERENCE, superseded)
    assert reference_problems(staged_changes(tmp_path)) == []

    git(tmp_path, "mv", superseded, "zemax_runs/z1_sample_only/meta.json")
    git(tmp_path, "add", "-A")
    assert reference_problems(staged_changes(tmp_path)) == [f"moved: {REFERENCE}"]


def test_a_new_run_over_an_old_one_is_allowed_if_the_old_one_is_kept_in_superseded(tmp_path):
    reference = make_repo_with_reference(tmp_path)
    copy = tmp_path / SET / "superseded" / "20261207T100000Z" / POINT / "meta.json"
    copy.parent.mkdir(parents=True)
    copy.write_text(reference.read_text(encoding="utf-8"), encoding="utf-8")
    reference.write_text('{"escape_fraction": 0.999}\n', encoding="utf-8")
    git(tmp_path, "add", ".")

    changes = staged_changes(tmp_path)
    assert reference_problems(changes) == [f"modified: {REFERENCE}"]
    assert reference_problems(changes, kept_in_superseded(tmp_path, changes)) == []


def test_a_new_run_is_refused_if_the_kept_copy_is_not_the_old_content(tmp_path):
    reference = make_repo_with_reference(tmp_path)
    copy = tmp_path / SET / "superseded" / "x" / POINT / "meta.json"
    copy.parent.mkdir(parents=True)
    copy.write_text("something else\n", encoding="utf-8")
    reference.write_text('{"escape_fraction": 0.999}\n', encoding="utf-8")
    git(tmp_path, "add", ".")
    changes = staged_changes(tmp_path)
    assert reference_problems(changes, kept_in_superseded(tmp_path, changes)) == [
        f"modified: {REFERENCE}"
    ]
