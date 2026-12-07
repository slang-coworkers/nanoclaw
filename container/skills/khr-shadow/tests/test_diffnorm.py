from __future__ import annotations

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

PROSE = [".adoc"]


def hunk(old_start: int, *lines: str) -> dict:
    return {"oldStart": old_start, "lines": list(lines)}


def fc(*hunks: dict, op: str = "modified") -> FileChange:
    return FileChange(op=op, hunks=list(hunks))


class LocatedEdits(unittest.TestCase):
    def test_whitespace_only_code_change_has_no_edit(self):
        c = fc(hunk(1, "-foo(a,b);", "+  foo(a, b);", " bar();"))
        self.assertFalse(summarize_file("src/x.c", c, PROSE).substantive)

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
        self.assertFalse(summarize_file("a.adoc", c, PROSE).substantive)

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
        a = summarize_file("a.adoc", in_place, PROSE)
        b = summarize_file("a.adoc", rewrapped, PROSE)
        self.assertEqual(a.edits, [(11, 3, ("zero",), ("one",))])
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
            summarize_file("a.adoc", alpha, PROSE).edits,
            summarize_file("a.adoc", beta, PROSE).edits,
        )

    def test_reversed_operands_are_a_different_edit(self):
        a = fc(hunk(1, "-A must be less than C", "+A must be less than B"))
        b = fc(hunk(1, "-A must be less than C", "+B must be less than A"))
        self.assertNotEqual(
            summarize_file("a.adoc", a, PROSE).edits,
            summarize_file("a.adoc", b, PROSE).edits,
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
        a = summarize(
            {"r": {"a.adoc": fc(hunk(1, "+Applications must use it."), op="added")}},
            PROSE,
        )
        b = summarize(
            {"r": {"a.adoc": fc(hunk(1, "+Applications may use it."), op="added")}},
            PROSE,
        )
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
        self.assertEqual(hunks, [{"oldStart": 3, "lines": [" ctx", "-old", "+new"]}])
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
        files = parse_git_diff(text)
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


if __name__ == "__main__":
    unittest.main()
