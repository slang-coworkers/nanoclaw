from __future__ import annotations

import time
import unittest

import helpers  # noqa: F401
from diffnorm import (
    FileChange,
    from_gitlab_entry,
    parse_git_diff,
    parse_hunks,
    similarity,
    summarize,
    summarize_file,
)


def hunk(old_start: int, *lines: str) -> dict:
    return {"oldStart": old_start, "lines": list(lines)}


def fc(*hunks: dict, op: str = "modified") -> FileChange:
    return FileChange(op=op, hunks=list(hunks))


class LocatedEdits(unittest.TestCase):
    def test_code_whitespace_is_substance(self):
        # Codex r2 finding 1: "a b" against "a  b", and a dedent, are real changes.
        base = '-    return "a b";'
        joined = fc(hunk(1, base, '+    return "ab";'))
        spaced = fc(hunk(1, base, '+    return "a  b";'))
        self.assertNotEqual(
            summarize_file("x.py", joined).edits, summarize_file("x.py", spaced).edits
        )
        dedent = fc(hunk(1, " if admin:", "-    deny()", "+deny()"))
        self.assertTrue(summarize_file("x.py", dedent).substantive)
        self.assertTrue(
            summarize_file("x.c", fc(hunk(1, "-foo(a,b);", "+foo(a, b);"))).edits
        )

    def test_only_crlf_is_equalized(self):
        c = fc(hunk(1, "-foo();\r", "+foo();"))
        self.assertFalse(summarize_file("x.c", c).substantive)

    def test_same_substitution_in_another_sentence_is_a_different_edit(self):
        # Codex finding 1: an unchanged API name must not cancel out.
        base = [" Call vkCmdAlpha with count one.", " Call vkCmdBeta with count one."]
        alpha = fc(
            hunk(
                1,
                "-Call vkCmdAlpha with count one.",
                "+Call vkCmdAlpha with count two.",
                base[1],
            )
        )
        beta = fc(
            hunk(
                1,
                base[0],
                "-Call vkCmdBeta with count one.",
                "+Call vkCmdBeta with count two.",
            )
        )
        self.assertNotEqual(
            summarize_file("a.adoc", alpha).edits, summarize_file("a.adoc", beta).edits
        )  # fmt: skip

    def test_reversed_operands_are_a_different_edit(self):
        a = fc(hunk(1, "-A must be less than C", "+A must be less than B"))
        b = fc(hunk(1, "-A must be less than C", "+B must be less than A"))
        self.assertNotEqual(
            summarize_file("a.adoc", a).edits, summarize_file("a.adoc", b).edits
        )

    def test_identifiers_from_edited_text(self):
        c = fc(
            hunk(
                1,
                "+Call vkCmdFoo with a VkBarInfo and enable VK_EXT_example_thing.",
                "+[[VUID-vkCmdFoo-pInfo-01234]] and PFN_vkCmdFoo; not vkernel or Vkx.",
            ),
            op="added",
        )
        self.assertEqual(
            summarize_file("a.adoc", c).identifiers,
            {
                "vkCmdFoo",
                "VkBarInfo",
                "VK_EXT_example_thing",
                "VUID-vkCmdFoo-pInfo-01234",
                "PFN_vkCmdFoo",
            },
        )
        code = fc(hunk(1, "+VkBarInfo info = {};"), op="added")
        self.assertEqual(summarize_file("x.c", code).identifiers, {"VkBarInfo"})

    def test_similarity_is_only_a_number(self):
        def side(text: str):
            return summarize({"r": {"a.adoc": fc(hunk(1, "-Old text.", f"+{text}"))}})

        a = side("Applications must always use it.")
        b = side("Applications may always use it.")
        self.assertGreater(similarity(a, b), 0.5)
        self.assertNotEqual(
            a.files[("r", "a.adoc")].edits, b.files[("r", "a.adoc")].edits
        )


