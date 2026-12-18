"""Unit tests for qbdbcleaner.py (stdlib unittest only)."""

import importlib.util
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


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
        self.assertEqual(lines[4], "")
        self.assertIn(
            lines[5],
            {self.q.translate("stage_hint"), self.q.translate("stage_input_hint")},
        )

    def test_menu_lines_without_current_has_no_marker(self):
        lines = self.q._menu_lines("Pick:", ["A", "B"])
        self.assertIn("  1. A", lines[1])
        self.assertIn("  2. B", lines[2])


    def test_fit_menu_line_pads_to_width(self):
        self.assertEqual(self.q._fit_menu_line("Pick:", 10), "Pick:" + " " * 5)

    def test_fit_menu_line_clips_wide_text_without_overflow(self):
        line = self.q._fit_menu_line("中文AB", 5)
        self.assertEqual(self.q._display_width(line), 5)
        self.assertTrue(line.startswith("中文…"))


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
        labels = [self.q.TRANSLATIONS["ru"][key] for key in self.q.BACKUP_OPTION_KEYS]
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

    def test_legacy_root_config_is_moved_into_data_directory(self):
        root = Path(self.tmp)
        legacy = root / "qbdbcleaner.json"
        current = root / "data" / "qbdbcleaner.json"
        legacy.write_text(json.dumps({"language": "ru"}), encoding="utf-8")

        with mock.patch.object(self.q, "app_folder", return_value=root), \
             mock.patch.object(self.q, "config_path", return_value=current):
            self.assertEqual(self.q.load_config(), {"language": "ru"})

        self.assertTrue(current.is_file())
        self.assertFalse(legacy.exists())
        self.assertEqual(json.loads(current.read_text(encoding="utf-8")), {"language": "ru"})

    def test_existing_config_language(self):
        self.cfg.write_text(json.dumps({"language": "ru"}))
        self.assertEqual(self.q.select_language(), "ru")

    def test_empty_input_defaults_to_english(self):
        set_input([""])
        self.assertEqual(self.q.select_language(), "en")

    def test_escape_cancels_language_selection(self):
        with mock.patch.object(
            self.q, "choose_from_list", side_effect=self.q.SelectionCancelled
        ):
            with self.assertRaises(self.q.SelectionCancelled):
                self.q.select_language()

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
        self.assertEqual(opts[0], "English (default)")
        for o in opts:
            self.assertNotRegex(o, r"^\d+\.")

    def test_zh_alias_accepted(self):
        set_input(["zh"])
        options = self.q.language_options()
        aliases = [[code, name] for code, name in self.q.LANGUAGE_CHOICES]
        idx = self.q.choose_from_list(
            "Choose language:", options, initial=0, aliases=aliases, numbered=False
        )
        self.assertEqual(idx, 7)


    def test_zt_alias_accepted(self):
        set_input(["zt"])
        options = self.q.language_options()
        aliases = [[code, name] for code, name in self.q.LANGUAGE_CHOICES]
        idx = self.q.choose_from_list(
            "Choose language:", options, initial=0, aliases=aliases, numbered=False
        )
        self.assertEqual(idx, 8)


class FakeStdout(io.StringIO):
    def isatty(self):
        return True


class FakeStdin:
    def __init__(self, data=()):
        self._data = list(data)

    def fileno(self):
        return 0

    def read(self, n=1):
        if not self._data:
            return ""
        return self._data.pop(0)


class FakeMsvcrt:
    def __init__(self, keys):
        self._keys = list(keys)
        self.reads = []

    def getwch(self):
        if not self._keys:
            raise AssertionError("unexpected extra getwch() call")
        self.reads.append(self._keys.pop(0))
        return self.reads[-1]


class BrokenMsvcrt:
    def getwch(self):
        raise OSError("simulated read error")


class FakeCompleted:
    def __init__(self, stdout="", returncode=0):
        self.stdout = stdout
        self.returncode = returncode


class FakeFile:
    def __init__(self, data):
        self._data = data

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class BadInfoProc:
    @property
    def info(self):
        raise PermissionError("denied")


class FakePsutilProc:
    def __init__(self, name):
        self.info = {"name": name}


class FakePsutil:
    def __init__(self, procs=None, error=None):
        self._procs = procs if procs is not None else []
        self._error = error

    def process_iter(self, attrs):
        if self._error is not None:
            raise self._error
        return self._procs


class WindowsBackendTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def run_windows(self, msvcrt, options=None, initial=0, numbered=True):
        restore = mock.Mock()
        stdout = io.StringIO()
        with mock.patch.dict(sys.modules, {"msvcrt": msvcrt}), \
             mock.patch.object(self.q, "_enable_windows_vt", return_value=restore), \
             mock.patch("sys.stdout", stdout):
            idx = self.q._arrow_selection_windows(
                "Pick:",
                options if options is not None else ["A", "B", "C"],
                initial,
                numbered,
            )
        return idx, restore, stdout.getvalue()

    def test_up_moves_selection_up(self):
        fake = FakeMsvcrt(["\xe0", "H", "\r"])
        idx, restore, _ = self.run_windows(fake)
        self.assertEqual(idx, 2)  # 0 -> up -> (0-1) % 3 = 2
        restore.assert_called_once()

    def test_down_moves_selection_down(self):
        fake = FakeMsvcrt(["\xe0", "P", "\r"])
        idx, restore, _ = self.run_windows(fake)
        self.assertEqual(idx, 1)
        restore.assert_called_once()

    def test_wrap_around_boundaries(self):
        fake = FakeMsvcrt(["\xe0", "P", "\xe0", "P", "\r"])
        idx, _, _ = self.run_windows(fake, options=["A", "B"])
        # 0 -> down -> 1 -> down -> 0 (wrap)
        self.assertEqual(idx, 0)

    def test_enter_confirms_current(self):
        idx, restore, _ = self.run_windows(FakeMsvcrt(["\r"]), initial=1)
        self.assertEqual(idx, 1)
        restore.assert_called_once()

    def test_lone_esc_cancels_without_extra_reads(self):
        fake = FakeMsvcrt(["\x1b"])
        restore = mock.Mock()
        stdout = io.StringIO()
        with mock.patch.dict(sys.modules, {"msvcrt": fake}), \
             mock.patch.object(self.q, "_enable_windows_vt", return_value=restore), \
             mock.patch("sys.stdout", stdout):
            with self.assertRaises(self.q.SelectionCancelled):
                self.q._arrow_selection_windows("Pick:", ["A", "B"], 0)
        self.assertEqual(fake.reads, ["\x1b"])
        self.assertIn("\x1b[?25l", stdout.getvalue())
        self.assertIn("\x1b[?25h", stdout.getvalue())
        restore.assert_called_once()

    def test_ctrl_c_cancels(self):
        with self.assertRaises(self.q.SelectionCancelled):
            self.run_windows(FakeMsvcrt(["\x03"]))

    def test_unknown_key_is_ignored(self):
        fake = FakeMsvcrt(["x", "\r"])
        idx, _, _ = self.run_windows(fake)
        self.assertEqual(idx, 0)
        self.assertEqual(fake.reads, ["x", "\r"])

    def test_unknown_special_key_is_ignored(self):
        fake = FakeMsvcrt(["\xe0", "F", "\r"])
        idx, _, _ = self.run_windows(fake)
        self.assertEqual(idx, 0)

    def test_read_error_propagates(self):
        with self.assertRaises(OSError):
            self.run_windows(BrokenMsvcrt())

    def test_read_error_still_restores_vt(self):
        restore = mock.Mock()
        with mock.patch.dict(sys.modules, {"msvcrt": BrokenMsvcrt()}), \
             mock.patch.object(self.q, "_enable_windows_vt", return_value=restore), \
             mock.patch("sys.stdout", io.StringIO()):
            with self.assertRaises(OSError):
                self.q._arrow_selection_windows("Pick:", ["A"], 0)
        restore.assert_called_once()

    def test_redraw_uses_saved_origin_and_does_not_clear_screen(self):
        fake = FakeMsvcrt(["\xe0", "P", "\r"])
        _, _, out = self.run_windows(fake, options=["A", "B"])
        self.assertEqual(out.count("\x1b[s"), 1)
        self.assertIn("\x1b[?25l", out)
        self.assertIn("\x1b[?25h", out)
        self.assertEqual(out.count("\x1b[u"), 2)
        self.assertNotIn("\x1b[2K", out)
        self.assertNotIn("\x1b[2J", out)

    def test_numbered_true_shows_numbers(self):
        _, _, out = self.run_windows(FakeMsvcrt(["\r"]), options=["A", "B"])
        self.assertIn("1. A", out)

    def test_numbered_false_hides_numbers(self):
        _, _, out = self.run_windows(FakeMsvcrt(["\r"]), options=["A", "B"], numbered=False)
        self.assertNotIn("1. A", out)
        self.assertIn("A", out)


class PosixBackendTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def fake_posix_modules(self):
        # termios and tty do not exist on Windows. Inject module doubles so
        # POSIX backend behavior can still be unit-tested on every runner.
        termios = mock.Mock()
        termios.TCSADRAIN = 1
        tty = mock.Mock()
        return termios, tty

    def test_tcgetattr_error_raises_terminal_setup(self):
        termios, tty = self.fake_posix_modules()
        termios.tcgetattr.side_effect = OSError
        with mock.patch.dict(sys.modules, {"termios": termios, "tty": tty}):
            with mock.patch("sys.stdin", FakeStdin([])):
                with self.assertRaises(self.q.TerminalSetupError):
                    self.q._arrow_selection("Pick:", ["A"], 0)

    def test_setraw_error_raises_terminal_setup_and_restores(self):
        old = object()
        termios, tty = self.fake_posix_modules()
        termios.tcgetattr.return_value = old
        tty.setraw.side_effect = OSError
        with mock.patch.dict(sys.modules, {"termios": termios, "tty": tty}):
            with mock.patch("sys.stdin", FakeStdin([])):
                with self.assertRaises(self.q.TerminalSetupError):
                    self.q._arrow_selection("Pick:", ["A"], 0)
        termios.tcsetattr.assert_called_once()
        self.assertIs(termios.tcsetattr.call_args[0][2], old)

    def test_cancel_restores_terminal(self):
        old = object()
        termios, tty = self.fake_posix_modules()
        termios.tcgetattr.return_value = old
        with mock.patch.dict(sys.modules, {"termios": termios, "tty": tty}):
            with mock.patch("sys.stdin", FakeStdin(["\x03"])):
                with mock.patch("sys.stdout", io.StringIO()):
                    with self.assertRaises(self.q.SelectionCancelled):
                        self.q._arrow_selection("Pick:", ["A", "B"], 0)
        termios.tcsetattr.assert_called_once()
        self.assertIs(termios.tcsetattr.call_args[0][2], old)

    def test_numbered_true_in_posix_backend(self):
        out = io.StringIO()
        termios, tty = self.fake_posix_modules()
        termios.tcgetattr.return_value = object()
        with mock.patch.dict(sys.modules, {"termios": termios, "tty": tty}):
            with mock.patch("sys.stdin", FakeStdin(["\r"])):
                with mock.patch("sys.stdout", out):
                    idx = self.q._arrow_selection("Pick:", ["A", "B"], 0, True)
        self.assertEqual(idx, 0)
        self.assertIn("1. A", out.getvalue())
        tty.setraw.assert_called_once()
        termios.tcsetattr.assert_called_once()

    def test_numbered_false_in_posix_backend(self):
        out = io.StringIO()
        termios, tty = self.fake_posix_modules()
        termios.tcgetattr.return_value = object()
        with mock.patch.dict(sys.modules, {"termios": termios, "tty": tty}):
            with mock.patch("sys.stdin", FakeStdin(["\r"])):
                with mock.patch("sys.stdout", out):
                    idx = self.q._arrow_selection("Pick:", ["A", "B"], 0, False)
        self.assertEqual(idx, 0)
        self.assertNotIn("1. A", out.getvalue())
        self.assertIn("A", out.getvalue())

    def test_terminal_setup_error_falls_back_to_text_input(self):
        termios, tty = self.fake_posix_modules()
        termios.tcgetattr.side_effect = OSError("no tty")
        fake_stdin = mock.Mock()
        fake_stdin.isatty.return_value = True
        fake_stdin.fileno.return_value = 0
        set_input(["1"])
        with mock.patch.dict(sys.modules, {"termios": termios, "tty": tty}):
            with mock.patch("sys.stdin", fake_stdin):
                with mock.patch("sys.stdout", FakeStdout()):
                    with mock.patch("sys.platform", "linux"):
                        with mock.patch.object(
                            self.q, "_arrow_keys_available", return_value=True
                        ):
                            idx = self.q.choose_from_list(
                                "Pick:", ["A", "B"], initial=0
                            )
        self.assertEqual(idx, 0)
        termios.tcgetattr.assert_called_once_with(0)


class InputSelectionNumberedTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_numbered_true_shows_numbers(self):
        out = io.StringIO()
        set_input(["1"])
        with mock.patch("sys.stdout", out):
            idx = self.q._input_selection("Pick:", ["A", "B"], 0, "default", None)
        self.assertEqual(idx, 0)
        self.assertIn("1. A", out.getvalue())

    def test_numbered_false_hides_numbers(self):
        out = io.StringIO()
        set_input(["1"])
        with mock.patch("sys.stdout", out):
            idx = self.q._input_selection(
                "Pick:", ["A", "B"], 0, "default", None, numbered=False
            )
        self.assertEqual(idx, 0)
        self.assertNotIn("1. A", out.getvalue())


class DatabaseDiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_windows_profile_path_prefers_local_app_data_root(self):
        with mock.patch("sys.platform", "win32"), \
             mock.patch.dict("os.environ", {"LOCALAPPDATA": "C:/Users/Test/AppData/Local"}):
            paths = self.q.qbittorrent_profile_database_paths()
            path = self.q.qbittorrent_profile_database_path()
        expected_root = Path("C:/Users/Test/AppData/Local/qBittorrent/torrents.db")
        expected_legacy = Path("C:/Users/Test/AppData/Local/qBittorrent/BT_backup/torrents.db")
        self.assertEqual(paths, [expected_root, expected_legacy])
        self.assertEqual(path, expected_root)

    def test_windows_database_in_local_app_data_root_is_found(self):
        root_db = Path("C:/Users/Test/AppData/Local/qBittorrent/torrents.db")
        with mock.patch("sys.platform", "win32"), \
             mock.patch.dict("os.environ", {"LOCALAPPDATA": "C:/Users/Test/AppData/Local"}), \
             mock.patch.object(Path, "is_file", return_value=True):
            self.assertEqual(self.q.qbittorrent_profile_database_path(), root_db)

    def test_linux_profile_paths_honor_xdg_data_home_and_legacy_location(self):
        with mock.patch("sys.platform", "linux"), \
             mock.patch.dict("os.environ", {"XDG_DATA_HOME": "/tmp/test-data"}), \
             mock.patch.object(Path, "is_absolute", return_value=True):
            paths = self.q.qbittorrent_profile_database_paths()
        self.assertEqual(
            paths,
            [
                Path("/tmp/test-data/qBittorrent/torrents.db"),
                Path("/tmp/test-data/qBittorrent/BT_backup/torrents.db"),
                Path("/tmp/test-data/data/qBittorrent/torrents.db"),
                Path("/tmp/test-data/data/qBittorrent/BT_backup/torrents.db"),
            ],
        )

    def test_find_databases_keeps_application_copy_first(self):
        app_db = Path("app") / "torrents.db"
        profile_db = Path("profile") / "torrents.db"
        with mock.patch.object(self.q, "app_folder", return_value=app_db.parent), \
             mock.patch.object(self.q, "qbittorrent_profile_database_paths", return_value=[profile_db]), \
             mock.patch.object(Path, "is_file", side_effect=[True, True]):
            self.assertEqual(
                self.q.find_databases(),
                [app_db.resolve(), profile_db.resolve()],
            )

    def test_find_databases_returns_empty_when_no_candidate_exists(self):
        app_db = Path("app") / "torrents.db"
        with mock.patch.object(self.q, "app_folder", return_value=app_db.parent), \
             mock.patch.object(self.q, "qbittorrent_profile_database_paths", return_value=[]), \
             mock.patch.object(Path, "is_file", return_value=False):
            self.assertEqual(self.q.find_databases(), [])

    def test_all_profile_locations_are_classified_as_active(self):
        paths = [
            Path("C:/Users/Test/AppData/Local/qBittorrent/torrents.db"),
            Path("C:/Users/Test/AppData/Local/qBittorrent/BT_backup/torrents.db"),
        ]
        with mock.patch.object(self.q, "qbittorrent_profile_database_paths", return_value=paths):
            for path in paths:
                self.assertTrue(self.q.is_qbittorrent_profile_database(path))


class InstanceLockTest(unittest.TestCase):
    def setUp(self):
        self.q1 = load_module()
        self.q2 = load_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.q1.release_instance_lock()
        self.q2.release_instance_lock()
        self.tmp.cleanup()

    def patch_folder(self, module):
        return mock.patch.object(module, "app_folder", return_value=self.root)

    def read_pid_record(self, path):
        return path.read_text(encoding="ascii")

    def test_live_lock_blocks_second_instance_and_released_lock_can_be_reused(self):
        lock_file = self.root / "data" / "qbdbcleaner.lock"
        with self.patch_folder(self.q1), self.patch_folder(self.q2):
            self.q1.acquire_instance_lock()
            self.assertEqual(
                self.read_pid_record(lock_file),
                f"{self.q1.os.getpid()}\n",
            )

            with self.assertRaises(self.q2.InstanceAlreadyRunning) as caught:
                self.q2.acquire_instance_lock()
            self.assertEqual(caught.exception.pid, self.q1.os.getpid())

            self.q1.release_instance_lock()
            self.q2.acquire_instance_lock()
            self.assertEqual(
                self.read_pid_record(lock_file),
                f"{self.q2.os.getpid()}\n",
            )

    def test_stale_pid_file_is_overwritten_when_os_lock_is_free(self):
        lock_file = self.root / "data" / "qbdbcleaner.lock"
        lock_file.parent.mkdir(parents=True)
        lock_file.write_text("99999999\n", encoding="ascii")
        with self.patch_folder(self.q1):
            self.q1.acquire_instance_lock()
            self.assertEqual(
                self.read_pid_record(lock_file),
                f"{self.q1.os.getpid()}\n",
            )

    def test_lock_is_stored_under_data_directory(self):
        with self.patch_folder(self.q1):
            self.assertEqual(
                self.q1.lock_path(),
                self.root / "data" / "qbdbcleaner.lock",
            )

    def test_nuitka_containing_dir_is_used_for_application_folder(self):
        fake_compiled = type(
            "Compiled", (), {"containing_dir": str(self.root / "app")}
        )()
        with mock.patch.object(self.q1, "__compiled__", fake_compiled, create=True):
            self.assertEqual(self.q1.app_folder(), (self.root / "app").resolve())


class QbittorrentIsRunningTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def without_psutil(self):
        return mock.patch.dict(sys.modules, {"psutil": None})

    def test_windows_found(self):
        with self.without_psutil(), mock.patch("sys.platform", "win32"), \
             mock.patch("subprocess.run") as run:
            run.return_value = FakeCompleted(
                stdout=b"qbittorrent.exe 1234 Console 1", returncode=0
            )
            self.assertTrue(self.q.qbittorrent_is_running())
            run.assert_called_once_with(["tasklist"], capture_output=True, timeout=5)

    def test_windows_not_found(self):
        with self.without_psutil(), mock.patch("sys.platform", "win32"), \
             mock.patch("subprocess.run") as run:
            run.return_value = FakeCompleted(
                stdout=b"other.exe 1 Console", returncode=0
            )
            self.assertFalse(self.q.qbittorrent_is_running())

    def test_windows_command_error(self):
        with self.without_psutil(), mock.patch("sys.platform", "win32"), \
             mock.patch("subprocess.run", side_effect=OSError("tasklist missing")):
            with self.assertRaises(RuntimeError):
                self.q.qbittorrent_is_running()

    def test_windows_nonzero_returncode(self):
        with self.without_psutil(), mock.patch("sys.platform", "win32"), \
             mock.patch("subprocess.run") as run:
            run.return_value = FakeCompleted(stdout=b"", returncode=5)
            with self.assertRaises(RuntimeError):
                self.q.qbittorrent_is_running()

    def test_windows_non_utf8_output_is_safe(self):
        with self.without_psutil(), mock.patch("sys.platform", "win32"), \
             mock.patch("subprocess.run") as run:
            run.return_value = FakeCompleted(
                stdout=b"Other process name \xff", returncode=0
            )
            self.assertFalse(self.q.qbittorrent_is_running())

    def test_windows_missing_stdout_fails_closed(self):
        with self.without_psutil(), mock.patch("sys.platform", "win32"), \
             mock.patch("subprocess.run") as run:
            run.return_value = FakeCompleted(stdout=None, returncode=0)
            with self.assertRaises(RuntimeError):
                self.q.qbittorrent_is_running()

    def test_macos_found(self):
        with self.without_psutil(), mock.patch("sys.platform", "darwin"), \
             mock.patch("subprocess.run") as run:
            run.return_value = FakeCompleted(stdout="1234 qbittorrent", returncode=0)
            self.assertTrue(self.q.qbittorrent_is_running())

    def test_macos_not_found(self):
        with self.without_psutil(), mock.patch("sys.platform", "darwin"), \
             mock.patch("subprocess.run") as run:
            run.return_value = FakeCompleted(stdout="", returncode=1)
            self.assertFalse(self.q.qbittorrent_is_running())

    def test_macos_other_returncode(self):
        with self.without_psutil(), mock.patch("sys.platform", "darwin"), \
             mock.patch("subprocess.run") as run:
            run.return_value = FakeCompleted(stdout="", returncode=2)
            with self.assertRaises(RuntimeError):
                self.q.qbittorrent_is_running()

    def test_macos_command_error(self):
        with self.without_psutil(), mock.patch("sys.platform", "darwin"), \
             mock.patch("subprocess.run", side_effect=OSError("pgrep missing")):
            with self.assertRaises(RuntimeError):
                self.q.qbittorrent_is_running()

    def test_linux_found(self):
        with self.without_psutil(), mock.patch("sys.platform", "linux"), \
             mock.patch("os.listdir", return_value=["1"]), \
             mock.patch("builtins.open", return_value=FakeFile(b"qbittorrent --something")):
            self.assertTrue(self.q.qbittorrent_is_running())

    def test_linux_not_found(self):
        with self.without_psutil(), mock.patch("sys.platform", "linux"), \
             mock.patch("os.listdir", return_value=["1"]), \
             mock.patch("builtins.open", return_value=FakeFile(b"other --something")):
            self.assertFalse(self.q.qbittorrent_is_running())

    def test_linux_pid_error_is_skipped(self):
        with self.without_psutil(), mock.patch("sys.platform", "linux"), \
             mock.patch("os.listdir", return_value=["1"]), \
             mock.patch("builtins.open", side_effect=OSError("permission denied")):
            self.assertFalse(self.q.qbittorrent_is_running())

    def test_linux_listdir_error_raises(self):
        with self.without_psutil(), mock.patch("sys.platform", "linux"), \
             mock.patch("os.listdir", side_effect=OSError("no /proc")):
            with self.assertRaises(RuntimeError):
                self.q.qbittorrent_is_running()

    def test_psutil_found(self):
        fake = FakePsutil([FakePsutilProc("qbittorrent.exe")])
        with mock.patch.dict(sys.modules, {"psutil": fake}):
            self.assertTrue(self.q.qbittorrent_is_running())

    def test_psutil_not_found(self):
        fake = FakePsutil([FakePsutilProc("other.exe")])
        with mock.patch.dict(sys.modules, {"psutil": fake}):
            self.assertFalse(self.q.qbittorrent_is_running())

    def test_psutil_iteration_error_raises(self):
        fake = FakePsutil(error=RuntimeError("boom"))
        with mock.patch.dict(sys.modules, {"psutil": fake}):
            with self.assertRaises(RuntimeError) as ctx:
                self.q.qbittorrent_is_running()
        self.assertEqual(
            str(ctx.exception),
            self.q.translate("qbittorrent_check_failed"),
        )

    def test_psutil_bad_proc_info_is_skipped(self):
        fake = FakePsutil([BadInfoProc(), FakePsutilProc("other.exe")])
        with mock.patch.dict(sys.modules, {"psutil": fake}):
            self.assertFalse(self.q.qbittorrent_is_running())


class MainQbittorrentTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()
        self.acquire_lock = mock.patch.object(self.q, "acquire_instance_lock")
        self.release_lock = mock.patch.object(self.q, "release_instance_lock")
        self.acquire_lock_mock = self.acquire_lock.start()
        self.release_lock_mock = self.release_lock.start()
        self.addCleanup(self.acquire_lock.stop)
        self.addCleanup(self.release_lock.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / "torrents.db"
        self.db.write_bytes(b"x" * 1024)
        self.backup = self.root / "torrents.backup.db"
        self.backup.write_bytes(b"backup")

        self.screen_instances = []
        class FakeScreen:
            def __init__(inner):
                inner.lines = []
                self.screen_instances.append(inner)
            def show(inner, *lines):
                inner.lines.append(tuple(str(x) for x in lines))
            def finish(inner, *lines):
                inner.lines.append(tuple(str(x) for x in lines))
        self.screen_cls = mock.patch.object(self.q, "ApplicationScreen", FakeScreen)
        self.screen_cls.start()
        self.addCleanup(self.screen_cls.stop)

    def run_app(self, databases=None, selections=(0,), profile=False, running=False):
        choices = list(selections)
        choose = mock.Mock(side_effect=choices)
        usage = type("Usage", (), {"free": 10 * 1024**3})()
        with mock.patch.object(self.q, "select_language"), \
             mock.patch.object(self.q, "find_databases", return_value=databases or [self.db]), \
             mock.patch.object(self.q, "choose_from_list", choose), \
             mock.patch.object(self.q, "is_qbittorrent_profile_database", return_value=profile), \
             mock.patch.object(self.q, "qbittorrent_is_running", return_value=running), \
             mock.patch.object(self.q.shutil, "disk_usage", return_value=usage), \
             mock.patch.object(self.q, "create_backup", return_value=self.backup) as backup, \
             mock.patch.object(self.q, "clean_database", return_value=(1, 1024, None)) as clean, \
             mock.patch.object(self.q, "confirm_remove_backup", return_value="keep"), \
             mock.patch.object(self.q, "load_config", return_value={}), \
             mock.patch.object(self.q, "save_config", return_value=True), \
             mock.patch.object(self.q, "remove_backup") as remove, \
             mock.patch.object(self.q, "wait_for_enter_or_escape", return_value=False) as result_pause:
            rc = self.q._run_application()
        return rc, choose, backup, clean, remove

    def test_single_database_still_requires_explicit_selection(self):
        rc, choose, backup, clean, _ = self.run_app()
        self.assertEqual(rc, 0)
        choose.assert_called_once()
        backup.assert_called_once_with(self.db, progress=mock.ANY)
        clean.assert_called_once_with(self.db, progress=mock.ANY)
        displayed = [line for screen in self.screen_instances for group in screen.lines for line in group]
        self.assertTrue(any("Database cleaned successfully." in line for line in displayed))
        self.assertTrue(any("Space reclaimed:" in line for line in displayed))

    def test_backup_prompt_clears_results_before_showing_menu(self):
        usage = type("Usage", (), {"free": 10 * 1024**3})()

        def confirm(_backup):
            self.assertEqual(self.screen_instances[-1].lines[-1], ())
            return "keep"

        with mock.patch.object(self.q, "select_language"), \
             mock.patch.object(self.q, "find_databases", return_value=[self.db]), \
             mock.patch.object(self.q, "choose_from_list", return_value=0), \
             mock.patch.object(self.q, "is_qbittorrent_profile_database", return_value=False), \
             mock.patch.object(self.q.shutil, "disk_usage", return_value=usage), \
             mock.patch.object(self.q, "create_backup", return_value=self.backup), \
             mock.patch.object(self.q, "clean_database", return_value=(1, 1024, None)), \
             mock.patch.object(self.q, "confirm_remove_backup", side_effect=confirm), \
             mock.patch.object(self.q, "load_config", return_value={}), \
             mock.patch.object(self.q, "save_config", return_value=True), \
             mock.patch.object(self.q, "wait_for_enter_or_escape", return_value=True):
            self.assertEqual(self.q._run_application(), 0)

    def test_profile_database_running_returns_to_selection(self):
        selections = [0, 0]
        choose = mock.Mock(side_effect=selections)
        usage = type("Usage", (), {"free": 10 * 1024**3})()
        with mock.patch.object(self.q, "select_language"), \
             mock.patch.object(self.q, "find_databases", return_value=[self.db]), \
             mock.patch.object(self.q, "choose_from_list", choose), \
             mock.patch.object(self.q, "is_qbittorrent_profile_database", return_value=True), \
             mock.patch.object(self.q, "qbittorrent_is_running", side_effect=[True, False]), \
             mock.patch.object(self.q.shutil, "disk_usage", return_value=usage), \
             mock.patch.object(self.q, "create_backup", return_value=self.backup), \
             mock.patch.object(self.q, "clean_database", return_value=(0, 0, None)), \
             mock.patch.object(self.q, "confirm_remove_backup", return_value="keep"), \
             mock.patch.object(self.q, "load_config", return_value={}), \
             mock.patch.object(self.q, "save_config", return_value=True), \
             mock.patch.object(self.q, "wait_for_enter_or_escape", return_value=False):
            self.assertEqual(self.q._run_application(), 0)
        self.assertEqual(choose.call_count, 2)
        second_menu_title = choose.call_args_list[1].args[0]
        self.assertIn("qBittorrent is running.", second_menu_title)
        self.assertIn("Choose the database to clean:", second_menu_title)

    def test_local_application_database_ignores_running_qbittorrent(self):
        with mock.patch.object(self.q, "select_language"), \
             mock.patch.object(self.q, "find_databases", return_value=[self.db]), \
             mock.patch.object(self.q, "choose_from_list", return_value=0), \
             mock.patch.object(self.q, "is_qbittorrent_profile_database", return_value=False), \
             mock.patch.object(self.q, "qbittorrent_is_running", return_value=True) as process_check, \
             mock.patch.object(self.q.shutil, "disk_usage", return_value=type("Usage", (), {"free": 10**9})()), \
             mock.patch.object(self.q, "create_backup", return_value=self.backup), \
             mock.patch.object(self.q, "clean_database", return_value=(0, 0, None)), \
             mock.patch.object(self.q, "confirm_remove_backup", return_value="keep"), \
             mock.patch.object(self.q, "load_config", return_value={}), \
             mock.patch.object(self.q, "save_config", return_value=True), \
             mock.patch.object(self.q, "wait_for_enter_or_escape", return_value=False):
            self.assertEqual(self.q._run_application(), 0)
        process_check.assert_not_called()

    def test_insufficient_disk_space_rechecks_after_enter(self):
        usage_low = type("Usage", (), {"free": 1})()
        usage_ok = type("Usage", (), {"free": 10**9})()
        with mock.patch.object(self.q, "select_language"), \
             mock.patch.object(self.q, "find_databases", return_value=[self.db]), \
             mock.patch.object(self.q, "choose_from_list", return_value=0), \
             mock.patch.object(self.q, "is_qbittorrent_profile_database", return_value=False), \
             mock.patch.object(self.q.shutil, "disk_usage", side_effect=[usage_low, usage_ok]) as disk_usage, \
             mock.patch.object(self.q, "wait_for_enter_or_escape", side_effect=[True, False]) as wait_action, \
             mock.patch.object(self.q, "create_backup", return_value=self.backup) as backup, \
             mock.patch.object(self.q, "clean_database", return_value=(0, 0, None)), \
             mock.patch.object(self.q, "confirm_remove_backup", return_value="keep"), \
             mock.patch.object(self.q, "load_config", return_value={}), \
             mock.patch.object(self.q, "save_config", return_value=True):
            self.assertEqual(self.q._run_application(), 0)
        self.assertEqual(disk_usage.call_count, 2)
        self.assertEqual(wait_action.call_count, 2)
        self.assertIn("Press Enter", wait_action.call_args_list[0].args[0])
        backup.assert_called_once_with(self.db, progress=mock.ANY)

    def test_insufficient_disk_space_escape_exits_without_backup(self):
        usage = type("Usage", (), {"free": 1})()
        with mock.patch.object(self.q, "select_language"), \
             mock.patch.object(self.q, "find_databases", return_value=[self.db]), \
             mock.patch.object(self.q, "choose_from_list", return_value=0), \
             mock.patch.object(self.q, "is_qbittorrent_profile_database", return_value=False), \
             mock.patch.object(self.q.shutil, "disk_usage", return_value=usage), \
             mock.patch.object(self.q, "wait_for_enter_or_escape", return_value=False) as wait_action, \
             mock.patch.object(self.q, "create_backup") as backup:
            self.assertEqual(self.q._run_application(), 0)
        wait_action.assert_called_once()
        backup.assert_not_called()

    def test_escape_at_database_selection_exits_without_backup(self):
        with mock.patch.object(self.q, "select_language"), \
             mock.patch.object(self.q, "find_databases", return_value=[self.db]), \
             mock.patch.object(self.q, "choose_from_list", side_effect=self.q.SelectionCancelled), \
             mock.patch.object(self.q, "wait_for_enter_or_escape"), \
             mock.patch.object(self.q, "create_backup") as backup:
            self.assertEqual(self.q._run_application(), 0)
        backup.assert_not_called()

    def test_lock_contention_exits_before_application(self):
        self.acquire_lock_mock.side_effect = self.q.InstanceAlreadyRunning(4321)
        with mock.patch.object(self.q, "_run_application") as run, \
             mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(self.q.main(), 1)
        run.assert_not_called()
        self.release_lock_mock.assert_not_called()

    def test_lock_is_released_after_application_returns(self):
        with mock.patch.object(self.q, "_run_application", return_value=0):
            self.assertEqual(self.q.main(), 0)
        self.release_lock_mock.assert_called_once_with()




class WaitForSpaceActionTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_windows_enter_requests_recheck(self):
        fake = FakeMsvcrt(["\r"])
        class TtyInput(io.StringIO):
            def isatty(self):
                return True
        with mock.patch("sys.platform", "win32"):
            with mock.patch("sys.stdin", TtyInput()):
                with mock.patch("sys.stdout", FakeStdout()):
                    with mock.patch.dict(sys.modules, {"msvcrt": fake}):
                        self.assertTrue(self.q.wait_for_enter_or_escape("retry: "))

    def test_windows_escape_requests_exit(self):
        fake = FakeMsvcrt(["\x1b"])
        class TtyInput(io.StringIO):
            def isatty(self):
                return True
        with mock.patch("sys.platform", "win32"):
            with mock.patch("sys.stdin", TtyInput()):
                with mock.patch("sys.stdout", FakeStdout()):
                    with mock.patch.dict(sys.modules, {"msvcrt": fake}):
                        self.assertFalse(self.q.wait_for_enter_or_escape("retry: "))

    def test_text_fallback_enter_requests_recheck(self):
        with mock.patch("sys.stdin.isatty", return_value=False), \
             mock.patch("sys.stdout.isatty", return_value=False), \
             mock.patch("builtins.input", return_value=""):
            self.assertTrue(self.q.wait_for_enter_or_escape("retry: "))

    def test_text_fallback_esc_text_requests_exit(self):
        with mock.patch("sys.stdin.isatty", return_value=False), \
             mock.patch("sys.stdout.isatty", return_value=False), \
             mock.patch("builtins.input", return_value="esc"):
            self.assertFalse(self.q.wait_for_enter_or_escape("retry: "))


class TranslationCoverageTest(unittest.TestCase):
    def test_every_screen_message_is_translated_for_every_supported_language(self):
        import string

        q = load_module()
        english = q.TRANSLATIONS["en"]
        for code, _name in q.LANGUAGE_CHOICES:
            translated = q.TRANSLATIONS[code]
            self.assertEqual(
                set(translated),
                set(english),
                f"{code} translation keys differ from English",
            )
            for key in english:
                expected_fields = {
                    field_name
                    for _, field_name, _, _ in string.Formatter().parse(english[key])
                    if field_name
                }
                actual_fields = {
                    field_name
                    for _, field_name, _, _ in string.Formatter().parse(translated[key])
                    if field_name
                }
                self.assertEqual(actual_fields, expected_fields, f"{code}.{key} placeholders")
            self.assertFalse(
                translated["delete_backup_prompt"].startswith("\n"),
                f"{code} backup prompt starts with an unwanted blank line",
            )

    def test_missing_legacy_key_still_uses_english_fallback(self):
        q = load_module()
        q.TRANSLATIONS["en"]["test_fallback_key"] = "English fallback"
        q._ACTIVE_LANGUAGE = "ru"
        self.assertEqual(q.translate("test_fallback_key"), "English fallback")


class WindowsVtEnableTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def _make_kernel32(self, handle=1234, original_mode=0x0007,
                       get_mode_result=1, set_mode_result=1):
        import ctypes
        from ctypes import wintypes

        kernel32 = mock.Mock()
        kernel32.GetStdHandle.argtypes = [wintypes.DWORD]
        kernel32.GetStdHandle.restype = ctypes.c_void_p
        kernel32.GetStdHandle.return_value = handle

        calls = {"get_console": [], "set_console": []}

        def fake_get_console_mode(h, mode_ptr):
            calls["get_console"].append((h, mode_ptr))
            ptr = ctypes.cast(mode_ptr, ctypes.POINTER(wintypes.DWORD))
            ptr.contents.value = original_mode
            return get_mode_result

        kernel32.GetConsoleMode.side_effect = fake_get_console_mode
        kernel32.GetConsoleMode.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.GetConsoleMode.restype = wintypes.BOOL

        def fake_set_console_mode(h, mode):
            calls["set_console"].append((h, mode))
            return set_mode_result

        kernel32.SetConsoleMode.side_effect = fake_set_console_mode
        kernel32.SetConsoleMode.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        kernel32.SetConsoleMode.restype = wintypes.BOOL

        return kernel32, calls

    def _enable(self, kernel32):
        import ctypes
        with mock.patch("sys.platform", "win32"), \
             mock.patch.object(ctypes, "WinDLL", return_value=kernel32, create=True):
            return self.q._enable_windows_vt()

    def test_enable_windows_vt_sets_and_restores_mode(self):
        import ctypes
        from ctypes import wintypes

        kernel32, calls = self._make_kernel32()
        restore = self._enable(kernel32)
        self.assertIsNotNone(restore)

        # API signatures are declared on the kernel32 functions.
        self.assertEqual(kernel32.GetStdHandle.argtypes, [wintypes.DWORD])
        self.assertIs(kernel32.GetStdHandle.restype, ctypes.c_void_p)
        self.assertEqual(
            kernel32.GetConsoleMode.argtypes,
            [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)],
        )
        self.assertIs(kernel32.GetConsoleMode.restype, wintypes.BOOL)
        self.assertEqual(
            kernel32.SetConsoleMode.argtypes,
            [ctypes.c_void_p, wintypes.DWORD],
        )
        self.assertIs(kernel32.SetConsoleMode.restype, wintypes.BOOL)

        # GetStdHandle is called with STD_OUTPUT_HANDLE (0xFFFFFFF5).
        kernel32.GetStdHandle.assert_called_once_with(0xFFFFFFF5)
        # GetConsoleMode is called with the stdout handle and a DWORD pointer.
        self.assertEqual(len(calls["get_console"]), 1)
        h, mode_ptr = calls["get_console"][0]
        self.assertEqual(h, 1234)
        ptr = ctypes.cast(mode_ptr, ctypes.POINTER(wintypes.DWORD))
        # The original mode was written through the pointer.
        self.assertEqual(ptr.contents.value, 0x0007)
        # SetConsoleMode is called with the original mode plus
        # ENABLE_PROCESSED_OUTPUT | ENABLE_VIRTUAL_TERMINAL_PROCESSING.
        self.assertEqual(
            calls["set_console"],
            [(1234, 0x0007 | 0x0001 | 0x0004)],
        )
        restore()
        # The restore callable puts back exactly the original mode.
        self.assertEqual(calls["set_console"][-1], (1234, 0x0007))

    def test_getstdhandle_error_returns_none(self):
        kernel32, calls = self._make_kernel32(handle=None)
        restore = self._enable(kernel32)
        self.assertIsNone(restore)
        self.assertEqual(calls["get_console"], [])
        self.assertEqual(calls["set_console"], [])

    def test_invalid_handle_value_returns_none(self):
        import ctypes

        invalid_handle = ctypes.c_void_p(-1).value
        kernel32, calls = self._make_kernel32(handle=invalid_handle)
        restore = self._enable(kernel32)

        self.assertIsNone(restore)
        kernel32.GetStdHandle.assert_called_once_with(0xFFFFFFF5)
        self.assertEqual(calls["get_console"], [])
        self.assertEqual(calls["set_console"], [])

    def test_getconsolemode_error_returns_none(self):
        kernel32, calls = self._make_kernel32(get_mode_result=0)
        restore = self._enable(kernel32)
        self.assertIsNone(restore)
        self.assertEqual(calls["set_console"], [])

    def test_setconsolemode_error_returns_none(self):
        kernel32, calls = self._make_kernel32(set_mode_result=0)
        restore = self._enable(kernel32)
        self.assertIsNone(restore)
        # The enabling SetConsoleMode was attempted with the new mode,
        # but its BOOL result was 0, so no restore callable is returned.
        self.assertEqual(
            calls["set_console"],
            [(1234, 0x0007 | 0x0001 | 0x0004)],
        )

    def test_restore_failure_raises(self):
        kernel32, _ = self._make_kernel32()
        restore = self._enable(kernel32)
        self.assertIsNotNone(restore)
        kernel32.SetConsoleMode.side_effect = lambda h, mode: 0
        with self.assertRaises(RuntimeError):
            restore()


class ChooseFromListDispatchTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_numbered_passed_to_posix_backend(self):
        fake_stdin = mock.Mock()
        fake_stdin.isatty.return_value = True
        with mock.patch("sys.stdin", fake_stdin), \
             mock.patch("sys.platform", "linux"), \
             mock.patch("sys.stdout", FakeStdout()), \
             mock.patch.object(self.q, "_arrow_keys_available", return_value=True), \
             mock.patch.object(self.q, "_arrow_selection") as sel:
            sel.return_value = 0
            idx = self.q.choose_from_list(
                "Pick:", ["A", "B"], initial=0, numbered=False
            )
        self.assertEqual(idx, 0)
        sel.assert_called_once_with("Pick:", ["A", "B"], 0, False, None, None)

    def test_numbered_passed_to_windows_backend(self):
        fake_stdin = mock.Mock()
        fake_stdin.isatty.return_value = True
        with mock.patch("sys.stdin", fake_stdin), \
             mock.patch("sys.platform", "win32"), \
             mock.patch("sys.stdout", FakeStdout()), \
             mock.patch.object(self.q, "_arrow_selection_windows") as win:
            win.return_value = 0
            idx = self.q.choose_from_list(
                "Pick:", ["A", "B"], initial=0, numbered=False
            )
        self.assertEqual(idx, 0)
        win.assert_called_once_with("Pick:", ["A", "B"], 0, False, None, None)


class SelectLanguagePromptTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()
        import tempfile
        self.tmp = tempfile.mkdtemp()
        self.cfg = Path(self.tmp) / "qbdbcleaner.json"
        self.q.config_path = lambda: self.cfg

    def test_prompt_and_unnumbered_options(self):
        out = io.StringIO()
        set_input([""])
        with mock.patch("sys.stdout", out):
            self.q.select_language()
        text = out.getvalue()
        self.assertIn("Choose preferred language:", text)
        self.assertIn("English (default)", text)
        self.assertNotIn("en -", text)
        self.assertNotIn("zh -", text)
        self.assertNotIn("zt -", text)
        for line in text.splitlines():
            if line.startswith(tuple("123456789")):
                self.fail("unexpected numeric prefix in language menu: %r" % line)

    def test_legacy_chinese_config_codes_are_migrated(self):
        for old_code, new_code in (("zh-CN", "zh"), ("zh-TW", "zt")):
            self.cfg.write_text(
                json.dumps({"language": old_code}), encoding="utf-8"
            )
            self.assertEqual(self.q.select_language(), new_code)
            saved = json.loads(self.cfg.read_text(encoding="utf-8"))
            self.assertEqual(saved["language"], new_code)


class LanguageSelectionDynamicTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_language_selection_title_is_translated_for_highlight(self):
        options = self.q.language_options()
        self.assertEqual(
            self.q._language_selection_title(options, 1),
            self.q.TRANSLATIONS["ru"]["language_selection_prompt"],
        )
        self.assertNotEqual(
            self.q._language_selection_title(options, 1),
            options[1],
            "The heading must translate the prompt, not replace it with the language name.",
        )
        self.assertEqual(
            self.q._language_selection_title(options, None),
            self.q.TRANSLATIONS["en"]["language_selection_prompt"],
        )

    def test_every_offered_language_has_a_native_prompt_translation(self):
        q = self.q
        offered = {code for code, _name in q.LANGUAGE_CHOICES}
        self.assertEqual(set(q.TRANSLATIONS), offered)
        english = q.TRANSLATIONS["en"]["language_selection_prompt"]
        for code in offered:
            prompt = q.TRANSLATIONS[code]["language_selection_prompt"]
            self.assertTrue(prompt.strip(), code)
            if code != "en":
                self.assertNotEqual(prompt, english, code)

    def test_language_selection_hint_follows_highlight(self):
        options = self.q.language_options()
        key = self.q._menu_hint_key()
        self.assertEqual(
            self.q._language_selection_hint(options, 1),
            self.q.TRANSLATIONS["ru"][key],
        )

    def test_menu_lines_dynamic_heading_and_hint(self):
        q = self.q
        options = q.language_options()
        lines = q._menu_lines(
            "Choose preferred language:",
            options,
            current=1,
            numbered=False,
            title_fn=lambda cur: q._language_selection_title(options, cur),
            hint_fn=lambda cur: q._language_selection_hint(options, cur),
        )
        # The prompt is translated into the highlighted language.
        self.assertEqual(lines[0], q.TRANSLATIONS["ru"]["language_selection_prompt"])
        self.assertNotEqual(lines[0], options[1])
        # Language names in the list keep their native names.
        self.assertIn(options[0], lines[1])
        self.assertIn(options[1], lines[2])
        # The keyboard instructions below the list follow the highlight.
        self.assertEqual(lines[-1], q._language_selection_hint(options, 1))

    def test_select_language_passes_dynamic_title_and_hint(self):
        import tempfile
        from pathlib import Path
        tmp = tempfile.mkdtemp()
        cfg = Path(tmp) / "qbdbcleaner.json"
        self.q.config_path = lambda: cfg
        with mock.patch.object(self.q, "choose_from_list", return_value=0) as choose:
            self.q.select_language()
        kwargs = choose.call_args.kwargs
        self.assertIn("title_fn", kwargs)
        self.assertIn("hint_fn", kwargs)
        options = self.q.language_options()
        self.assertEqual(
            kwargs["title_fn"](1), self.q.TRANSLATIONS["ru"]["language_selection_prompt"]
        )
        key = self.q._menu_hint_key()
        self.assertEqual(
            kwargs["hint_fn"](1), self.q.TRANSLATIONS["ru"][key]
        )

    def test_menu_lines_tolerates_streams_without_isatty(self):
        class NoIsatty:
            pass

        with mock.patch("sys.stdin", NoIsatty()), \
             mock.patch("sys.stdout", io.StringIO()):
            lines = self.q._menu_lines("Pick:", ["A"])
        self.assertEqual(lines[0], "Pick:")
        self.assertEqual(lines[-1], self.q.TRANSLATIONS["en"]["stage_input_hint"])


class MenuDynamicRenderingTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def test_redraw_menu_uses_dynamic_title_and_hint(self):
        q = self.q
        options = q.language_options()
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            q._redraw_menu(
                "Choose preferred language:",
                options,
                current=1,
                numbered=False,
                width=100,
                title_fn=lambda cur: q._language_selection_title(options, cur),
                hint_fn=lambda cur: q._language_selection_hint(options, cur),
            )
        text = out.getvalue()
        # The heading switches to the highlighted language.
        self.assertIn(q.TRANSLATIONS["ru"]["language_selection_prompt"], text)
        # The option list keeps native names.
        self.assertIn(options[0], text)
        # The hint below the list follows the highlighted language.
        key = q._menu_hint_key()
        self.assertIn(q.TRANSLATIONS["ru"][key], text)

    def test_choose_from_list_passes_dynamic_title_and_hint_to_posix_backend(self):
        q = self.q
        fake_stdin = mock.Mock()
        fake_stdin.isatty.return_value = True
        options = ["A", "B"]
        title_fn = lambda cur: options[cur]
        hint_fn = lambda cur: "HINT"
        with mock.patch("sys.stdin", fake_stdin), \
             mock.patch("sys.platform", "linux"), \
             mock.patch("sys.stdout", FakeStdout()), \
             mock.patch.object(q, "_arrow_keys_available", return_value=True), \
             mock.patch.object(q, "_arrow_selection") as sel:
            sel.return_value = 0
            idx = q.choose_from_list(
                "Pick:", options, initial=0, numbered=False,
                title_fn=title_fn, hint_fn=hint_fn,
            )
        self.assertEqual(idx, 0)
        self.assertEqual(
            sel.call_args.args,
            ("Pick:", options, 0, False, title_fn, hint_fn),
        )


class RunApplicationOrderTest(unittest.TestCase):
    def test_select_language_runs_before_screen_creation(self):
        q = load_module()
        calls = []

        class FakeScreen:
            def __init__(self):
                calls.append("screen")

            def show(self, *lines):
                pass

            def finish(self, *lines):
                pass

        with mock.patch.object(
            q, "select_language", side_effect=lambda: calls.append("lang")
        ), \
             mock.patch.object(q, "ApplicationScreen", FakeScreen), \
             mock.patch.object(q, "find_databases", return_value=[]):
            q._run_application()
        self.assertEqual(calls, ["lang", "screen"])

    def test_language_selection_cancel_exits_before_screen(self):
        q = load_module()
        with mock.patch.object(
            q, "select_language", side_effect=q.SelectionCancelled
        ), \
             mock.patch.object(q, "ApplicationScreen") as Screen:
            result = q._run_application()
        self.assertEqual(result, 0)
        Screen.assert_not_called()

    def test_saved_language_is_active_before_header(self):
        import json
        import tempfile
        from pathlib import Path
        q = load_module()
        tmp = tempfile.mkdtemp()
        cfg = Path(tmp) / "qbdbcleaner.json"
        cfg.write_text(json.dumps({"language": "ru"}), encoding="utf-8")
        q.config_path = lambda: cfg
        self.assertEqual(q.select_language(), "ru")
        self.assertEqual(q._ACTIVE_LANGUAGE, "ru")
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            q.ApplicationScreen().show_header()
        self.assertIn(q.TRANSLATIONS["ru"]["app_subtitle"], out.getvalue())


class ApplicationScreenStartupTest(unittest.TestCase):
    def test_constructor_resets_first_run_menu_before_header(self):
        q = load_module()
        out = io.StringIO()
        out.write("first-run language menu output" + chr(10))

        with (
            mock.patch.object(q, "_isatty", return_value=True),
            mock.patch("sys.stdout", out),
        ):
            q.ApplicationScreen()

        rendered = out.getvalue()
        reset = rendered.rfind("\x1b[H\x1b[2J")
        self.assertGreater(reset, rendered.index("first-run language menu output"))
        self.assertTrue(
            rendered[reset:].startswith("\x1b[H\x1b[2Jqbdbcleaner v"),
            "The application header must be rendered at the reset cursor position.",
        )


    def test_finish_uses_exit_hint_and_enter_or_escape_wait(self):
        q = load_module()
        out = io.StringIO()
        with mock.patch.object(q, "_isatty", return_value=False), \
             mock.patch("sys.stdout", out):
            screen = q.ApplicationScreen()
            with mock.patch.object(q, "wait_for_enter_or_escape") as wait_action:
                screen.finish("Done")
        rendered = out.getvalue()
        self.assertIn(q.translate("stage_exit_hint"), rendered)
        self.assertNotIn("Press any key", rendered)
        wait_action.assert_called_once_with("")


class ArrowSelectionDynamicTitleTest(unittest.TestCase):
    def setUp(self):
        self.q = load_module()

    def fake_posix_modules(self):
        termios = mock.Mock()
        termios.TCSADRAIN = 1
        termios.tcgetattr.return_value = object()
        tty = mock.Mock()
        return termios, tty

    def test_redraw_uses_dynamic_heading_and_hint(self):
        q = self.q
        termios, tty = self.fake_posix_modules()
        out = io.StringIO()
        with mock.patch.dict(sys.modules, {"termios": termios, "tty": tty}):
            with mock.patch("sys.stdin", FakeStdin(["\r"])):
                with mock.patch("sys.stdout", out):
                    idx = q._arrow_selection(
                        "Pick:",
                        ["A", "B"],
                        1,
                        False,
                        title_fn=lambda cur: f"H{cur}",
                        hint_fn=lambda cur: f"hint{cur}",
                    )
        self.assertEqual(idx, 1)
        text = out.getvalue()
        # The heading follows the currently highlighted option.
        self.assertIn("H1", text)
        # The keyboard instructions follow the same index.
        self.assertIn("hint1", text)


if __name__ == "__main__":
    unittest.main()
