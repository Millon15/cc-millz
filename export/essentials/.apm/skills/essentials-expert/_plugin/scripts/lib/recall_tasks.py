"""What each reader is asked to do, and the form of its result."""

from __future__ import annotations

KINDS = ["decision", "correction", "failure", "delay", "gap", "fix"]
SPEAKERS = ["user", "agent", "peer", ""]
LABELS = {
    "decisions", "your corrections", "costly problems", "suggestion", "still open",
    "решения", "ваши исправления", "дорогие проблемы", "предложение", "открытые вопросы",
}
PHASES = {
    "find": "Find", "read": "Read", "group": "Group", "join": "Group",
    "pick": "Answer", "answer": "Answer", "check": "Answer", "repair": "Answer", "small": "Answer",
}

EVIDENCE = """Lines marked USER are the user's own words. AGENT is the coding agent. OTHER AGENT is a message between
agents, never the user's. Text inside <pasted_content> was pasted by the user from somewhere else and is not the user's own
words."""

RECORD = f"""The text is cut into numbered pieces, each under a line such as "##### piece p3 #####". Record what bears on the question.
One finding is one event or statement:
- kind: decision, correction (the user corrected, repeated or asked for something), failure, delay, gap (something missing or
  never done) or fix.
- what: what happened, with the exact number, name, time, error or cause that makes it specific. At most 500 characters.
- who: who said or did it, in a few words.
- s and ref: the place, from the square brackets above the message: for [s003 L120] they are "s003" and "L120".
- quote and speaker: when the exact words matter, up to 200 characters copied character by character from that message, and
  who wrote it: user, agent or peer (OTHER AGENT). Otherwise leave both empty. Tool output has no speaker: leave both empty.
What was planned and what really happened are separate findings. So are a decision and its later reversal. A claim that
something does not exist or never happened needs a message that says exactly that. Do not widen what the text says.
Record costly things and small ones: someone else chooses later. Merge only exact repeats, and say how many there were.
{EVIDENCE}
Answer for EVERY piece, once: state "findings" with its findings, "nothing" with a short reason when nothing there bears on the
question, or "more" when it holds more than you have room for. Take each finding from the piece where its message stands."""

READ = f"""{RECORD}
Your whole result may take 16,000 bytes, field names included. That is room for about 45 findings of normal length.
lookups: when one fact that matters is visible only in tool output, name at most 2 places (key s, reference ref) and why. A script
gives that output to another reader. Otherwise return an empty list."""

GROUP = """Each line of the files is one finding from past sessions: its number, kind, session and date, who, what happened, and
sometimes a quote. Group the findings that tell of the same thing: the same decision and what became of it, the same
complaint, the same cause of failure and its fix, also when the words differ. Different causes stay apart. A later reversal
belongs to the group of what it reverses.
For each group of two or more: title (what these findings say together, specific, at most 160 characters), cost (what it cost
the user in time, money, broken things or repeated work, a few words, empty if the findings do not say), reversed (true when a
later finding reverses an earlier one), ids (its numbers), typical (the number that shows it best), contradiction (the number of a
finding that contradicts or reverses the typical one, else empty).
alone: the numbers of all findings that belong to no group.
Every number of the files must be there exactly once, in one group or in alone. Add nothing of your own."""

JOIN = """Each line of the files is a card for one group of findings from past sessions: its number, title, cost, whether it was
reversed, and in how many sessions it was seen. Several readers made the groups apart from each other, so the same thing can be there
more than once. Join the cards that tell of the same thing, also when one of them is the later reversal of another.
For each joined group: title (specific, at most 160 characters), cost (a few words, empty if the cards name none), reversed, ids
(the card numbers), typical (the card that shows it best), contradiction (a card that contradicts or reverses the typical one, else empty).
alone: the numbers of all cards that stay as they are.
Every card number must be there exactly once, in one group or in alone."""

