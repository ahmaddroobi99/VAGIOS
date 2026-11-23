"""Regression coverage for dictation fidelity and offline startup."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.gateways import memory_gateway, memory_log  # noqa: F401
from voice_os.text import apply_punctuation
from voice_os import stt
from tests.grants import with_grant


class ReadinessTests(unittest.TestCase):
    def test_dictation_preserves_names_unicode_and_lines(self):
        self.assertEqual(apply_punctuation('NASA uses Python comma café period'), 'NASA uses Python, café.')
        self.assertEqual(apply_punctuation('Hello\n\nWorld'), 'Hello\n\nWorld')
        self.assertEqual(apply_punctuation('i work here period i like it'), 'I work here. I like it')
        self.assertEqual(apply_punctuation('one comma comma two'), 'One,, two')

    def test_missing_model_does_not_download(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(stt, 'MODEL', Path(folder) / 'missing'):
                # GATE-2's E10: the refusal is all there is; no downloader is left to call.
                with self.assertRaisesRegex(RuntimeError, 'Model download requires explicit approval'):
                    stt.ensure_model()
                self.assertFalse(hasattr(stt, '_download_with_python'))

def _xclip(held=b'old clipboard', offered=b'TARGETS\nUTF8_STRING\nSTRING\n', owner=True, readable=True, calls=None):
    """A stand-in for subprocess.run that answers xclip like a clipboard owner would."""
    import subprocess

    def run(args, **kwargs):
        if calls is not None:
            calls.append((args, kwargs.get('input')))
        if '-o' in args:
            if not owner:
                return subprocess.CompletedProcess(args, 1, b'', b'Error: target TARGETS not available')
            if 'TARGETS' in args:
                return subprocess.CompletedProcess(args, 0, offered, b'')
            return subprocess.CompletedProcess(args, 0 if readable else 1, held if readable else b'', b'')
        return subprocess.CompletedProcess(args, 0, b'', b'')
    return run


class ClipboardTests(unittest.TestCase):
    @with_grant("type")
    def test_paste_restores_clipboard_on_failure_and_leaves_primary_alone(self):
        from voice_os.desktop import Desktop
        calls = []
        with patch('voice_os.desktop.subprocess.run', side_effect=_xclip(calls=calls)):
            with patch.object(Desktop, 'key', side_effect=OSError('no focus')):
                self.assertFalse(Desktop().paste_text('new words'))
        writes = [(args, data) for args, data in calls if '-i' in args]
        self.assertEqual(writes[-1][1], b'old clipboard')
        self.assertNotIn('-t', writes[-1][0])
        self.assertFalse(any('primary' in args for args, _data in calls))

    @with_grant("type")
    def test_empty_clipboard_still_pastes_and_is_left_empty(self):
        # 2026-10-30 22:11: nothing was copied, xclip -o exited 1, and every phrase in ChatGPT failed.
        from voice_os.desktop import Desktop
        calls = []
        desk = Desktop()
        with patch('voice_os.desktop.subprocess.run', side_effect=_xclip(owner=False, calls=calls)):
            with patch.object(desk, 'key') as key:
                self.assertTrue(desk.paste_text('hello there'))
                key.assert_called_once_with('ctrl+v')
        writes = [data for args, data in calls if '-i' in args]
        self.assertEqual(writes, [b'hello there', b''])

    @with_grant("pointer")
    def test_scrolling_never_waits_for_a_pointer_that_is_already_there(self):
        # 2026-11-01: "mousemove --sync" to where the glide had left the pointer waited 15 s on every scroll.
        from types import SimpleNamespace

        from voice_os.desktop import Desktop
        calls = []
        desk = Desktop()
        run = lambda args, **kw: calls.append(args) or SimpleNamespace(stdout=b"X=5\nY=6\n", returncode=0)  # noqa: E731
        with patch('voice_os.desktop.subprocess.run', side_effect=run), patch.object(desk, 'geometry', return_value=(0, 0, 800, 600)):
            desk.scroll(42, 3, down=True)
        wheel = [args for args in calls if 'click' in args]
        self.assertEqual(len(wheel), 1)
        self.assertNotIn('--sync', wheel[0])
        self.assertEqual(calls[-1], ['xdotool', 'mousemove', '5', '6'])

    @with_grant("type")
    def test_a_copied_picture_is_put_back_as_a_picture(self):
        from voice_os.desktop import Desktop
        calls = []
        desk = Desktop()
        run = _xclip(held=b'\x89PNG', offered=b'TARGETS\nimage/png\n', calls=calls)
        with patch('voice_os.desktop.subprocess.run', side_effect=run):
            with patch.object(desk, 'key'):
                self.assertTrue(desk.paste_text('words'))
        args, data = [(args, data) for args, data in calls if '-i' in args][-1]
        self.assertEqual(data, b'\x89PNG')
        self.assertEqual(args[args.index('-t') + 1], 'image/png')

    @with_grant("type")
    def test_unreadable_clipboard_is_not_overwritten(self):
        from voice_os.desktop import Desktop
        calls = []
        desk = Desktop()
        with patch('voice_os.desktop.subprocess.run', side_effect=_xclip(readable=False, calls=calls)):
            with patch.object(desk, 'key') as key:
                self.assertFalse(desk.paste_text('words'))
                key.assert_not_called()
        self.assertFalse(any('-i' in args for args, _data in calls))

class DraftVersionTests(unittest.TestCase):
    def test_form_metadata_versions_continue_after_restart(self):
        import json
        from voice_os.audit import AuditLog
        from voice_os.forms import FormSession
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'drafts.jsonl'
            first = FormSession(AuditLog(), drafts=path, gateway=memory_gateway())
            first._save('preview', 'Form', {'Name': 'Ada'}, [])
            second = FormSession(AuditLog(), drafts=path, gateway=memory_gateway())
            second._save('preview', 'Form', {'Name': 'Ada'}, [])
            records = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([record['version'] for record in records], [1, 2])
            self.assertNotIn('Ada', path.read_text())

class PasteGuardTests(unittest.TestCase):
    @with_grant("type")
    def test_changed_focus_or_cancel_after_clipboard_write_prevents_paste(self):
        from voice_os.desktop import Desktop
        allowed = [True]
        answer = _xclip()
        def run(args, **kwargs):
            if kwargs.get('input') == b'new words':
                allowed[0] = False
            return answer(args, **kwargs)
        desk = Desktop()
        with patch('voice_os.desktop.subprocess.run', side_effect=run):
            with patch.object(desk, 'key') as key:
                self.assertFalse(desk.paste_text('new words', guard=lambda: allowed[0]))
                key.assert_not_called()

class RecognitionSafetyTests(unittest.TestCase):
    def test_partly_unknown_command_cannot_open_or_approve(self):
        from tests.test_m1 import Desk
        from voice_os.cancel import CancelToken
        from voice_os.ptt import Actor
        desk = Desk()
        launched = []
        actor = Actor(desk, CancelToken(), spawn=lambda argv: launched.append(argv), effects=memory_log())
        self.assertEqual(actor.accept('open [unk] terminal'), 'I did not catch that.')
        self.assertEqual(launched, [])

    def test_bad_recognition_payloads_are_not_transcripts(self):
        for payload in ('[]', 'null', '{"text": ["open terminal"]}', '{"text": 42}', 'broken'):
            self.assertEqual(stt._result_text(payload), '')

class MemorySafetyTests(unittest.TestCase):
    def test_low_memory_refuses_model_load(self):
        from voice_os.paths import COMMAND_MODEL
        with patch.object(stt, 'available_memory_bytes', return_value=16 * 1024 * 1024, create=True):
            with patch('vosk.Model') as model:
                with self.assertRaisesRegex(RuntimeError, 'memory'):
                    stt.Transcriber(COMMAND_MODEL)
                model.assert_not_called()


class WritingAuditTests(unittest.TestCase):
    def test_the_audit_names_the_page_written_in_not_mousepad(self):
        from voice_os.ptt import _goal_target
        self.assertEqual(_goal_target("Write in ChatGPT."), "chatgpt")
        self.assertEqual(_goal_target("Dictate into VS Code."), "vs code")
        self.assertEqual(_goal_target("Type into Google Docs."), "google docs")
        self.assertEqual(_goal_target("Scratch the last phrase."), "")


class GrammarVocabularyTests(unittest.TestCase):
    def test_grammars_leave_out_words_the_command_model_lacks(self):
        import json
        from voice_os.parse import command_grammar, is_command_phrase, page_grammar
        for grammar in (command_grammar(), page_grammar()):
            words = {word for phrase in json.loads(grammar) for word in phrase.split()}
            self.assertNotIn("vscode", words)
            self.assertNotIn("readme", words)
            self.assertIn("open vs code", json.loads(grammar))
        # Typed commands keep them.
        self.assertTrue(is_command_phrase("open vscode"))


class ViewableTests(unittest.TestCase):
    def test_minimized_and_unmapped_windows_are_not_viewable(self):
        import subprocess
        from voice_os.desktop import Desktop

        def answer(state: bytes, mapped: bytes):
            def run(args, **kwargs):
                if args[0] == "xprop":
                    return subprocess.CompletedProcess(args, 0, state, b"")
                return subprocess.CompletedProcess(args, 0, b"  Map State: " + mapped + b"\n", b"")
            return run

        cases = (
            (b"_NET_WM_STATE(ATOM) = _NET_WM_STATE_FOCUSED", b"IsViewable", True),
            (b"_NET_WM_STATE(ATOM) = _NET_WM_STATE_HIDDEN", b"IsViewable", False),
            (b"_NET_WM_STATE:  not found.", b"IsUnMapped", False),
            (b"_NET_WM_STATE:  not found.", b"IsUnviewable", False),
        )
        for state, mapped, expected in cases:
            with self.subTest(state=state, mapped=mapped):
                with patch("voice_os.desktop.subprocess.run", side_effect=answer(state, mapped)):
                    self.assertIs(Desktop().viewable(42), expected)
