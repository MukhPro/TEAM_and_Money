from django.core.management.base import BaseCommand

from main.models import Game

SEED_GAMES = [
    {"slug": "roblox", "name": "Roblox", "team_size": 4},
    {"slug": "pubg", "name": "PUBG", "team_size": 4},
    {"slug": "cs2", "name": "CS2", "team_size": 5},
    {"slug": "cs-1-6", "name": "CS 1.6", "team_size": 5},
    {"slug": "csgo", "name": "CS:GO", "team_size": 5},
    {"slug": "minecraft", "name": "Minecraft", "team_size": 4},
]


class Command(BaseCommand):
    help = "Replace games with Roblox, PUBG, CS2, CS 1.6, CS:GO, Minecraft."

    def handle(self, *args, **options):
        keep_slugs = [item["slug"] for item in SEED_GAMES]
        deleted_count, _ = Game.objects.exclude(slug__in=keep_slugs).delete()

        created_count = 0
        for item in SEED_GAMES:
            _, created = Game.objects.update_or_create(
                slug=item["slug"],
                defaults={"name": item["name"], "team_size": item["team_size"]},
            )
            if created:
                created_count += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Updated games list ({created_count} created, {deleted_count} old removed)."
            )
        )