class Parsing(unittest.TestCase):
    def test_parse_hunks(self):
        hunks, ok = parse_hunks(
            "@@ -3,2 +3,2 @@\n ctx\n-old\n+new\n\\ No newline at end of file\n"
        )
        self.assertTrue(ok)
        self.assertEqual(
            hunks,
            [
                {
                    "oldStart": 3,
                    "oldCount": 2,
                    "lines": [" ctx", "-old", "+new", "\\ No newline at end of file"],
                }
            ],
        )
        self.assertFalse(parse_hunks("@@ -1 +1 @@\n-a\ngarbage\n")[1])

    def test_parse_git_diff_ops_and_opaque(self):
        text = (
            "diff --git a/x.txt b/x.txt\nindex 1..2 100644\n--- a/x.txt\n+++ b/x.txt\n"
            "@@ -1 +1 @@\n-a\n+b\n"
            "diff --git a/new.c b/new.c\nnew file mode 100644\n--- /dev/null\n+++ b/new.c\n"
            "@@ -0,0 +1 @@\n+int x;\n"
            "diff --git a/gone.c b/gone.c\ndeleted file mode 100644\n--- a/gone.c\n+++ /dev/null\n"
            "@@ -1 +0,0 @@\n-int y;\n"
            "diff --git a/img.png b/img.png\nBinary files a/img.png and b/img.png differ\n"
            "diff --git a/run.sh b/run.sh\nold mode 100644\nnew mode 100755\n"
            "diff --git a/empty b/empty\nnew file mode 100644\nindex 0000000..e69de29\n"
            "diff --git a/tool b/tool\nnew file mode 100755\n--- /dev/null\n+++ b/tool\n@@ -0,0 +1 @@\n+x\n"
        )
        files, problems = parse_git_diff(text)
        self.assertEqual(problems, [])
        self.assertEqual((files["new.c"].op, files["new.c"].opaque), ("added", None))
        self.assertEqual(files["gone.c"].op, "deleted")
        self.assertEqual(files["img.png"].opaque, "binary")
        self.assertEqual(files["run.sh"].opaque, "mode")
        self.assertEqual(files["empty"].opaque, "empty-file")
        self.assertEqual(files["tool"].opaque, "mode")
        self.assertIsNone(files["x.txt"].opaque)

    def test_gitlab_entries_never_lose_binary_or_mode(self):
        # Codex finding 6.
        _, binary = from_gitlab_entry(
            {
                "new_path": "payload.bin",
                "old_path": "payload.bin",
                "new_file": True,
                "diff": "Binary files /dev/null and b/payload.bin differ\n",
            }
        )
        self.assertEqual((binary.op, binary.opaque), ("added", "binary-or-empty"))
        _, empty = from_gitlab_entry(
            {"new_path": "e", "old_path": "e", "new_file": True, "diff": ""}
        )
        self.assertTrue(empty.opaque)
        _, mode = from_gitlab_entry(
            {
                "new_path": "s",
                "old_path": "s",
                "a_mode": "100644",
                "b_mode": "100755",
                "diff": "@@ -1 +1 @@\n-a\n+b\n",
            }
        )
        self.assertEqual(mode.opaque, "mode")
        _, big = from_gitlab_entry(
            {"new_path": "b", "old_path": "b", "too_large": True, "diff": ""}
        )
        self.assertEqual(big.opaque, "too-large")
        _, moved = from_gitlab_entry(
            {"new_path": "n", "old_path": "o", "renamed_file": True, "diff": ""}
        )
        self.assertEqual(moved.opaque, "rename")
        s = summarize({"r": {"payload.bin": binary}})
        self.assertIn(("r", "payload.bin"), s.files)  # never dropped as noise

    def test_modified_entry_with_an_empty_diff_stays_opaque(self):
        # Codex r2 finding 3: equal modes, diff "", a changed binary file.
        _, change = from_gitlab_entry(
            {"new_path": "payload.bin", "old_path": "payload.bin", "a_mode": "100644",
             "b_mode": "100644", "diff": ""}
        )  # fmt: skip
        self.assertEqual(change.opaque, "empty-diff")
        s = summarize({"r": {"payload.bin": change}})
        self.assertEqual(s.opaque, ["r:payload.bin (empty-diff)"])

    def test_git_quoted_paths_are_decoded(self):
        # Codex r2 finding 2: a tab in a filename quotes the headers.
        text = (
            'diff --git "a/odd\\tname.adoc" "b/odd\\tname.adoc"\n'
            "index 1..2 100644\n"
            '--- "a/odd\\tname.adoc"\n'
            '+++ "b/odd\\tname.adoc"\n'
            "@@ -1 +1 @@\n-a\n+b\n"
            'diff --git "a/caf\\303\\251.bin" "b/caf\\303\\251.bin"\n'
            'Binary files "a/caf\\303\\251.bin" and "b/caf\\303\\251.bin" differ\n'
            "diff --git a/with space.txt b/with space.txt\nold mode 100644\nnew mode 100755\n"
        )
        files, problems = parse_git_diff(text)
        self.assertEqual(problems, [])
        self.assertEqual(
            sorted(files), ["caf\u00e9.bin", "odd\tname.adoc", "with space.txt"]
        )
        self.assertEqual(files["caf\u00e9.bin"].opaque, "binary")

    def test_a_block_not_understood_is_a_problem_never_skipped(self):
        for text in (
            'diff --git "a/bad\\q" "b/bad\\q"\n--- "a/bad\\q"\n+++ "b/bad\\q"\n@@ -1 +1 @@\n-a\n+b\n',
            "diff --git a/x b/x\nsurprise header\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n",
            "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\ngarbage\n",
            "stray text\ndiff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n",
        ):
            _, problems = parse_git_diff(text)
            self.assertTrue(problems, text)


