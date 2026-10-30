"""Private in-memory dictation draft. Collection never invokes capabilities."""
from __future__ import annotations

from dataclasses import dataclass

from voice_os.text import apply_punctuation


@dataclass
class DictationDraft:
    text: str = ''
    limit: int = 20000

    def append(self, transcript: str) -> bool:
        if not transcript.strip() or '[unk]' in transcript:
            return False
        phrase = apply_punctuation(transcript)
        separator = ' ' if self.text and not self.text[-1].isspace() and phrase and phrase[0] not in '\n.,!?;:' else ''
        proposed = self.text + separator + phrase
        if len(proposed) > self.limit:
            return False
        self.text = proposed
        return True

    def replace(self, text: str) -> None:
        if len(text) > self.limit:
            raise ValueError('Draft limit is 20,000 characters.')
        self.text = text

    def clear(self) -> None:
        self.text = ''
