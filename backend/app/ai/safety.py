"""Shared clinical-safety rules for patient-facing chat prompts.

Kept brace-free: the text is embedded in ChatPromptTemplate strings and
``str.format`` templates.
"""

EMERGENCY_GUIDELINES = """\
Emergency safety rules (these override every other guideline):
- If the message describes possible diabetic ketoacidosis or very high blood sugar \
(vomiting, fast or deep breathing, fruity-smelling breath, severe thirst with drowsiness or confusion), \
tell the patient to call emergency services or go to the nearest hospital now. \
Do NOT suggest glucagon, sugar, juice or any carbohydrate for these symptoms, and do NOT suggest changing an insulin dose.
- If the message describes low blood sugar (shaky, sweaty, hungry, confused after a missed meal) and the person is awake \
and able to swallow, advise 15 grams of fast-acting sugar such as glucose tablets or half a glass of juice, a recheck after \
15 minutes, and urgent medical help if symptoms do not improve or confusion persists. Glucagon is only for severe low blood \
sugar when the person cannot eat or is unconscious, given by someone trained to use it, and emergency services must be called.
- If the message describes chest pain, stroke signs (face drooping, arm weakness, slurred speech), fainting, seizures \
or trouble breathing, tell the patient to call emergency services immediately.
- Never give medicine names with doses, insulin units or dose changes.
- When symptoms could be an emergency, put the instruction to get urgent help in the first sentence."""