class CodexRound3(unittest.TestCase):
    """Codex round 3 strict-parsing scenarios: each was a false match before."""

    def test_r3_2_split_on_lf_only(self):
        vt = b"diff --git a/s.cpp b/s.cpp\n--- a/s.cpp\n+++ b/s.cpp\n@@ -1 +1 @@\n-x\n+a\x0b+b\n"
        lf = b"diff --git a/s.cpp b/s.cpp\n--- a/s.cpp\n+++ b/s.cpp\n@@ -1 +1,2 @@\n-x\n+a\n+b\n"
        (fa, pa), (fb, pb) = parse_git_diff(vt), parse_git_diff(lf)
        self.assertEqual((pa, pb), ([], []))
        self.assertEqual(fa["s.cpp"].opaque, "control-char")
        self.assertIsNone(fb["s.cpp"].opaque)
        for ch in ("\x0c", "\r", " ", "\x85"):
            text = f"diff --git a/s b/s\n--- a/s\n+++ b/s\n@@ -1 +1 @@\n-x\n+a{ch}b\n"
            self.assertEqual(
                parse_git_diff(text)[0]["s"].opaque, "control-char", repr(ch)
            )
        crlf = "diff --git a/s b/s\n--- a/s\n+++ b/s\n@@ -1 +1 @@\n-x\r\n+y\r\n"
        self.assertIsNone(
            parse_git_diff(crlf)[0]["s"].opaque
        )  # CRLF line ends are fine

    def test_r3_2_undecodable_bytes_are_opaque(self):
        def patch(byte: bytes) -> bytes:
            return (
                b"diff --git a/s b/s\n--- a/s\n+++ b/s\n@@ -1 +1 @@\n-x\n+"
                + byte
                + b"\n"
            )

        files, problems = parse_git_diff(patch(b"\xff"))
        self.assertEqual(
            (problems, files["s"].opaque, files["s"].hunks), ([], "undecodable", [])
        )
        self.assertEqual(parse_git_diff(patch(b"\xfe"))[0]["s"].opaque, "undecodable")
        _, change = from_gitlab_entry(
            {"new_path": "s", "diff": "@@ -1 +1 @@\n-x\n+�\n"}
        )
        self.assertEqual(change.opaque, "control-char")

    def test_r3_3_hunk_counts_must_fit(self):
        for text in (
            "@@ -1,10 +1,10 @@\n-old\n+new\n",  # truncated
            "@@ -1 +1 @@\n-a\n+b\n+c\n",  # one line too many
            "@@ -5 +5 @@\n-a\n+b\n@@ -1 +1 @@\n-c\n+d\n",  # out of order
            "@@ -1,2 +1,2 @@\n-a\n-b\n+c\n+d\n@@ -2 +2 @@\n-x\n+y\n",  # overlapping
            "@@ -1 +1 @@ ctx\n-a\n+b\ntrailing\n",  # garbage after
        ):
            self.assertFalse(parse_hunks(text)[1], text)
        ok = "@@ -1 +1 @@ section\n-a\n\\ No newline at end of file\n+b\n\\ No newline at end of file\n"
        self.assertTrue(parse_hunks(ok)[1])
        self.assertTrue(parse_hunks("@@ -0,0 +1 @@\n+first\n")[1])
        diff = "diff --git a/s b/s\n--- a/s\n+++ b/s\n@@ -1,10 +1,10 @@\n-old\n+new\n"
        self.assertTrue(parse_git_diff(diff)[1])  # the repository is incomplete
        _, change = from_gitlab_entry(
            {"new_path": "s", "diff": "@@ -1,10 +1,10 @@\n-old\n+new\n"}
        )
        self.assertEqual(change.opaque, "unparsed")


