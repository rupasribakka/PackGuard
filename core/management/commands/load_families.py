from django.core.management.base import BaseCommand

from core.models import MalwareFamily

FAMILIES = [
    ("AgentTesla", "stealer", ".NET information stealer and keylogger sold as a service. Takes saved browser and mail passwords and sends them out over SMTP, FTP or Telegram."),
    ("Formbook", "stealer", "Form-grabbing information stealer sold as a service. Captures what users type into web forms, plus clipboard and screenshots."),
    ("RedLineStealer", "stealer", ".NET information stealer that collects browser credentials, cookies, card data and cryptocurrency wallets."),
    ("Remcos", "rat", "Commercial remote-administration tool widely abused as a remote access trojan: keylogging, screen capture and full remote control."),
    ("AsyncRAT", "rat", "Open-source .NET remote access trojan. Many forks exist, so builds share structure while their payloads differ."),
    ("LummaStealer", "stealer", "Information stealer sold as a service, focused on browser data and cryptocurrency wallets."),
    ("SnakeKeylogger", "keylogger", ".NET keylogger and credential stealer that exfiltrates by email, FTP or Telegram."),
    ("GuLoader", "loader", "Heavily obfuscated downloader that decrypts shellcode at run time and then fetches another payload. Often looks packed to static tools."),
]


class Command(BaseCommand):
    help = "Create or update the malware families the model is trained on. Pass names to load only those."

    def add_arguments(self, parser):
        parser.add_argument("names", nargs="*")

    def handle(self, *args, names=None, **opts):
        wanted = set(names or [])
        n = 0
        for name, cat, desc in FAMILIES:
            if wanted and name not in wanted:
                continue
            MalwareFamily.objects.update_or_create(name=name, defaults={"category": cat, "description": desc})
            n += 1
        for name in wanted - {f[0] for f in FAMILIES}:
            MalwareFamily.objects.get_or_create(name=name)
            n += 1
        self.stdout.write(self.style.SUCCESS(f"{n} families loaded."))
