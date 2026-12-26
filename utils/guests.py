"""Guests named in a title, for music and videos alike: artists are named among the artists, never in the title."""
import re
import unicodedata

_GUEST_WORDS = (r"f(?:ea)?t(?:\.|uring)?|with|w/|starring|guest(?: vocals:?)?|vocals?(?::| by)|prod(?:\.|uced by)|"
                r"(?:remix|edit|mix) by|vs\.?|x|×|pres(?:en)?t(?:s|a|e)?|collab(?:oration)?|con|junto a|y|"
                r"col(?:\.|aboraci[oó]n)?|invitado|voz(?: de)?|producido por|remix de|mit|avec|et")
_GUESTS = re.compile(r"(?:\s*[\(\[\{]\s*(?:" + _GUEST_WORDS + r")\s+([^)\}\]]+?)\s*[\)\]\}])"
                     r"|(?:\s+[-\u2013]\s+\s*(?:" + _GUEST_WORDS + r")\s+(.*))"
                     r"|(?:\s+f(?:ea)?t(?:\.|uring)?\s+(.*))", re.IGNORECASE)


def _plain(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.strip().lower()) if not unicodedata.combining(c))


# "feat." says for sure that a name follows; "con" or "with" may be part of the title, so their names are only
# removed when they are already credited.
_SURE = re.compile(r'[\s\(\[\{\-\u2013]*f(?:ea)?t(?:\.|uring)?\s', re.IGNORECASE)


def split_guests(title, artists):
    """('Song', ['B']) for 'Song (feat. B)': artists are named among the artists, never in the title.
    B is not repeated when already credited."""
    known = [_plain(a) for a in artists]
    found = []

    def credited(name):
        return name in known or any(re.search(rf'\b{re.escape(name)}\b', k) for k in known)

    def drop(match):
        guests = next((g for g in match.groups() if g), '')
        if credited(_plain(guests)):  # 'Tyler, The Creator' is one name
            return ''
        # '6 Ft. 7 Ft.' is a title, not a guest
        sure = _SURE.match(match[0]) and not title[:match.start()].rstrip()[-1:].isdigit()
        parts = [p.strip() for p in re.split(r'\s*(?:,|&|\+| and | y | et | und | con | with )\s*', guests, flags=re.IGNORECASE)]
        new = [p for p in parts if p and not credited(_plain(p))]
        if sure:
            found.extend(new)
            return ''
        if not new:
            return ''
        return match[0] if len(new) == len(parts) else match[0].replace(guests, ', '.join(new))

    return _GUESTS.sub(drop, title).strip(), found
