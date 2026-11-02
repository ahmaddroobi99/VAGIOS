"""Fact-preserving local resume templates; no generated personal claims."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from voice_os.paths import private_dir


@dataclass
class ResumeDraft:
    profile: Path
    directory: Path
    text: str = ''

    def prepare(self) -> str:
        self.text = ''
        try:
            if self.profile.is_symlink() or self.profile.stat().st_size > 65536:
                raise ValueError('The approved profile must be a small regular JSON file.')
            facts = json.loads(self.profile.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise ValueError('Create a valid approved profile in state/profile.json first.') from exc
        if not isinstance(facts, dict):
            raise ValueError('The profile must contain named facts.')
        def value(key: str) -> str:
            result = facts.get(key, '')
            if not isinstance(result, str) or len(result) > 4000:
                raise ValueError(f'Invalid profile fact: {key}.')
            return result.strip()
        name = ' '.join(part for part in (value('first_name'), value('last_name')) if part)
        contact = ' | '.join(part for part in (value('email'), value('phone')) if part)
        parts = [part for part in (name, contact) if part]
        summary = value('summary')
        if summary:
            parts.extend(['Summary', summary])
        for key, label in [('experience', 'Experience'), ('education', 'Education'), ('skills', 'Skills')]:
            items = facts.get(key, [])
            if not isinstance(items, list) or len(items) > 50 or any(not isinstance(item, str) or len(item) > 2000 for item in items):
                raise ValueError(f'{label} must be a list of supplied text facts.')
            supplied = [item.strip() for item in items if item.strip()]
            if supplied:
                parts.extend([label, '\n'.join('- ' + item for item in supplied)])
        if not parts:
            raise ValueError('The profile contains no resume facts. Nothing was invented.')
        self.text = '\n\n'.join(parts) + '\n'
        return self.text

    def save(self) -> Path:
        if not self.text:
            raise ValueError('Prepare a resume draft first.')
        if self.directory.is_symlink():
            raise ValueError('Resume draft directory must not be a symbolic link.')
        private_dir(self.directory)
        # Exclusive creation preserves every previous version and avoids symlink overwrites.
        for version in range(1, 10001):
            path = self.directory / f'resume-{version:04d}.txt'
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                continue
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                handle.write(self.text)
            if path.read_text(encoding='utf-8') != self.text:
                raise OSError('Saved draft could not be verified.')
            return path
        raise ValueError('Resume draft version limit reached.')
