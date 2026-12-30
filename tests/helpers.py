"""What a patient caller says to the questions that a test is not about."""

REST = {"self_sure": "No", "phone": "No", "visit": "Tomorrow", "other_death": "No", "second": "No", "when_died": "November 2026", "certificate": "Yes"}


def finish(call, last="Yes"):
    """Answer the remaining questions, and say `last` when the agent reads back what it will write."""
    while not call.done:
        call.reply(last if call.state in ("sure_alive", "confirm_alive", "confirm_died") else REST[call.state])
    return call


def kinds(call):
    return {f.kind for f in call.facts}
