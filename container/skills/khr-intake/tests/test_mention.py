from __future__ import annotations

import unittest

import world  # noqa: F401  (sets sys.path)
from mention import parse_mention


def parse(body: str):
    return parse_mention(body, "bot", frozenset({"fast", "deep"}))


class MentionTests(unittest.TestCase):
    def test_mid_line_with_comma_or_colon(self) -> None:
        self.assertEqual(parse("Hi @bot, add it").command, "add it")
        self.assertEqual(parse("Hi @bot: add it").command, "add it")
        self.assertEqual(parse("Hi @bot add it").context, "Hi")

    def test_request_includes_later_lines(self) -> None:
        m = parse("Context line\n@bot do this\nand that")
        self.assertEqual(m.command, "do this\nand that")
        self.assertEqual(m.context, "Context line")

    def test_case_insensitive_full_name_only(self) -> None:
        self.assertEqual(parse("@BOT go").command, "go")
        self.assertIsNone(parse("@botx go"))
        self.assertIsNone(parse("mail a@bot go"))
        self.assertIsNone(parse("@bot.go"))

    def test_end_of_line_mention(self) -> None:
        self.assertEqual(parse("@bot\nnext line").command, "next line")

    def test_ignored_in_code_fences_and_quotes(self) -> None:
        self.assertIsNone(parse("`@bot` go"))
        self.assertIsNone(parse("``x @bot y`` go"))
        self.assertIsNone(parse("```\n@bot go\n```"))
        self.assertIsNone(parse("~~~\n@bot go\n~~~"))
        self.assertIsNone(parse("> @bot go"))
        self.assertEqual(parse("> @bot no\n@bot yes").command, "yes")

    def test_fence_closes_only_on_a_matching_run(self) -> None:
        # Finding 5: a shorter run does not close a longer fence.
        self.assertIsNone(parse("````\n```\n@bot go\n````"))
        self.assertEqual(parse("````\n```\n````\n@bot go").command, "go")
        # Backticks never close a tilde fence, nor tildes a backtick fence.
        self.assertIsNone(parse("~~~\n```\n@bot go\n~~~"))
        self.assertIsNone(parse("```\n~~~\n@bot go\n```"))
        # A line with text after the run is not a closing fence.
        self.assertIsNone(parse("```\n``` not closed\n@bot go\n```"))
        self.assertEqual(parse("```\nx\n```  \n@bot go").command, "go")
        # An unclosed fence runs to the end of the note.
        self.assertIsNone(parse("```\n@bot go"))

    def test_inline_code_across_lines(self) -> None:
        self.assertIsNone(parse("see `code\n@bot go` here"))
        self.assertIsNone(parse("``a\n@bot go\nb`` end"))
        # A blank line ends the paragraph, so the span does not reach the mention.
        self.assertEqual(parse("open `tick\n\n@bot go").command, "go")

    def test_empty_command_rejected(self) -> None:
        self.assertEqual(parse("@bot").rejected, "empty-command")
        self.assertEqual(parse("@bot ,  ").rejected, "empty-command")
        self.assertEqual(parse("@bot {model=deep}").rejected, "empty-command")

    def test_model_block(self) -> None:
        m = parse("@bot {model=deep} big job")
        self.assertEqual((m.command, m.model, m.rejected), ("big job", "deep", None))
        m = parse("@bot { model = fast }do it")
        self.assertEqual((m.command, m.model), ("do it", "fast"))
        self.assertEqual(parse("@bot {model=nope} x").rejected, "unknown-model")
        self.assertEqual(
            parse("@bot {temperature=1} x").rejected, "invalid-model-block"
        )
        self.assertEqual(parse("@bot {model=deep x").rejected, "invalid-model-block")

    def test_no_alias_set_rejects_every_model_block(self) -> None:
        m = parse_mention("@bot {model=deep} x", "bot")
        self.assertEqual(m.rejected, "unknown-model")

    def test_account_must_be_bare(self) -> None:
        with self.assertRaises(ValueError):
            parse_mention("x", "@bot")


if __name__ == "__main__":
    unittest.main()
