"""Create the two demo accounts used in reviews. Passwords come from the command line, never from code."""
from django.core.management.base import BaseCommand

from accounts.models import User


class Command(BaseCommand):
    help = "Create (or reset) demo admin and analyst accounts."

    def add_arguments(self, parser):
        parser.add_argument("--admin-email", default="admin@packguard.local")
        parser.add_argument("--analyst-email", default="analyst@packguard.local")
        parser.add_argument("--password", required=True, help="password for both demo accounts")

    def handle(self, *args, admin_email, analyst_email, password, **opts):
        for email, name, admin in ((admin_email, "Project Admin", True), (analyst_email, "Demo Analyst", False)):
            u, created = User.objects.get_or_create(email=email, defaults={"username": email, "full_name": name})
            u.full_name, u.is_active = u.full_name or name, True
            u.role = User.Role.ADMIN if admin else User.Role.ANALYST
            u.is_staff = u.is_superuser = admin
            u.set_password(password)
            u.save()
            self.stdout.write(f"{'Created' if created else 'Updated'} {email} ({u.get_role_display()})")
