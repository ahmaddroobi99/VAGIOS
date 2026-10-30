import unittest

from voice_os.draft import DictationDraft


class DraftTests(unittest.TestCase):
    def test_collect_edit_and_clear_do_not_execute_commands(self):
        draft = DictationDraft()
        draft.append('hello comma NASA')
        draft.append('new paragraph')
        draft.append('open terminal')
        self.assertEqual(draft.text, 'Hello, NASA\n\nOpen terminal')
        draft.replace('Edited café.\nSecond line.')
        self.assertEqual(draft.text, 'Edited café.\nSecond line.')
        draft.clear()
        self.assertEqual(draft.text, '')

    def test_empty_unknown_and_size_limit(self):
        draft = DictationDraft(limit=12)
        self.assertFalse(draft.append('[unk]'))
        self.assertTrue(draft.append('hello'))
        self.assertFalse(draft.append('this will exceed the limit'))
        self.assertEqual(draft.text, 'Hello')
        with self.assertRaises(ValueError):
            draft.replace('x' * 13)
