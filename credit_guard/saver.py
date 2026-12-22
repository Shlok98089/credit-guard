"""Save money: tidy up prompts and remember answers we already paid for."""

import hashlib
import json
import os
import re
import textwrap
from datetime import date


class CacheFileError(Exception):
    """Raised when the cache file exists but cannot be understood."""


def clean_prompt(text):
    """Remove blank lines and extra spaces. Indentation is kept, for code."""
    lines = []
    for line in text.splitlines():
        line = line.rstrip()
        if line:
            # Squeeze repeated spaces, but only after the first visible character.
            lines.append(re.sub(r"(?<=\S)[ \t]{2,}", " ", line))
    # dedent removes indentation that every line shares.
    return textwrap.dedent("\n".join(lines))


class AnswerCache:
    """Remember replies, so the same question is not paid for twice."""

    def __init__(self, path=None, expiry_days=7, today=date.today):
        if expiry_days <= 0:
            raise ValueError("expiry_days must be above 0.")
        self.path = path  # with no path, answers are kept in memory only
        self.expiry_days = expiry_days
        self._today = today
        self._answers = {}  # key -> {"reply": ..., "cost": ..., "date": ...}
        if path is not None:
            self._load()

    def get(self, model, prompt, max_tokens, test_mode=False):
        """Return (reply, cost) if we have a fresh answer, otherwise None."""
        answer = self._answers.get(self._key(model, prompt, max_tokens, test_mode))
        if answer is None or self._is_old(answer):
            return None
        return answer["reply"], answer["cost"]

    def put(self, model, prompt, max_tokens, reply, cost, test_mode=False):
        """Remember a reply and what it cost."""
        self._answers[self._key(model, prompt, max_tokens, test_mode)] = {
            "reply": reply,
            "cost": cost,
            "date": self._today().isoformat(),
        }
        if self.path is not None:
            self._save()

    def _key(self, model, prompt, max_tokens, test_mode):
        # A fingerprint of the request, so the question itself is not stored.
        # test_mode is included so a fake reply is never used as a real one.
        request = json.dumps([model, prompt, max_tokens, test_mode])
        return hashlib.sha256(request.encode("utf-8")).hexdigest()

    def _is_old(self, answer):
        age = self._today() - date.fromisoformat(answer["date"])
        return age.days >= self.expiry_days

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as file:
                answers = json.load(file)
            # Check every entry now, so a bad file fails here with a clear message.
            for answer in answers.values():
                date.fromisoformat(answer["date"])
                if not isinstance(answer["reply"], str) or not answer["cost"] >= 0:
                    raise ValueError("bad entry")
        except FileNotFoundError:
            return
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise CacheFileError(
                f"Cache file '{self.path}' is broken. Delete it to start a new one."
            ) from error
        self._answers = answers

    def _save(self):
        # Drop expired answers so the file does not grow for ever.
        self._answers = {
            key: answer
            for key, answer in self._answers.items()
            if not self._is_old(answer)
        }
        temporary = f"{self.path}.tmp"
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(self._answers, file, indent=2)
        os.replace(temporary, self.path)