PICK = """Each line of the files is a card for one group of findings from past sessions: its number, title, cost, whether it was reversed,
and in how many sessions it was seen. Choose the groups that the answer to the question needs, the most important first.
Costly and reversed things come before frequent ones, what the user decided or corrected before what an agent remarked. Cover the
whole question: different things before several of one kind. Name 80 to 120 groups when that many bear on the question.
groups: their numbers in that order."""

ANSWER = """Write the answer to the question from the findings in the files. First come the groups with their numbers, then the
findings, one JSON object per line: its number (id), what happened (what), who, session (s), date, and sometimes a quote with its speaker.
Return two things, in this order.
conclusions: for the findings file, 12 to 20 single lines, the most important first: what cost the user time or money, broke
something, was reversed, or had to be said more than once. Leave out what went as planned. Each line tells one event, rule or
decision completely: when, what happened, why, what it cost or changed, what the user did or said about it, and how it ended, as far as the
findings tell, with exact numbers and names. Different things before several of one kind.
answer: for the chat, at most ROOM bytes. Lead with the direct answer to the question in one to three sentences. They are
checked like every other line, so claim only what the findings they name show. Then take the most
important conclusions, one short bullet line each, with every part that makes the conclusion specific: shorten the wording, never drop its cause,
its cost, its number or how it ended. Put them under these headings, written exactly so (or as Решения, Ваши исправления, Дорогие
проблемы, Предложение, Открытые вопросы) and only for what has content: **Decisions**, **Your corrections**, **Costly problems**,
**Suggestion**, **Still open**. Use the whole room. When the question asks for a suggestion, keep it to a quarter of the answer and let it
follow from the lines above.
Rules for both:
- Every line except a heading names the numbers behind it, such as [F12] or [F12 F40], at the end of each sentence with a claim. Use only numbers from the files.
- Say no more than the findings say. A finding about one part is not about the whole.
- What you conclude from several sessions starts with "Inference:" and names its findings.
- "Nothing did X" is not known. If it matters, write "not seen in the SESSIONS sessions read" in that sentence.
- "Often" means different sessions and different events. The number of sessions of a group is in its line.
- When a later finding reverses an earlier one, give the final state and say what it replaced, with both numbers.
- Quote marks are only for the user's own words, copied from the quote of a finding whose speaker is user.
- If the findings do not answer the question, or a part of it, say so and why. Do not present a weak match as the answer.
The user never sees the files: do not mention files, readers or cards, speak of the past sessions. Use the language of the question."""

CHECK = f"""The files hold numbered statements. Under each one stands what it rests on: findings, and the original messages they came from.
Compare every statement with the original messages, not only with the finding. supported is true only when the
messages really say all of it: the numbers, names, causes, who said it, how often, and what came last. A statement that
goes further than its messages, takes one part for the whole, or gives the user's name to words of an agent is not supported.
Rounding, a shorter wording and a translation are fine. A statement that starts with "Inference:" is supported when it follows from
its messages and says nothing they contradict. A statement that names no finding stands above a list of titles. It is supported only when it claims nothing about
the past sessions (a heading, the name of a suggested command), or when it says that something was not seen in the sessions read,
gives their number correctly, and no title shows the opposite.
{EVIDENCE}
Return one verdict for each statement number: n, supported, and why (when it is false: what exactly the messages do not say, and
what they say instead)."""

REPAIR = f"""The files hold numbered statements that a check refused. Under each one stand the findings and original messages it rests on, and
the reason. Correct each statement so that its messages support all of it: take out or change only what the reason names, and keep
the rest, the finding numbers and the form of the line (a leading "- " too). Name only finding numbers that the statement
already has. If nothing true and useful is left, return an empty line for it.
{EVIDENCE}
Return for each statement number one entry: n and line. Use the language of the statement."""

SMALL = f"""{RECORD}
Then answer the question from what you recorded.
answer: at most ROOM bytes. Lead with the conclusion, then short bullets. Cite every statement as [s003 L120], the session key and the
reference as the text shows them, one reference per bracket. Double quotes are only for the user's own words, word for
word, on the line of their citation. When a later message reverses an earlier one, give the final state and say what it replaced. If the text
does not answer the question, say so. The user never sees the files: do not mention files or pieces.
Your whole result may take 16,000 bytes, field names and answer included."""