class LinearRuns(unittest.TestCase):
    def test_context_size_and_hunk_split_do_not_matter(self):
        wide = fc(hunk(1, " a", " b", "-c", "+C", " d", " e", "-f", "+F", " g"))
        narrow = fc(hunk(3, "-c", "+C"), hunk(6, "-f", "+F"))
        self.assertEqual(
            summarize_file("x", wide).edits, summarize_file("x", narrow).edits
        )
        self.assertEqual(
            summarize_file("x", wide).edits,
            [
                (3, 0, (("L", "c", True),), (("L", "C", True),)),
                (6, 0, (("L", "f", True),), (("L", "F", True),)),
            ],
        )

    def test_lines_common_to_both_ends_of_a_run_are_trimmed(self):
        loose = fc(hunk(1, "-a", "-b", "-c", "+a", "+B", "+c"))
        tight = fc(hunk(1, " a", "-b", "+B", " c"))
        self.assertEqual(
            summarize_file("x", loose).edits, summarize_file("x", tight).edits
        )
        ins = fc(hunk(4, " p", "+q"))
        self.assertEqual(
            summarize_file("x", ins).edits, [(5, 0, (), (("L", "q", True),))]
        )
        self.assertEqual(
            summarize_file("x", fc(hunk(4, "-p", "+p", "+q"))).edits,
            summarize_file("x", ins).edits,
        )
        self.assertEqual(summarize_file("x", fc(hunk(1, "-a", "+a"))).edits, [])

    def test_too_many_lines_is_opaque(self):
        big = fc(hunk(1, *(["-x", "+y"] * 6)))
        self.assertEqual(summarize_file("x", big, 10).opaque, "too-large-to-align")
        self.assertIsNone(summarize_file("x", big, 12).opaque)


