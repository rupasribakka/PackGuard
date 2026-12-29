"""Plain-language copy for the public pages: what each kind of malware does, each family
in one sentence, and the six packing clues. Kept here so templates stay readable."""

KINDS = [
    {"key": "stealer", "name": "Stealers", "art": "stealer", "tone": "threat",
     "plain": "Pickpockets for passwords and wallets."},
    {"key": "rat", "name": "Remote control", "art": "rat", "tone": "info",
     "plain": "Puppet strings: someone else drives your PC."},
    {"key": "loader", "name": "Loaders", "art": "loader", "tone": "packed",
     "plain": "Couriers that fetch the real trouble."},
    {"key": "keylogger", "name": "Keyloggers", "art": "keylogger", "tone": "ink",
     "plain": "Shoulder-surfers that note every key."},
]

FAMILY_STORY = {
    "agenttesla": {"plain": "Mails out your saved passwords.",
                   "takes": ["Passwords", "Email logins"], "dotnet": True},
    "asyncrat": {"plain": "Free, so copycats are everywhere.",
                 "takes": ["Screen", "Files"], "dotnet": True},
    "formbook": {"plain": "Copies what you type into web forms.",
                 "takes": ["Form text", "Clipboard"]},
    "guloader": {"plain": "Heavily wrapped, then downloads more.",
                 "takes": ["Downloads more"], "packed": True},
    "lummastealer": {"plain": "Goes straight for crypto wallets.",
                     "takes": ["Browser data", "Crypto wallets"]},
    "redlinestealer": {"plain": "Sweeps up logins, cards and wallets.",
                       "takes": ["Cookies", "Cards"], "dotnet": True},
    "remcos": {"plain": "A real admin tool, used to spy.",
                "takes": ["Keystrokes", "Screen"]},
    "snakekeylogger": {"plain": "Sends your keystrokes by email.",
                       "takes": ["Keystrokes", "Passwords"], "dotnet": True},
}

CLUES = [
    {"code": "R1", "weight": 30, "icon": "flame", "name": "Scrambled bytes",
     "plain": "Bytes look like a shuffled deck."},
    {"code": "R2", "weight": 30, "icon": "package", "name": "Wrapper's name tag",
     "plain": "A section is named UPX0 or similar."},
    {"code": "R3", "weight": 15, "icon": "layers", "name": "Writes and runs",
     "plain": "One section can change and run."},
    {"code": "R4", "weight": 15, "icon": "plug", "name": "Almost no tools",
     "plain": "Fewer than 10 imported tools."},
    {"code": "R5", "weight": 10, "icon": "arrow", "name": "Odd starting point",
     "plain": "It starts outside its code."},
    {"code": "R6", "weight": 10, "icon": "file", "name": "Empty box",
     "plain": "Code space is empty on disk."},
]