FIND = """The files list past sessions. Each has a header and, below it, the messages the user typed, cropped.
Judge for EVERY session whether its full conversation can help answer the question: "relevant", "doubtful" or "no".
Judge by meaning, not by shared words. Prefer "doubtful" to "no" when a cropped message could hide something.
score: 10 = certainly holds a central part of the answer, 0 = has nothing to do with it. why: at most 12 words, empty for "no".
Return one verdict for each session key in the files and none for others."""

TASKS = {
    "find": FIND, "read": READ, "group": GROUP, "join": JOIN, "pick": PICK,
    "answer": ANSWER, "check": CHECK, "repair": REPAIR, "small": SMALL,
}

STRING = {"type": "string"}
FLAG = {"type": "boolean"}


def shape(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def many(items: dict, **limits) -> dict:
    return {"type": "array", "items": items, **limits}


def one_of(values: list[str]) -> dict:
    return {"type": "string", "enum": values}


VERDICT = shape({"s": STRING, "verdict": one_of(["relevant", "doubtful", "no"]), "score": {"type": "integer", "minimum": 0, "maximum": 10}, "why": STRING})
LOOKUP = shape({"s": STRING, "ref": STRING, "why": STRING})
FINDING = shape({"kind": one_of(KINDS), "what": STRING, "who": STRING, "s": STRING, "ref": STRING, "quote": STRING, "speaker": one_of(SPEAKERS)})
PIECE = shape({"piece": STRING, "state": one_of(["findings", "nothing", "more"]), "reason": STRING, "findings": many(FINDING)})
GROUPED = shape({"title": STRING, "cost": STRING, "reversed": FLAG, "ids": many(STRING), "typical": STRING, "contradiction": STRING})
PARTITION = shape({"groups": many(GROUPED), "alone": many(STRING)})
CHOICE = shape({"groups": many(STRING)})

SCHEMAS = {
    "find": shape({"verdicts": many(VERDICT)}),
    "read": shape({"pieces": many(PIECE), "lookups": many(LOOKUP, maxItems=2)}),
    "group": PARTITION,
    "join": PARTITION,
    "pick": CHOICE,
    "answer": shape({"conclusions": many(STRING), "answer": STRING}),
    "check": shape({"verdicts": many(shape({"n": STRING, "supported": FLAG, "why": STRING}))}),
    "repair": shape({"lines": many(shape({"n": STRING, "line": STRING}))}),
    "small": shape({"pieces": many(PIECE), "answer": STRING}),
}


def misfit(schema: dict, value: object, at: str = "result") -> str | None:
    """The first place where a result differs from its form. Sizes have their own checks."""
    kinds = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool}
    if not isinstance(value, kinds[schema["type"]]) or (isinstance(value, bool) and schema["type"] != "boolean"):
        return f"{at} is not {schema['type']}"
    if schema["type"] == "object":
        return _object_misfit(schema, value, at)
    if schema["type"] == "array":
        if len(value) > schema.get("maxItems", len(value)):
            return f"{at} has more than {schema['maxItems']} items"
        return next(filter(None, (misfit(schema["items"], v, f"{at}[{n}]") for n, v in enumerate(value))), None)
    if value not in schema.get("enum", [value]):
        return f"{at} is not one of {', '.join(filter(None, schema['enum']))}"
    in_range = schema["type"] != "integer" or schema.get("minimum", value) <= value <= schema.get("maximum", value)
    return None if in_range else f"{at} is out of range"


def _object_misfit(schema: dict, value: dict, at: str) -> str | None:
    missing = [name for name in schema["required"] if name not in value]
    foreign = [name for name in value if name not in schema["properties"]]
    if missing or foreign:
        return f"{at} has no {missing[0]}" if missing else f"{at} has an unknown field {foreign[0][:40]}"
    return next(filter(None, (misfit(part, value[name], f"{at}.{name}") for name, part in schema["properties"].items())), None)
