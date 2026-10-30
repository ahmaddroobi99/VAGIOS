"""Regression coverage for dictation fidelity and offline startup."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from voice_os.text import apply_punctuation
from voice_os import stt


class ReadinessTests(unittest.TestCase):
    def test_dictation_preserves_names_unicode_and_lines(self):
        self.assertEqual(apply_punctuation('NASA uses Python comma café period'), 'NASA uses Python, café.')
        self.assertEqual(apply_punctuation('Hello\n\nWorld'), 'Hello\n\nWorld')
        self.assertEqual(apply_punctuation('i work here period i like it'), 'I work here. I like it')
        self.assertEqual(apply_punctuation('one comma comma two'), 'One,, two')

    def test_missing_model_does_not_download(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(stt, 'MODEL', Path(folder) / 'missing'):
                with patch.object(stt, '_download_with_python') as download:
                    with self.assertRaisesRegex(RuntimeError, 'missing'):
                        stt.ensure_model()
                    download.assert_not_called()

class ClipboardTests(unittest.TestCase):
    def test_paste_restores_clipboard_on_failure_and_leaves_primary_alone(self):
        import subprocess
        from voice_os.desktop import Desktop
        calls = []
        def run(args, **kwargs):
            calls.append((args, kwargs.get('input')))
            return subprocess.CompletedProcess(args, 0, b'old clipboard', b'')
        with patch('voice_os.desktop.subprocess.run', side_effect=run):
            with patch.object(Desktop, 'key', side_effect=OSError('no focus')):
                self.assertFalse(Desktop().paste_text('new words'))
        writes = [(args, data) for args, data in calls if '-i' in args]
        self.assertEqual(writes[-1][1], b'old clipboard')
        self.assertFalse(any('primary' in args for args, _data in calls))

class DraftVersionTests(unittest.TestCase):
    def test_form_metadata_versions_continue_after_restart(self):
        import json
        from voice_os.audit import AuditLog
        from voice_os.forms import FormSession
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'drafts.jsonl'
            first = FormSession(AuditLog(), drafts=path)
            first._save('preview', 'Form', {'Name': 'Ada'}, [])
            second = FormSession(AuditLog(), drafts=path)
            second._save('preview', 'Form', {'Name': 'Ada'}, [])
            records = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([record['version'] for record in records], [1, 2])
            self.assertNotIn('Ada', path.read_text())

class PasteGuardTests(unittest.TestCase):
    def test_changed_focus_or_cancel_after_clipboard_write_prevents_paste(self):
        import subprocess
        from voice_os.desktop import Desktop
        allowed = [True]
        def run(args, **kwargs):
            if kwargs.get('input') == b'new words':
                allowed[0] = False
            return subprocess.CompletedProcess(args, 0, b'old clipboard', b'')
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
        actor = Actor(desk, CancelToken(), spawn=lambda argv: launched.append(argv))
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
