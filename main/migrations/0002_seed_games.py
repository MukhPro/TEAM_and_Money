from django.db import migrations

SEED_GAMES = [
    {"slug": "cs2", "name": "Counter-Strike 2", "team_size": 5},
    {"slug": "pubg-mobile", "name": "PUBG Mobile", "team_size": 4},
    {"slug": "fifa", "name": "EA Sports FC / FIFA", "team_size": 1},
    {"slug": "dota-2", "name": "Dota 2", "team_size": 5},
    {"slug": "valorant", "name": "Valorant", "team_size": 5},
]


def seed_games(apps, schema_editor):
    Game = apps.get_model("main", "Game")
    for item in SEED_GAMES:
        Game.objects.get_or_create(
            slug=item["slug"],
            defaults={"name": item["name"], "team_size": item["team_size"]},
        )


def unseed_games(apps, schema_editor):
    Game = apps.get_model("main", "Game")
    Game.objects.filter(slug__in=[item["slug"] for item in SEED_GAMES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("main", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_games, reverse_code=unseed_games),
    ]