class CodexRound6(unittest.TestCase):
    """Round 6: no reflow at all. Every file compares exactly, line by line;
    a re-wrapped paragraph is a difference that only the judge may excuse."""

    def test_r6_1_a_rewrapped_paragraph_is_an_edit(self):
        rewrap = fc(hunk(4, "-The quick brown fox", "-jumps over the lazy dog.",
                         "+The quick", "+brown fox jumps over", "+the lazy dog."))  # fmt: skip
        self.assertTrue(summarize_file("a.adoc", rewrap).substantive)
        in_place = fc(
            hunk(
                10,
                " The member must",
                "-be greater than zero when",
                "+be greater than one when",
                " the feature is on.",
            )
        )
        rewrapped = fc(hunk(10, "-The member must", "-be greater than zero when",
                            "-the feature is on.", "+The member must be greater",
                            "+than one when the feature is on."))  # fmt: skip
        self.assertNotEqual(
            summarize_file("a.adoc", in_place).edits,
            summarize_file("a.adoc", rewrapped).edits,
        )

    def test_r6_1_an_included_fragment_compares_exactly(self):
        # Codex r6: fragment.adoc is included into a [source,python] block.
        shared = hunk(1, "-count = 1", "+count = 2", " ", ' print("a b")')
        spaced = hunk(1, "-count = 1", "+count = 2", " ", '-print("a b")',
                      '+print("a  b")')  # fmt: skip
        a = summarize_file("fragment.adoc", fc(shared))
        b = summarize_file("fragment.adoc", fc(spaced))
        self.assertNotEqual(a.edits, b.edits)
        for ext in (".adoc", ".md", ".txt", ".c"):
            self.assertEqual(
                summarize_file("f" + ext, fc(shared)).edits, a.edits, ext
            )  # one rule for every file

    def test_r6_3_a_large_base_costs_nothing_beyond_the_hunk(self):
        # Codex r6 finding 3's shape: a long hunk under maxAlignTokens; there is
        # no base-file classification left, so time depends on the hunk only.
        lines = []
        for _ in range(600):
            lines += ["-Alpha", "+Beta", " ", " .Title", " "]
        start = time.monotonic()
        s = summarize_file("x.adoc", fc(hunk(600001, *lines)))
        self.assertLess(time.monotonic() - start, 2.0)
        self.assertTrue(s.substantive)


class CodexRound7(unittest.TestCase):
    def test_r7_1_line_order_around_a_last_line_without_newline(self):
        # Base "a" (no final LF); ours "a\nb", eric "b\na", both without final LF.
        nl = "\\ No newline at end of file"
        ours = fc(hunk(1, "-a", nl, "+a", "+b", nl))
        eric = fc(hunk(1, "-a", nl, "+b", "+a", nl))
        self.assertNotEqual(
            summarize_file("x", ours).edits, summarize_file("x", eric).edits
        )
        # The newline flag travels with its line: "a" gaining a newline is an edit.
        self.assertEqual(
            summarize_file("x", ours).edits,
            [(1, 0, (("L", "a", False),), (("L", "a", True), ("L", "b", False)))],
        )

    def test_r7_3_every_hunk_position_must_follow_from_the_earlier_ones(self):
        ctx = " line17\n line18\n line19\n-line20\n+CHANGED\n"
        self.assertTrue(parse_hunks("@@ -17,4 +17,4 @@\n" + ctx)[1])
        # Codex r7: the insertion hunk before it was dropped from the patch.
        self.assertFalse(parse_hunks("@@ -17,4 +18,4 @@\n" + ctx)[1])
        both = "@@ -0,0 +1 @@\n+EXTRA\n@@ -17,4 +18,4 @@\n" + ctx
        self.assertTrue(parse_hunks(both)[1])
        for ok in (
            "@@ -1,2 +0,0 @@\n-a\n-b\n@@ -5 +3 @@\n-c\n+d\n",  # deletion, then -2
            "@@ -3 +2,0 @@\n-x\n",  # a pure deletion names the line before it
            "@@ -1,3 +0,0 @@\n-a\n-b\n-c\n",  # a whole file deleted
        ):
            self.assertTrue(parse_hunks(ok)[1], ok)
        for bad in (
            "@@ -3 +4 @@\n-x\n+y\n",
            "@@ -0,0 +1 @@\n+n\n@@ -5 +5 @@\n-c\n+d\n",  # should be +6
        ):
            self.assertFalse(parse_hunks(bad)[1], bad)
        patch = "diff --git a/s b/s\n--- a/s\n+++ b/s\n@@ -17,4 +18,4 @@\n" + ctx
        self.assertTrue(parse_git_diff(patch)[1])  # the repository is incomplete
        _, change = from_gitlab_entry(
            {"new_path": "s", "diff": "@@ -17,4 +18,4 @@\n" + ctx}
        )
        self.assertEqual(change.opaque, "unparsed")


if __name__ == "__main__":
    unittest.main()
