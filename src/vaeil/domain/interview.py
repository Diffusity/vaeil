"""Questions retain the interviewee's own context without sending it to a provider."""


class SpeechUnavailable(ValueError):
    """The interview provider could not produce a usable result."""


FICTIONAL_COACHING_EXAMPLE = "I like quiet walks and would like to invite my Match to one, but I am unsure how to ask."
FIRST_QUESTION = "What is something you value doing with the people closest to you?"
FOLLOW_UPS = (
    "What makes that experience important to you?",
    "How would you like a partner to share in that?",
    "Can you describe another time that mattered to you?",
)


def spoken_interview_prompt(turn_count: int) -> str:
    return FOLLOW_UPS[(turn_count - 1) % len(FOLLOW_UPS)] if turn_count else FIRST_QUESTION


def interview_view(turns: list[dict[str, str]], generation: int):
    question = spoken_interview_prompt(len(turns))
    if turns:
        answer = turns[-1]["answer"]
        excerpt = answer if len(answer) <= 120 else answer[:117].rstrip() + "…"
        question = f'You mentioned “{excerpt}”. {question}'
    return {"transcript": turns, "question": question, "generation": generation}
