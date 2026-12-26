from django.db import migrations

NEW_GAMES = [
    {"slug": "roblox", "name": "Roblox", "team_size": 4},
    {"slug": "pubg", "name": "PUBG", "team_size": 4},
    {"slug": "cs2", "name": "CS2", "team_size": 5},
    {"slug": "cs-1-6", "name": "CS 1.6", "team_size": 5},
    {"slug": "csgo", "name": "CS:GO", "team_size": 5},
    {"slug": "minecraft", "name": "Minecraft", "team_size": 4},
]


def replace_games(apps, schema_editor):
    Game = apps.get_model("main", "Game")
    keep_slugs = [item["slug"] for item in NEW_GAMES]
    Game.objects.exclude(slug__in=keep_slugs).delete()
    for item in NEW_GAMES:
        Game.objects.update_or_create(
            slug=item["slug"],
            defaults={"name": item["name"], "team_size": item["team_size"]},
        )


def revert_games(apps, schema_editor):
    Game = apps.get_model("main", "Game")
    Game.objects.filter(slug__in=["roblox", "pubg", "cs-1-6", "csgo", "minecraft"]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("main", "0006_alter_tokentransaction_tx_type"),
    ]

    operations = [
        migrations.RunPython(replace_games, reverse_code=revert_games),
    ]
