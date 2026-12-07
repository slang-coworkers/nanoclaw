from __future__ import annotations

import unittest

import helpers  # noqa: F401
from diffnorm import (
    FileChange,
    identifiers,
    net_change,
    parse_git_diff,
    parse_hunks,
    similarity,
    summarize,
)

PROSE = [".adoc"]


class Normalization(unittest.TestCase):
    def test_whitespace_only_code_change_is_not_substantive(self):
        c = FileChange(
            added=["  foo(a, b);", "\tbar();"], removed=["foo(a,b);", "bar();  "]
        )
        self.assertFalse(net_change("src/x.c", c, PROSE).substantive)

    def test_rewrapped_prose_is_not_substantive(self):
        c = FileChange(
            removed=["The quick brown fox", "jumps over the lazy dog."],
            added=["The quick", "brown fox jumps over", "the lazy dog."],
        )
        self.assertFalse(net_change("ch/a.adoc", c, PROSE).substantive)

    def test_rewrap_plus_word_change_equals_in_place_change(self):
        in_place = FileChange(
            removed=["must be greater than zero when"],
            added=["must be greater than one when"],
        )
        rewrapped = FileChange(
            removed=["The member must be greater than zero when", "the feature is on."],
            added=["The member must be greater", "than one when the feature is on."],
        )
        a = summarize({"r": {"a.adoc": in_place}}, PROSE)
        b = summarize({"r": {"a.adoc": rewrapped}}, PROSE)
        self.assertEqual(similarity(a, b), 1.0)

    def test_code_is_line_based(self):
        # Joining two code lines is a change for non-prose files.
        c = FileChange(removed=["a = 1", "b = 2"], added=["a = 1; b = 2"])
        self.assertTrue(net_change("x.py", c, PROSE).substantive)

    def test_identifiers(self):
        c = FileChange(
            added=[
                "Call vkCmdFoo with a VkBarInfo and enable VK_EXT_example_thing.",
                "[[VUID-vkCmdFoo-pInfo-01234]] and PFN_vkCmdFoo; not vkernel or Vkx.",
            ]
        )
        self.assertEqual(
            identifiers(net_change("a.adoc", c, PROSE)),
            {
                "vkCmdFoo",
                "VkBarInfo",
                "VK_EXT_example_thing",
                "VUID-vkCmdFoo-pInfo-01234",
                "PFN_vkCmdFoo",
            },
        )

    def test_moved_identifier_is_not_touched(self):
        c = FileChange(
            removed=["use vkCmdFoo here", "end"], added=["use", "vkCmdFoo here end"]
        )
        self.assertEqual(identifiers(net_change("a.adoc", c, PROSE)), set())


class Parsing(unittest.TestCase):
    def test_parse_hunks(self):
        c = parse_hunks(
            "@@ -1,2 +1,2 @@\n ctx\n-old\n+new\n\\ No newline at end of file\n"
        )
        self.assertEqual((c.removed, c.added), (["old"], ["new"]))

    def test_parse_git_diff(self):
        text = (
            "diff --git a/x.txt b/x.txt\nindex 1..2 100644\n--- a/x.txt\n+++ b/x.txt\n"
            "@@ -1 +1 @@\n-a\n+b\n"
            "diff --git a/new.c b/new.c\nnew file mode 100644\n--- /dev/null\n+++ b/new.c\n"
            "@@ -0,0 +1 @@\n+int x;\n"
            "diff --git a/gone.c b/gone.c\ndeleted file mode 100644\n--- a/gone.c\n+++ /dev/null\n"
            "@@ -1 +0,0 @@\n-int y;\n"
            "diff --git a/img.png b/img.png\nBinary files a/img.png and b/img.png differ\n"
        )
        files = parse_git_diff(text)
        self.assertEqual(sorted(files), ["gone.c", "img.png", "new.c", "x.txt"])
        self.assertEqual(files["new.c"].added, ["int x;"])
        self.assertEqual(files["gone.c"].removed, ["int y;"])
        self.assertTrue(files["img.png"].opaque)
        self.assertEqual((files["x.txt"].removed, files["x.txt"].added), (["a"], ["b"]))


if __name__ == "__main__":
    unittest.main()
