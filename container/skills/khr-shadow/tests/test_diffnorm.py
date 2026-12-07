from __future__ import annotations

import unittest

import helpers  # noqa: F401
from compare import plain_maps
from diffnorm import (
    FileChange,
    from_gitlab_entry,
    hunk_mode,
    is_prose,
    parse_git_diff,
    parse_hunks,
    plain_lines,
    prose_map,
    similarity,
    structural_change,
    summarize,
    summarize_file,
)

PROSE = [".adoc"]
ALL_PLAIN = {
    "plain": [[1, 1000]],
    "inBlock": [],
}  # every base line is plain paragraph text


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
            summarize_file("x.py", joined, PROSE).edits,
            summarize_file("x.py", spaced, PROSE).edits,
        )
        dedent = fc(hunk(1, " if admin:", "-    deny()", "+deny()"))
        self.assertTrue(summarize_file("x.py", dedent, PROSE).substantive)
        self.assertTrue(
            summarize_file("x.c", fc(hunk(1, "-foo(a,b);", "+foo(a, b);")), PROSE).edits
        )

    def test_only_crlf_is_equalized(self):
        c = fc(hunk(1, "-foo();\r", "+foo();"))
        self.assertFalse(summarize_file("x.c", c, PROSE).substantive)

    def test_rewrap_is_not_an_edit(self):
        c = fc(
            hunk(
                4,
                "-The quick brown fox",
                "-jumps over the lazy dog.",
                "+The quick",
                "+brown fox jumps over",
                "+the lazy dog.",
            )
        )
        self.assertFalse(summarize_file("a.adoc", c, PROSE, ALL_PLAIN).substantive)
        # Without a plain-line map from the base file, prose is compared as lines.
        self.assertTrue(summarize_file("a.adoc", c, PROSE).substantive)

    def test_in_place_and_rewrapped_change_are_the_same_edit(self):
        in_place = fc(
            hunk(
                10,
                " The member must",
                "-be greater than zero when",
                "+be greater than one when",
                " the feature is on.",
            )
        )
        rewrapped = fc(
            hunk(
                10,
                "-The member must",
                "-be greater than zero when",
                "-the feature is on.",
                "+The member must be greater",
                "+than one when the feature is on.",
            )
        )
        a = summarize_file("a.adoc", in_place, PROSE, ALL_PLAIN)
        b = summarize_file("a.adoc", rewrapped, PROSE, ALL_PLAIN)
        self.assertEqual(a.edits, [(11, 3, (("W", "zero"),), (("W", "one"),))])
        self.assertEqual(a.edits, b.edits)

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
            summarize_file("a.adoc", alpha, PROSE, ALL_PLAIN).edits,
            summarize_file("a.adoc", beta, PROSE, ALL_PLAIN).edits,
        )

    def test_reversed_operands_are_a_different_edit(self):
        a = fc(hunk(1, "-A must be less than C", "+A must be less than B"))
        b = fc(hunk(1, "-A must be less than C", "+B must be less than A"))
        self.assertNotEqual(
            summarize_file("a.adoc", a, PROSE, ALL_PLAIN).edits,
            summarize_file("a.adoc", b, PROSE, ALL_PLAIN).edits,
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
            summarize_file("a.adoc", c, PROSE).identifiers,
            {
                "vkCmdFoo",
                "VkBarInfo",
                "VK_EXT_example_thing",
                "VUID-vkCmdFoo-pInfo-01234",
                "PFN_vkCmdFoo",
            },
        )
        code = fc(hunk(1, "+VkBarInfo info = {};"), op="added")
        self.assertEqual(summarize_file("x.c", code, PROSE).identifiers, {"VkBarInfo"})

    def test_similarity_is_only_a_number(self):
        plain = {("r", "a.adoc"): ALL_PLAIN}
        a = summarize(
            {
                "r": {
                    "a.adoc": fc(
                        hunk(1, "-Old text.", "+Applications must always use it.")
                    )
                }
            },
            PROSE,
            plain,
        )
        b = summarize(
            {
                "r": {
                    "a.adoc": fc(
                        hunk(1, "-Old text.", "+Applications may always use it.")
                    )
                }
            },
            PROSE,
            plain,
        )
        self.assertGreater(similarity(a, b), 0.5)
        self.assertNotEqual(
            a.files[("r", "a.adoc")].edits, b.files[("r", "a.adoc")].edits
        )


