"""Unit tests for qbdbcleaner.py (stdlib unittest only)."""

import importlib.util
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path


def load_module():
    spec = importlib.util.spec_from_file_location(
        "qbdbcleaner_under_test", "qbdbcleaner.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def set_input(seq):
    it = iter(seq)
    import builtins
    builtins.input = lambda prompt="": next(it)


def eof_input(prompt=""):
    raise EOFError


class MenuRenderingTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_menu_lines_show_title_options_and_highlight(self):
        options = ["One", "Two", "Three"]
        lines = self.q._menu_lines("Pick:", options, current=1)
        self.assertEqual(lines[0], "Pick:")
        self.assertIn("  1. One", lines[1])
        self.assertIn("> 2. Two", lines[2])
        self.assertIn("  3. Three", lines[3])
        self.assertIn(
            "Use arrow keys to move, Enter to confirm, Esc to cancel.",
            lines[4],
        )

    def test_menu_lines_without_current_has_no_marker(self):
        lines = self.q._menu_lines("Pick:", ["A", "B"])
        self.assertIn("  1. A", lines[1])
        self.assertIn("  2. B", lines[2])


class InputSelectionTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_number_selection(self):
        set_input(["2"])
        idx = self.q._input_selection("Pick:", ["A", "B", "C"], 0, "default", None)
        self.assertEqual(idx, 1)

    def test_option_text_selection(self):
        set_input(["B"])
        idx = self.q._input_selection("Pick:", ["A", "B", "C"], 0, "default", None)
        self.assertEqual(idx, 1)

    def test_invalid_then_valid(self):
        set_input(["bogus", "1"])
        idx = self.q._input_selection("Pick:", ["A", "B", "C"], 0, "default", None)
        self.assertEqual(idx, 0)

    def test_eof_default_returns_initial(self):
        import builtins
        builtins.input = eof_input
        idx = self.q._input_selection("Pick:", ["A", "B"], 1, "default", None)
        self.assertEqual(idx, 1)

    def test_eof_cancel_raises(self):
        import builtins
        builtins.input = eof_input
        with self.assertRaises(self.q.SelectionCancelled):
            self.q._input_selection("Pick:", ["A", "B"], 0, "cancel", None)


class ChooseFromListTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_language_code_alias(self):
        set_input(["ru"])
        options = [
            f"{i}. {name}" for i, (code, name) in enumerate(self.q.LANGUAGE_CHOICES, start=1)
        ]
        aliases = [[code, name] for code, name in self.q.LANGUAGE_CHOICES]
        idx = self.q.choose_from_list(
            "Choose language:", options, initial=0, aliases=aliases
        )
        self.assertEqual(idx, 1)

    def test_backup_option_alias(self):
        set_input(["Да"])
        labels = self.q.LANGUAGE_BACKUP_OPTIONS["ru"]
        options = [f"{i}. {label}" for i, label in enumerate(labels, start=1)]
        aliases = [[label] for label in labels]
        idx = self.q.choose_from_list(
            "Delete backup:", options, initial=2, on_eof="cancel", aliases=aliases
        )
        self.assertEqual(idx, 0)


class SelectLanguageTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()
        import tempfile
        self.tmp = tempfile.mkdtemp()
        self.cfg = Path(self.tmp) / "qbdbcleaner.json"
        self.q.config_path = lambda: self.cfg

    def test_existing_config_language(self):
        self.cfg.write_text(json.dumps({"language": "ru"}))
        self.assertEqual(self.q.select_language(), "ru")

    def test_empty_input_defaults_to_english(self):
        set_input([""])
        self.assertEqual(self.q.select_language(), "en")

    def test_code_input_saves_config(self):
        set_input(["ru"])
        self.assertEqual(self.q.select_language(), "ru")
        self.assertEqual(json.loads(self.cfg.read_text()), {"language": "ru"})

    def test_broken_config_does_not_crash(self):
        self.cfg.write_text("{broken")
        set_input(["de"])
        self.assertEqual(self.q.select_language(), "de")

    def test_config_list_is_ignored(self):
        self.cfg.write_text('["a"]')
        set_input(["en"])
        self.assertEqual(self.q.select_language(), "en")

    def test_unknown_language_code_in_config_prompts_again(self):
        self.cfg.write_text(json.dumps({"language": "xx"}))
        set_input([""])
        self.assertEqual(self.q.select_language(), "en")


class ConfirmRemoveBackupTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()
        self.q._ACTIVE_LANGUAGE = "ru"

    def test_each_option(self):
        cases = {
            "Да": "delete",
            "Да, всегда": "always",
            "Нет": "keep",
            "Нет, всегда": "never",
        }
        for text, expected in cases.items():
            set_input([text])
            self.assertEqual(self.q.confirm_remove_backup(None), expected)

    def test_number_selection(self):
        set_input(["3"])
        self.assertEqual(self.q.confirm_remove_backup(None), "keep")

    def test_eof_cancel(self):
        import builtins
        builtins.input = eof_input
        self.assertEqual(self.q.confirm_remove_backup(None), "cancel")


class DatabaseCleanTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()
        import tempfile
        self.tmp = tempfile.mkdtemp()
        self.db = Path(self.tmp) / "torrents.db"
        conn = sqlite3.connect(str(self.db))
        conn.execute("CREATE TABLE t (x INTEGER)")
        conn.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(100)])
        conn.commit()
        conn.close()
        conn = sqlite3.connect(str(self.db))
        conn.execute("DROP TABLE t")
        conn.commit()
        conn.close()

    def test_database_needs_clean_true(self):
        self.assertTrue(self.q.database_needs_clean(self.db))

    def test_clean_database_creates_no_backup(self):
        before = set(Path(self.tmp).iterdir())
        stats = self.q.clean_database(self.db)
        after = set(Path(self.tmp).iterdir())
        self.assertEqual(before, after)
        self.assertIsNone(stats[2])
        self.assertGreater(stats[0], 0)


class LanguageOptionsTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_first_option_has_default_marker_and_no_numbers(self):
        opts = self.q.language_options()
        self.assertEqual(opts[0], "en - English (default)")
        for o in opts:
            self.assertNotRegex(o, r"^\d+\.")

    def test_zh_alias_accepted(self):
        set_input(["zh"])
        options = self.q.language_options()
        aliases = [[code, name] for code, name in self.q.LANGUAGE_CHOICES]
        aliases[7] = ["zh-CN", "中文 (简体)", "zh"]
        idx = self.q.choose_from_list(
            "Choose language:", options, initial=0, aliases=aliases, numbered=False
        )
        self.assertEqual(idx, 7)


if __name__ == "__main__":
    unittest.main()
