"""The forbidden word and company names stay out of the repository and the printed text."""

from __future__ import annotations

import check_words

WORD = check_words.WORD_TEXT


def test_no_tracked_file_holds_a_forbidden_word() -> None:
    problems = [problem for path in check_words.tracked_files() for problem in check_words.check_file(path)]
    assert problems == []


def test_the_word_is_found_in_any_case_and_inside_identifiers() -> None:
    text = f"a {WORD}\nthe {WORD.upper()} log\nrun_{WORD}s()\nnothing here\n"
    assert [number for number, _ in check_words.word_hits(text)] == [1, 2, 3]


def test_third_party_names_are_allowed() -> None:
    patterns = check_words.name_patterns(["nextflow_" + WORD, "tool_" + WORD + ".py"])
    text = "\n".join(
        [
            "nextflow_" + WORD + " {",
            "tool_" + WORD + ".py --input reads.fastq",
            'software = data.get("' + WORD + '")',
            'record["' + WORD + '"]["software"]',
            '{"' + WORD + '": {"software_version": "6.2"}}',
        ]
    )
    assert check_words.word_hits(text, patterns) == []
    assert check_words.word_hits("tool_" + WORD + ".py", check_words.name_patterns([])) != []


def test_the_allowed_names_are_read_from_pyproject() -> None:
    assert "nextflow_" + WORD in check_words.settings().get("allowed_names", [])


def test_a_third_party_name_beside_the_word_still_fails() -> None:
    assert check_words.word_hits("nextflow_" + WORD + " and a " + WORD) != []


def test_company_names_are_found_in_prose_only() -> None:
    prose = "\n".join(
        [
            "Reads from PacBio instruments.",
            "Pass `-x map-ont` for ONT reads.",
            "Use `--platform ont_r10` for nanopore reads (R10 chemistry).",
            "```",
            "Oxford Nanopore in a code block",
            "```",
        ]
    )
    assert [number for number, _ in check_words.company_hits("docs/usage.md", prose)] == [1, 2]
    assert check_words.company_hits("modules/local/x/main.nf", "PacBio") == []


def test_absolute_paths_are_left_out_of_printed_text() -> None:
    printed = f"launchDir : /home/user/{WORD}s/flow\nthe {WORD} word\n"
    assert [number for number, _ in check_words.word_hits(check_words.ABSOLUTE_PATH.sub("", printed))] == [2]


def test_the_printed_help_holds_no_forbidden_word(printed_help: str) -> None:
    assert check_words.word_hits(check_words.ABSOLUTE_PATH.sub("", printed_help)) == []


def test_the_printed_summary_holds_no_forbidden_word(printed_summary: str) -> None:
    assert "workflow defaults" in printed_summary
    assert check_words.word_hits(check_words.ABSOLUTE_PATH.sub("", printed_summary)) == []