class ProseBlocks(unittest.TestCase):
    """Codex r2 finding 1: only plain paragraph text may be re-wrapped."""

    DOC = (
        "= Title\n"  # 1
        "\n"  # 2
        "Plain words here\n"  # 3
        "and more words.\n"  # 4
        "\n"  # 5
        "[source,c]\n"  # 6
        "----\n"  # 7
        "int a = b;\n"  # 8
        "----\n"  # 9
        "\n"  # 10
        "|===\n"  # 11
        "| cell one\n"  # 12
        "|===\n"  # 13
        "    indented literal\n"  # 14
        "Use `code span` here.\n"  # 15
        "* list item\n"  # 16
        "Last plain line.\n"  # 17
    )

    def test_plain_lines(self):
        # Line 17 continues the list item on line 16: same paragraph, so exact.
        self.assertEqual(plain_lines(self.DOC), [[2, 5], [10, 10]])
        self.assertEqual(
            plain_lines("a\n\n```\ncode\nmore\n"), [[1, 2]]
        )  # unterminated
        self.assertEqual(prose_map(self.DOC)["inBlock"], [[7, 8], [11, 12]])

    def test_listing_lines_are_compared_exactly(self):
        plain = prose_map(self.DOC)
        listing = hunk(8, "-int a = b;", "+int a =  b;")
        self.assertEqual(hunk_mode(listing, True, plain), "lines")
        c = fc(listing)
        self.assertTrue(summarize_file("a.adoc", c, PROSE, plain).substantive)

    def test_code_span_table_and_indent_are_compared_exactly(self):
        plain = prose_map(self.DOC)
        for h in (
            hunk(15, "-Use `code span` here.", "+Use `code  span` here."),
            hunk(12, "-| cell one", "+|  cell one"),
            hunk(14, "-    indented literal", "+  indented literal"),
            hunk(3, "-Plain words here", "+Plain `words` here"),  # an added code span
        ):
            self.assertNotEqual(hunk_mode(h, True, plain), "words", h)
            self.assertTrue(
                summarize_file("a.adoc", fc(h), PROSE, plain).substantive, h
            )

    def test_a_line_added_inside_a_listing_stays_exact(self):
        plain = prose_map(self.DOC)
        inside = hunk(7, " ----", "+int c  =  d;", " int a = b;")
        self.assertEqual(hunk_mode(inside, True, plain), "lines")
        a = summarize_file("a.adoc", fc(inside), PROSE, plain).edits
        b = summarize_file(
            "a.adoc", fc(hunk(7, " ----", "+int c = d;", " int a = b;")), PROSE, plain
        ).edits
        self.assertNotEqual(a, b)

    def test_adding_a_block_delimiter_makes_the_hunk_exact(self):
        h = hunk(3, "+----", " Plain words here", " and more words.", "+----")
        self.assertEqual(hunk_mode(h, True, prose_map(self.DOC)), "lines")

    def test_a_non_plain_context_line_does_not_block_reflow_elsewhere(self):
        doc = "Para one two\nthree four.\n\n[[VUID-x-y-00001]]\nTail.\n"
        plain = prose_map(doc)
        self.assertEqual(plain, {"plain": [[1, 3]], "inBlock": [], "lines": 5})
        inplace = hunk(
            1,
            "-Para one two",
            "+Para one TWO",
            " three four.",
            " ",
            " [[VUID-x-y-00001]]",
        )
        rewrap = hunk(
            1,
            "-Para one two",
            "-three four.",
            "+Para one",
            "+TWO three four.",
            " ",
            " [[VUID-x-y-00001]]",
        )
        self.assertEqual(hunk_mode(rewrap, True, plain), "mixed")
        a = summarize_file("a.adoc", fc(inplace), PROSE, plain)
        b = summarize_file("a.adoc", fc(rewrap), PROSE, plain)
        self.assertEqual(a.edits, b.edits)
        self.assertEqual(a.identifiers, set())  # the anchor line was not edited

    def test_plain_paragraph_reflow_is_ignored_but_a_paragraph_join_is_not(self):
        plain = prose_map(self.DOC)
        reflow = hunk(
            3,
            "-Plain words here",
            "-and more words.",
            "+Plain words",
            "+here and more words.",
        )
        self.assertEqual(hunk_mode(reflow, True, plain), "words")
        self.assertFalse(summarize_file("a.adoc", fc(reflow), PROSE, plain).substantive)
        join = hunk(4, "-and more words.", "-", "+and more words. Last")
        self.assertTrue(
            summarize_file("a.adoc", fc(join), PROSE, ALL_PLAIN).substantive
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
        s = summarize({"r": {"payload.bin": binary}}, PROSE)
        self.assertIn(("r", "payload.bin"), s.files)  # never dropped as noise

    def test_modified_entry_with_an_empty_diff_stays_opaque(self):
        # Codex r2 finding 3: equal modes, diff "", a changed binary file.
        _, change = from_gitlab_entry(
            {"new_path": "payload.bin", "old_path": "payload.bin", "a_mode": "100644",
             "b_mode": "100644", "diff": ""}
        )  # fmt: skip
        self.assertEqual(change.opaque, "empty-diff")
        s = summarize({"r": {"payload.bin": change}}, PROSE)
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


if __name__ == "__main__":
    unittest.main()


class CodexRound3(unittest.TestCase):
    """Codex round 3 scenarios: each was a false match before."""

    @staticmethod
    def edits(path, h, plain=None):
        return summarize_file(path, fc(h), PROSE, plain).edits

    def test_r3_1_markdown_and_text_compare_exactly(self):
        self.assertFalse(is_prose("README.md", [".adoc"]))
        self.assertFalse(is_prose("notes.txt", [".adoc"]))
        self.assertFalse(is_prose("README.md", [".md"]))  # never widened beyond .adoc
        a = hunk(5, '-  return "a b";', '+  return "a  b";')
        b = hunk(5, '-  return "a b";', '+  return "a b";')
        self.assertNotEqual(
            self.edits("README.md", a, ALL_PLAIN), self.edits("README.md", b, ALL_PLAIN)
        )

    def test_r3_1_a_fence_closes_only_on_its_own_length(self):
        doc = 'Intro text.\n\n````\n```\nreturn "a b";\n````\n\nAfter.\n'
        pmap = prose_map(doc)
        self.assertEqual(
            pmap["plain"], [[1, 2], [7, 8]]
        )  # line 5 stays inside the fence
        a = hunk(5, '-return "a b";', '+return "a  b";')
        b = hunk(5, '-return "a b";', '+return "a b";')
        self.assertNotEqual(
            self.edits("x.adoc", a, pmap), self.edits("x.adoc", b, pmap)
        )
        # An exactly-closed listing really closes.
        self.assertEqual(prose_map("----\ncode\n----\n\nText.\n")["plain"], [[4, 5]])

    def test_r3_1_hard_breaks_and_trailing_space_stay_exact(self):
        doc = "Alpha beta\ngamma delta.\n"
        pmap = prose_map(doc)
        self.assertEqual(pmap["plain"], [[1, 2]])
        trailing = hunk(1, "-Alpha beta", "+Alpha beta  ", " gamma delta.")
        hard = hunk(1, "-Alpha beta", "+Alpha beta +", " gamma delta.")
        for h in (trailing, hard):
            self.assertTrue(summarize_file("x.adoc", fc(h), PROSE, pmap).substantive, h)
        self.assertEqual(
            prose_map("Alpha  \nbeta.\n")["plain"], []
        )  # trailing space in the base
        self.assertEqual(
            prose_map(":hardbreaks-option:\n\nAlpha\nbeta.\n")["plain"], []
        )
        switch = hunk(1, "+:hardbreaks-option:", "+", " Alpha beta")
        self.assertTrue(summarize_file("x.adoc", fc(switch), PROSE, pmap).substantive)

    def test_r3_1_markup_in_a_paragraph_makes_all_of_it_exact(self):
        pmap = prose_map("Intro.\n\n[source,c]\nint  x;\nint y;\n\nTail.\n")
        self.assertEqual(pmap["plain"], [[1, 2], [6, 7]])
        # A line added under a base markup line joins its paragraph: exact.
        pmap = prose_map("[source,c]\nint x;\n")
        h = hunk(2, " int x;", "+int  y;")
        self.assertEqual(hunk_mode(h, True, pmap), "lines")
        # A two-line section title is ambiguous: nothing is plain.
        self.assertEqual(prose_map("Title\n-----\n\nText.\n")["plain"], [])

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


class CodexRound4(unittest.TestCase):
    def test_r4_1_a_listing_opened_in_another_hunk_disables_reflow(self):
        doc = (
            "Intro words here.\n\n"
            + "".join(f"Decl {i} words.\n\n" for i in range(6))
            + 'const char* f() { return "a b"; }\n\n'
            + "".join(f"More {i} words.\n\n" for i in range(6))
        )
        pmap = prose_map(doc)
        fline = doc.split("\n").index('const char* f() { return "a b"; }') + 1
        self.assertTrue(
            any(a <= fline <= b for a, b in pmap["plain"])
        )  # plain in the base
        last = len(doc.split("\n")) - 1
        opening = hunk(2, " ", "+[source,cpp]", "+----", " Decl 0 words.")
        closing = {
            "oldStart": last,
            "oldCount": 1,
            "lines": [" More 5 words.", "+----"],
        }

        def side(new: str) -> FileChange:
            middle = hunk(fline, '-const char* f() { return "a b"; }', f"+{new}")
            return fc(opening, middle, closing)

        a = side('const char* f() { return "a b"; }')
        b = side('const char* f() { return "a  b"; }')
        self.assertTrue(structural_change(a))
        ea = summarize_file("x.adoc", a, PROSE, pmap).edits
        eb = summarize_file("x.adoc", b, PROSE, pmap).edits
        self.assertNotEqual(ea, eb)
        # Both sides lose the map when either side changes structure.
        ours = {
            "repos": {
                "r": {
                    "files": {
                        "x.adoc": {
                            **fc(hunk(fline, "-x", "+y")).to_json(),
                            "plain": pmap,
                        }
                    }
                }
            }
        }
        theirs = {"repos": {"r": {"files": {"x.adoc": a.to_json()}}}}
        self.assertIsNone(plain_maps(ours, theirs)[("r", "x.adoc")])
        self.assertIsNotNone(plain_maps(ours, ours)[("r", "x.adoc")])

    def test_r4_1_other_structural_lines(self):
        for line in ("[source,c]", ".Title", "[[anchor]]", "* item", "1. step", "include::x[]",
                     "ifdef::A[]", "endif::A[]", "|===", "== Heading", ":hardbreaks-option:",
                     "  literal", "+", "----"):  # fmt: skip
            self.assertTrue(structural_change(fc(hunk(1, "-Plain.", f"+{line}"))), line)
        self.assertFalse(
            structural_change(fc(hunk(1, "-Plain words.", "+Plain text.")))
        )

    def test_r4_4_a_literal_pilcrow_is_a_word_not_a_paragraph_break(self):
        pmap = prose_map("Alpha ¶ Beta.\n\nOld.\n")
        self.assertEqual(pmap["plain"], [[1, 3]])
        a = fc(hunk(3, "-Old.", "+New."))
        b = fc(
            hunk(1, "-Alpha ¶ Beta.", "+Alpha", "+", "+Beta.", " ", "-Old.", "+New.")
        )
        ea = summarize_file("x.adoc", a, PROSE, pmap).edits
        eb = summarize_file("x.adoc", b, PROSE, pmap).edits
        self.assertNotEqual(ea, eb)
