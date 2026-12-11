"""Example plugin. Copy this file, change the regex and the reply - that's a new skill.

A handler receives (j, m, text):
    j     the Jarvis engine   (j.say(...), j.ask("question?"), j.confirm("sure?"), j.ai.complete(system, user))
    m     the regex match     (m.group(1) ...)
    text  what the user said
Return the sentence to speak, "" to stay silent, or None to let other skills / the AI answer.
"""
import random
from core.commands import command


@command(r"\b(?:flip a coin|toss a coin)\b", first=True)
def coin(j, m, text):
    return f"It's {random.choice(['heads', 'tails'])}."


@command(r"\broll (?:a |the )?dice\b", first=True)
def dice(j, m, text):
    return f"You rolled a {random.randint(1, 6)}."
