"""Recognize explicit requests locally. Only fixed destinations reach Windows."""
import os
import re
import subprocess
import webbrowser
from pathlib import Path

APPS = {'calculator': 'calc.exe', 'notepad': 'notepad.exe',
        'file explorer': 'explorer.exe', 'paint': 'mspaint.exe'}
SITES = {'github': 'https://github.com/', 'youtube': 'https://www.youtube.com/',
         'gmail': 'https://mail.google.com/', 'google': 'https://www.google.com/',
         'linkedin': 'https://www.linkedin.com/'}
NAMES = {'youtube': 'YouTube', 'github': 'GitHub', 'gmail': 'Gmail',
         'linkedin': 'LinkedIn', 'google': 'Google'}
ALIASES = {'calc': 'calculator', 'windows calculator': 'calculator',
           'explorer': 'file explorer', 'windows explorer': 'file explorer',
           'you tube': 'youtube', 'git hub': 'github', 'linked in': 'linkedin',
           'g mail': 'gmail', 'ms paint': 'paint'}
for site in SITES:
    ALIASES[site + '.com'] = ALIASES['www.' + site + '.com'] = site

# Anchored grammar. A mention of an app in a complaint is not a launch.
VERB = r'(?:open(?: up)?|launch|start|pull up|bring up|go to)'
PREFIX = re.compile(
    r"^(?:hi|hey|hello|jarvis|yes|yeah|yep|ok(?:ay)?|that'?s it|sure|please|"
    r"just|directly|quickly|also|now|(?:can|could|would|will) (?:you|u)|"
    r"i (?:just )?(?:want|need)(?: you)? to|can you solve it or) +")
SUFFIX = re.compile(r" +(?:please|for me|now|quickly|right now|jarvis|directly|fast(?:ly)?)$")
EDGE = r'(?:(?:microsoft|ms) )?edge(?: browser)?'
TAB = rf'(?:a |the )?(?:new|next|another)(?: {EDGE})? tab'
LOCATION = re.compile(rf' (?:in|on|using|with) (?:{TAB}|(?:the )?{EDGE})$')
BLOCKED = re.compile(r"\b(?:do not|don'?t|never|not|cancel|stop|avoid|instead of|ignore|unless|if)\b")
UNSAFE = re.compile(r'[&|;$<>\x60"{}\\/\r\n]')

def normalize(text):
    text = text.lower().replace('’', "'")
    return ' '.join(re.sub(r'[,!?:]+|\.(?=\s|$)', ' ', text).split())

def strip_polite(text):
    while True:
        trimmed = SUFFIX.sub('', PREFIX.sub('', text))
        if trimmed == text:
            return trimmed
        text = trimmed

def parse_one(text, implicit=False):
    text = strip_polite(text)
    match = re.match(VERB + r' +', text)
    if match:
        text = text[match.end():]
    elif not implicit:
        return None
    text = re.sub(r'^(?:a|an|the|my) +', '', text)
    text = re.sub(r' +(?:app|application)$', '', text)
    name = ALIASES.get(text, text)
    if name in APPS:
        return 'app', name
    # Accept "in a new tab in Edge" and "in Edge in a new tab".
    text = re.sub(r' (?:in|on) edge microsoft edge browser$', ' in edge', text)
    edge = False
    for _ in range(2):
        loc = LOCATION.search(text)
        if not loc:
            break
        edge |= 'edge' in loc.group()
        text = text[:loc.start()]
    name = ALIASES.get(text, text)
    if name in SITES:
        return ('edge' if edge or name == 'youtube' else 'url'), SITES[name]
    return None

def launch_intent(message):
    if len(message) > 600 or UNSAFE.search(message):
        return None
    text = normalize(message)
    if BLOCKED.search(text):
        return None
    # Discard only harmless context surrounding a fresh explicit request.
    text = re.sub(r"^(?:you didn'?t open anything|i think you got (?:an )?error) +", '', text)
    text = re.sub(r' i am already in(?: it)?$', '', text)
    text = re.sub(r'^can you solve it or ', '', text)
    text = strip_polite(text)
    parts = re.split(r' +and(?: then)? +| +then +| +(?=(?:can|could|would|will) (?:you|u) (?:please )?' + VERB + r' )', text)
    actions = []
    for i, part in enumerate(parts):
        action = parse_one(part, implicit=i > 0)
        if not action:
            return None
        if action not in actions:
            actions.append(action)
    if len(actions) == 1:
        return actions[0]
    if len(actions) == 2:
        return 'batch', tuple(actions)
    return None

def action_question(message):
    """Intercept unhandled launch requests before they reach chat."""
    text = normalize(message)
    if re.match(r'^(?:how (?:do i|can i|to)|explain|what is|write|show me how) ', text):
        return False
    return bool(re.search(r'\b(?:open|launch|pull up|bring up|go to)\b', text)
                or re.match(r'^start\b', strip_polite(text)))

def describe(action):
    kind, value = action
    if kind == 'app':
        return value.title()
    for name, url in SITES.items():
        if url == value:
            return NAMES[name] + (' in Microsoft Edge' if kind == 'edge' else '')
    return 'a Google search'

def launch(action):
    """Ask the OS to launch the target. A handoff does not verify window visibility."""
    kind, value = action
    if kind == 'app' and value in APPS:
        base = Path(os.environ.get('SystemRoot', r'C:\Windows'))
        folder = base if value == 'file explorer' else base / 'System32'
        subprocess.Popen([str(folder / APPS[value])], shell=False)
    elif kind == 'edge' and value in SITES.values():
        os.startfile('microsoft-edge:' + value)
    elif kind == 'url' and (value in SITES.values() or value.startswith('https://www.google.com/search?q=')):
        if not webbrowser.open_new_tab(value):
            raise OSError('No default browser')
    else:
        raise ValueError('Unsupported destination')

def run_actions(actions):
    results = []
    for action in actions:
        name = describe(action)
        try:
            launch(action)
        except (OSError, ValueError, AttributeError, webbrowser.Error) as exc:
            code = getattr(exc, 'winerror', None)
            detail = f' (Windows error {code})' if code else ''
            results.append(f'Could not launch {name}{detail}.')
        else:
            results.append(f'Sent Windows a request to open {name}.')
    return ' '.join(results)
