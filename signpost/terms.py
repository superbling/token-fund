"""What a project asks of donors, where its owner says so: in .github/token-fund.yml, a few lines of `word: value`, none of them required.

  welcome: yes        no: nobody is sent here
  at once: 2          how many donated changes may be open at the same time, 1 to 10
  model: flagship     flagship, middle or any. Donors state their model themselves; nobody can check it
  donor: yellow       start, yellow, red or blue: the mark the donor's certificate must show at least. This is checked on GitHub
"""
import re

MARKS = ("start", "yellow", "red", "blue")
MODELS = ("any", "middle", "flagship")
FLAGSHIP = re.compile(r"(?i)^(?:gpt-6\.[2-9]-astra|claude-(?:opus-5-[5-9]|fable-5-\d)|gemini-4-(?:carbon|neon))(?:$|[-:@\[])")
MIDDLE = re.compile(r"(?i)^(?:gpt-6(?:\.\d)?-(?:astra|sol|terra)|claude-(?:opus|sonnet)-[45]-\d)(?:$|[-:@\[])")


def read(text):
    """None without a file. A value nobody can make sense of counts as the strictest: better no gift than an unwelcome one."""
    if text is None:
        return None
    said = {}
    for line in text.splitlines():
        found = re.match(r"^\s*([A-Za-z][A-Za-z _-]*?)\s*:\s*(.*?)\s*(?:#.*)?$", line)
        if found:
            said[re.sub(r"[ _-]+", " ", found[1].lower())] = found[2].strip("\"'").lower()
    number = said.get("at once", "")
    return {"welcome": said.get("welcome", "yes") in ("yes", "true", "on"),
            "at_once": min(10, max(1, int(number))) if number.isdigit() else 1 if number else None,
            "model": said.get("model", "any") if said.get("model", "any") in MODELS else MODELS[-1],
            "donor": said.get("donor", "start") if said.get("donor", "start") in MARKS else MARKS[-1]}


def tier(model):
    return "flagship" if FLAGSHIP.match(model or "") else "middle" if MIDDLE.match(model or "") else "any"


def unmet(terms, model, mark):
    """Why this donor is not one the project asks for, or None."""
    if not terms:
        return None
    if MODELS.index(tier(model)) < MODELS.index(terms["model"]):
        return f"it asks for a {terms['model']} model" + ("" if model else "; say yours with --model")
    if MARKS.index(mark or "start") < MARKS.index(terms["donor"]):
        return f"it asks for a donor with the {terms['donor']} mark or higher"
    return None
