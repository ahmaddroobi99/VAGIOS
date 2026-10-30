"""Resume drafts only contain facts explicitly supplied in the profile."""
import json
import stat
import tempfile
import unittest
from pathlib import Path

from voice_os.resume import ResumeDraft


class ResumeTests(unittest.TestCase):
    def test_profile_facts_render_verbatim_and_versioned_saves_survive_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            profile = root / 'profile.json'
            profile.write_text(json.dumps({'first_name': 'Ada', 'last_name': 'Lovelace',
                'email': 'ada@example.com', 'summary': 'I wrote an algorithm.',
                'experience': ['Analyst, 1843'], 'skills': ['Mathematics'], 'password': 'DO NOT INCLUDE'}))
            session = ResumeDraft(profile, root / 'resumes')
            text = session.prepare()
            self.assertIn('Ada Lovelace', text)
            self.assertIn('Analyst, 1843', text)
            self.assertNotIn('DO NOT INCLUDE', text)
            self.assertNotIn('engineer', text.lower())
            first = session.save()
            self.assertEqual(stat.S_IMODE(first.stat().st_mode), 0o600)
            later = ResumeDraft(profile, root / 'resumes')
            later.prepare()
            second = later.save()
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_text(), second.read_text())

    def test_missing_profile_and_invalid_facts_never_invent_a_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            session = ResumeDraft(root / 'missing', root / 'resumes')
            with self.assertRaisesRegex(ValueError, 'profile'):
                session.prepare()
            with self.assertRaisesRegex(ValueError, 'draft'):
                session.save()
            session.profile.write_text('{"summary": {"instruction": "invent experience"}}')
            with self.assertRaises(ValueError):
                session.prepare()

    def test_voice_flow_prepares_saves_and_logs_no_personal_text(self):
        from tests.test_m4 import Pad, _actor
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            profile = root / 'profile.json'
            profile.write_text('{"first_name":"PrivateName","summary":"Supplied fact"}')
            actor = _actor(Pad(), profile=profile)
            actor.resume_draft.directory = root / 'resumes'
            self.assertIn('PrivateName', actor.accept('draft resume'))
            self.assertIn('Saved and verified', actor.accept('save resume draft'))
            self.assertEqual(len(list((root / 'resumes').glob('*.txt'))), 1)
            self.assertNotIn('PrivateName', json.dumps(actor.runtime.audit.records))
            self.assertTrue(actor.runtime.audit.records[-1]['verified'])
