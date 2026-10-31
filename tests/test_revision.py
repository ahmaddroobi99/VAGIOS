"""Revision proposals never replace an editor until fresh approval."""
import json
import unittest

from tests.test_m4 import Pad, _actor


class Editor(Pad):
    def __init__(self):
        super().__init__()
        self.selected_all = False

    def key(self, combo):
        super().key(combo)
        if combo == 'ctrl+a':
            self.selected_all = True
        elif combo == 'End':
            self.selected_all = False

    def paste_text(self, text):
        if self.selected_all:
            self.body[self.active.id] = ''
        self.selected_all = False
        return super().paste_text(text)


def setup(**kwargs):
    desk = Editor()
    wid = desk.add('mousepad', 'Draft - Mousepad')
    desk.focus(wid)
    desk.body[wid] = 'hello  NASA . i work here'
    actor = _actor(desk, **kwargs)
    return desk, wid, actor


class RevisionTests(unittest.TestCase):
    def test_preview_approve_and_verified_undo(self):
        desk, wid, actor = setup()
        original = desk.body[wid]
        preview = actor.accept('proofread that')
        self.assertIn('approve', preview.lower())
        self.assertEqual(desk.body[wid], original)
        self.assertIn('Hello NASA. I work here', preview)
        self.assertIn('revision', actor.board_lines()[1].lower())
        self.assertIn('Say approve', actor.accept('yes'))
        self.assertEqual(desk.body[wid], original)
        self.assertIn('Replaced', actor.accept('approve'))
        self.assertEqual(desk.body[wid], 'Hello NASA. I work here')
        self.assertIn('Restored', actor.accept('undo last action'))
        self.assertEqual(desk.body[wid], original)
        audit = json.dumps(actor.runtime.audit.records)
        self.assertNotIn('NASA', audit)

    def test_stale_document_and_expiry_prevent_replacement(self):
        now = [1.0]
        desk, wid, actor = setup(clock=lambda: now[0])
        actor.accept('proofread that')
        desk.body[wid] = 'changed by user'
        self.assertIn('changed', actor.accept('approve').lower())
        self.assertEqual(desk.body[wid], 'changed by user')
        actor.accept('proofread that')
        now[0] = 17.0
        self.assertIn('expired', actor.accept('approve').lower())
        self.assertEqual(desk.body[wid], 'changed by user')

    def test_reject_cancel_and_read_only_do_not_write(self):
        for command in ('reject', 'cancel everything'):
            desk, wid, actor = setup()
            original = desk.body[wid]
            actor.accept('proofread that')
            actor.accept(command)
            self.assertEqual(desk.body[wid], original)
            self.assertIsNone(actor.writer.revision)
        desk, wid, actor = setup(read_only=True)
        original = desk.body[wid]
        actor.accept('proofread that')
        actor.accept('approve')
        self.assertEqual(desk.body[wid], original)

    def test_explicit_replacement_preserves_other_words(self):
        desk, wid, actor = setup()
        actor.accept('replace work with live')
        self.assertEqual(desk.body[wid], 'hello  NASA . i work here')
        actor.accept('approve')
        self.assertEqual(desk.body[wid], 'hello  NASA . i live here')

    def test_focus_loss_and_stale_undo_are_refused(self):
        desk, wid, actor = setup()
        actor.accept('proofread that')
        actor.accept('approve')
        desk.body[wid] = 'new writing'
        self.assertIn('changed', actor.accept('undo last action').lower())
        self.assertEqual(desk.body[wid], 'new writing')
        actor.accept('proofread that')
        desk.stick = False
        desk.focus(desk.add('terminal', 'Terminal'))
        self.assertIn('focus', actor.accept('approve').lower())
        self.assertEqual(desk.body[wid], 'new writing')

    def test_professional_rewriting_is_honestly_unavailable(self):
        desk, wid, actor = setup()
        self.assertIn('provider', actor.accept('rewrite professionally').lower())
        self.assertEqual(desk.body[wid], 'hello  NASA . i work here')

class ModelRewriteTests(unittest.TestCase):
    def _model(self, text):
        from tests.test_assistant import FakeAssistant
        from voice_os.assistant import Answer

        return FakeAssistant(answer=Answer(text=text, model="stub", stop_reason="end_turn"))

    def test_a_model_rewrite_is_a_preview_until_approve(self):
        model = self._model("Hello NASA. I work here.")
        desk, wid, actor = setup(local_model=model)
        preview = actor.accept('make it shorter')
        self.assertEqual(preview, "Revision preview: Hello NASA. I work here. Say approve within 15 seconds, or reject.")
        self.assertEqual(desk.body[wid], 'hello  NASA . i work here')
        self.assertIn("Instruction: Make this text shorter.", model.prompts[0])
        self.assertIn('Replaced', actor.accept('approve'))
        self.assertEqual(desk.body[wid], 'Hello NASA. I work here.')

    def test_a_rejected_rewrite_leaves_the_original(self):
        desk, wid, actor = setup(local_model=self._model("Something else entirely."))
        actor.accept('rewrite professionally')
        actor.accept('reject')
        self.assertEqual(desk.body[wid], 'hello  NASA . i work here')

    def test_a_draft_with_a_secret_never_reaches_the_model(self):
        model = self._model("x")
        desk, wid, actor = setup(local_model=model)
        desk.body[wid] = 'my password = hunter2'
        self.assertIn('password or key', actor.accept('make it more formal'))
        self.assertEqual(model.prompts, [])

    def test_without_a_model_fix_the_grammar_is_the_offline_cleanup(self):
        desk, wid, actor = setup()
        self.assertIn('Hello NASA. I work here', actor.accept('fix the grammar'))
        actor.accept('reject')
        self.assertIn('provider', actor.accept('make it shorter').lower())


class ReviewRegressionTests(unittest.TestCase):
    def test_revision_reads_exact_editor_not_other_accessible_document(self):
        desk, wid, actor = setup(reader=lambda _pid: 'OTHER DOCUMENT  needs cleanup')
        actor.writer.command_line = lambda _pid: 'mousepad'
        actor.accept('proofread that')
        actor.accept('approve')
        self.assertEqual(desk.body[wid], 'Hello NASA. I work here')

    def test_entire_revision_must_fit_visible_preview(self):
        desk, wid, actor = setup()
        desk.body[wid] = 'hello ' * 120
        actor.accept('proofread that')
        self.assertIsNone(actor.writer.revision)
        actor.accept('approve')
        self.assertEqual(desk.body[wid], 'hello ' * 120)

    def test_replacement_keeps_supplied_case(self):
        desk, wid, actor = setup()
        actor.accept('replace work with NASA')
        actor.accept('approve')
        self.assertEqual(desk.body[wid], 'hello  NASA . i NASA here')

    def test_revision_and_resume_commands_are_in_recognition_grammar(self):
        from voice_os.parse import command_grammar
        grammar = json.loads(command_grammar())
        for phrase in ('proofread that', 'draft resume', 'read resume draft', 'save resume draft', 'rewrite professionally'):
            self.assertIn(phrase, grammar)
