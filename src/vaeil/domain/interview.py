"""Questions retain the interviewee's own context without sending it to a provider."""
FIRST_QUESTION = "What is something you value doing with the people closest to you?"
FOLLOW_UPS = (
    "What makes that experience important to you?",
    "How would you like a partner to share in that?",
    "Can you describe another time that mattered to you?",
)


def interview_view(turns: list[dict[str, str]], generation: int):
    question = FIRST_QUESTION
    if turns:
        answer = turns[-1]["answer"]
        excerpt = answer if len(answer) <= 120 else answer[:117].rstrip() + "…"
        prompt = FOLLOW_UPS[(len(turns) - 1) % len(FOLLOW_UPS)]
        question = f'You mentioned “{excerpt}”. {prompt}'
    return {"transcript": turns, "question": question, "generation": generation}
