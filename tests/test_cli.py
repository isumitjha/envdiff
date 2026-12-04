from pathlib import Path

import pytest

from envdiff.cli import main, parse

SECRET = "s3cr3t-value-that-must-never-print"
FIXTURES = Path(__file__).parent / "fixtures"


def write(tmp_path, name, text, encoding="utf-8"):
    path = tmp_path / name
    path.write_text(text, encoding=encoding)
    return str(path)


def test_parse_collects_keys_only():
    env = parse(f"# comment\n\nexport A={SECRET}\n  B = 'x'\nC=\n")
    assert env.keys == {"A", "B", "C"}
    assert env.duplicates == [] and env.problems == []
    assert SECRET not in repr(env)


def test_parse_reports_duplicates_and_invalid_lines_by_number():
    env = parse(f"A=1\nnot an assignment {SECRET}\nA=2\n1BAD=x\n")
    assert env.keys == {"A"}
    assert env.duplicates == [(3, "A")]
    assert env.problems == [(2, "not a KEY=value line"), (4, "not a KEY=value line")]


def test_multiline_values_are_not_parsed_as_keys():
    env = parse((FIXTURES / "multiline.env").read_text())
    assert env.keys == {"CERT", "GREETING", "QUOTED", "SCRIPT", "AFTER"}
    assert env.problems == [] and env.duplicates == []


def test_secret_fragments_inside_quotes_never_become_keys(tmp_path, capsys):
    # The last line of a base64 key often ends in "==", which looks like `NAME=` on its own.
    target = write(
        tmp_path, ".env", 'KEY="-----BEGIN DATA-----\nq9ZsT4abcdQ==\n-----END DATA-----"\n'
    )
    assert main([write(tmp_path, ".env.example", "KEY=\n"), target]) == 0
    captured = capsys.readouterr()
    assert "q9ZsT4" not in captured.out + captured.err


def test_unclosed_quote_is_reported_at_its_key():
    env = parse(f'A=1\nB="{SECRET}\nC=2\n')
    assert env.keys == {"A", "B"}
    assert env.problems == [(2, '" quote is never closed')]


def test_text_after_a_closing_quote_is_reported():
    env = parse('A="oops\nB=2\nC="3"\nD=4\nE="ok" # comment\n')
    assert env.keys == {"A", "D", "E"}
    assert env.problems == [(3, "unexpected text after a closing quote")]


def test_line_numbers_ignore_unicode_line_separators():
    env = parse("A=x y\nB=1\nB=2\n")
    assert env.problems == [] and env.duplicates == [(3, "B")]


def test_matching_files_exit_zero(tmp_path, capsys):
    reference = write(tmp_path, ".env.example", "A=\nB=\n")
    target = write(tmp_path, ".env", f"B={SECRET}\nA={SECRET}\n")
    assert main([reference, target]) == 0
    assert "same 2 keys" in capsys.readouterr().out


def test_differences_exit_one_and_never_print_values(tmp_path, capsys):
    reference = write(tmp_path, ".env.example", "A=\nB=\n")
    target = write(tmp_path, ".env", f"B={SECRET}\nC={SECRET}\nB={SECRET}\n{SECRET}\n")
    assert main([reference, target]) == 1
    captured = capsys.readouterr()
    assert captured.out.splitlines() == ["missing  A", "extra    C"]
    assert ".env:3: duplicate key B" in captured.err
    assert ".env:4: not a KEY=value line" in captured.err
    assert SECRET not in captured.out + captured.err


def test_byte_order_mark_is_ignored(tmp_path):
    reference = write(tmp_path, "a.env", "A=1\n", encoding="utf-8-sig")
    assert main([reference, write(tmp_path, "b.env", "A=2\n")]) == 0


@pytest.mark.parametrize("target", ["missing.env", "-", "."])
def test_unreadable_files_exit_two(tmp_path, monkeypatch, capsys, target):
    monkeypatch.chdir(tmp_path)
    reference = write(tmp_path, "a.env", "A=1\n")
    with pytest.raises(SystemExit) as exc:
        main([reference, target])
    assert exc.value.code == 2
    assert f"cannot read {target}" in capsys.readouterr().err


def test_non_utf8_file_exits_two(tmp_path, capsys):
    reference = write(tmp_path, "a.env", "A=1\n")
    (tmp_path / "binary.env").write_bytes(b"\xff\xfe\x00A")
    with pytest.raises(SystemExit) as exc:
        main([reference, str(tmp_path / "binary.env")])
    assert exc.value.code == 2
    assert "not UTF-8" in capsys.readouterr().err


def test_allow_extra_only_fails_on_missing_keys(tmp_path, capsys):
    reference = write(tmp_path, ".env.example", "A=\n")
    target = write(tmp_path, ".env", "A=1\nLOCAL_ONLY=1\n")
    assert main([reference, target, "--allow-extra"]) == 0
    assert capsys.readouterr().out.splitlines() == ["extra    LOCAL_ONLY"]
    assert main([reference, write(tmp_path, "empty.env", ""), "--allow-extra"]) == 1


def test_ignored_keys_are_left_out_on_both_sides(tmp_path, capsys):
    reference = write(tmp_path, ".env.example", "A=\nPORT=\n")
    target = write(tmp_path, ".env", "A=1\nDYNO=web.1\n")
    assert main([reference, target, "--ignore", "PORT", "--ignore", "DYNO"]) == 0
    assert "same 1 keys" in capsys.readouterr().out
    assert main([reference, target, "--ignore", "PORT"]) == 1


def test_several_targets_are_checked_against_one_reference(tmp_path, capsys):
    reference = write(tmp_path, ".env.example", "A=\nB=\n")
    staging = write(tmp_path, ".env.staging", "A=1\nB=2\n")
    production = write(tmp_path, ".env.production", "A=1\n")
    assert main([reference, staging, production]) == 1
    output = capsys.readouterr().out.splitlines()
    assert output == [f"{staging} has the same 2 keys as {reference}", f"{production}: missing  B"]
    assert main([reference, staging, staging]) == 0
