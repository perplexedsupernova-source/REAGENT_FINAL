import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

class Command(BaseCommand):
    help = "Create the initial ReAgent Website Admin from environment variables."

    def handle(self, *args, **options):
        User = get_user_model()
        username = os.environ.get("BOOTSTRAP_ADMIN_USERNAME")
        email = os.environ.get("BOOTSTRAP_ADMIN_EMAIL")
        password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD")
        if not all([username, email, password]):
            raise CommandError("Set BOOTSTRAP_ADMIN_USERNAME, BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD.")
        user, created = User.objects.get_or_create(username=username, defaults={"email": email, "is_staff": True, "is_superuser": True, "is_active": True})
        if created:
            user.set_password(password)
        else:
            user.email = email
            user.is_staff = True
            user.is_superuser = True
            user.is_active = True
            user.institution = None
            user.department = None
            user.set_password(password)
        user.role = User.Role.WEBSITE_ADMIN
        user.approval_status = User.Approval.APPROVED
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Website Admin '{username}' is ready."))
