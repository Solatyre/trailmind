"""Three demo transcripts. Parsed relative to the anchor (X-TrailMind-Now)."""
from __future__ import annotations

DEMOS = [
    {
        "key": "peak-district",
        "title": "Peak District Panic",
        "transcript": (
            "I'm panicking, there is too much to do before the Peak District trip and I'm so behind! "
            "I have a call with Sarah at 2pm about the route. "
            "Dentist appointment at 2pm too, I can't cope. "
            "Email my landlord about the deposit. Text Maya about the tent. "
            "Message about the campsite booking. "
            "Finish the trail report by Friday. "
            "Actually the trail report is due Thursday, urgent ASAP! "
            "Pack the boots and charge the GPS."
        ),
    },
    {
        "key": "thesis-sprint",
        "title": "Thesis Sprint",
        "transcript": (
            "Thesis sprint week. I need to write the literature review chapter. "
            "Then fix the references. Email my supervisor Dr Patel about the draft. "
            "Research methods seminar at 10am Tuesday. "
            "Supervisor meeting with Dr Patel at 10am Tuesday too, I double booked myself. "
            "Run the survey analysis. Prepare the presentation slides by Friday. "
            "Actually the presentation slides are due Wednesday, urgent! "
            "Text about the lab notes. Submit the ethics form. Buy printer ink."
        ),
    },
    {
        "key": "founder-commute",
        "title": "Founder Commute",
        "transcript": (
            "Okay, commute brain dump. Standup with the team at 10am. "
            "Investor call with Priya at half past ten. "
            "Email the investors the updated deck, it's due tomorrow morning. "
            "Actually the updated deck is due Friday afternoon. "
            "Fix the onboarding bug. Book a train ticket for Thursday. "
            "Reply to Tom about the contract. Text about the invoice before I forget. Quarter to five pick up the dry cleaning."
        ),
    },
]


def get_demos() -> list:
    return [dict(d) for d in DEMOS]
