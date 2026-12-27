import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Game(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    team_size = models.PositiveSmallIntegerField(default=5)

    def __str__(self):
        return self.name


class PlayerProfile(models.Model):
    class Gender(models.TextChoices):
        MALE = "male", "Male"
        FEMALE = "female", "Female"

    class OrganizerPlan(models.TextChoices):
        DAILY = "daily", "1 Kunlik (Oddiy)"
        MONTHLY = "monthly", "1 Oylik"
        YEARLY = "yearly", "1 Yillik"
        LIFETIME = "lifetime", "Bir umrlik"

    class SiteRank(models.TextChoices):
        ASKAR = "askar", "Askar"
        QOMONDON = "qomondon", "Qo'mondon"
        GENERAL = "general", "General"
        IMPERATOR = "imperator", "IMPERATOR"

    SITE_RANK_LEVELS = {
        "": 0,
        SiteRank.ASKAR: 1,
        SiteRank.QOMONDON: 2,
        SiteRank.GENERAL: 3,
        SiteRank.IMPERATOR: 4,
    }

    ORGANIZER_PLANS = {
        OrganizerPlan.DAILY: {
            "label": "Oddiy — 1 Kunlik",
            "days": 1,
            "price": 5_000,
            "rank": SiteRank.ASKAR,
            "rank_label": "Askar",
        },
        OrganizerPlan.MONTHLY: {
            "label": "1 Oylik",
            "days": 30,
            "price": 25_000,
            "rank": SiteRank.QOMONDON,
            "rank_label": "Qo'mondon",
        },
        OrganizerPlan.YEARLY: {
            "label": "1 Yillik",
            "days": 365,
            "price": 1_000_000,
            "rank": SiteRank.GENERAL,
            "rank_label": "General",
        },
        OrganizerPlan.LIFETIME: {
            "label": "Bir umrlik",
            "days": None,
            "price": 7_000_000,
            "rank": SiteRank.IMPERATOR,
            "rank_label": "IMPERATOR",
        },
    }

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="player_profile",
    )
    nickname = models.CharField(max_length=40, unique=True)
    gender = models.CharField(
        max_length=10,
        choices=Gender.choices,
        blank=True,
        default="",
    )
    telegram_username = models.CharField(max_length=64, blank=True)
    bio = models.TextField(max_length=300, blank=True)
    token_balance = models.PositiveBigIntegerField(default=0)
    organizer_plan = models.CharField(
        max_length=20,
        choices=OrganizerPlan.choices,
        blank=True,
        default="",
    )
    organizer_expires_at = models.DateTimeField(null=True, blank=True)
    site_rank = models.CharField(
        max_length=20,
        choices=SiteRank.choices,
        blank=True,
        default="",
    )
    updated_at = models.DateTimeField(auto_now=True)

    def has_active_organizer_pass(self) -> bool:
        if self.organizer_plan == self.OrganizerPlan.LIFETIME:
            return True
        if self.organizer_plan in (
            self.OrganizerPlan.DAILY,
            self.OrganizerPlan.MONTHLY,
            self.OrganizerPlan.YEARLY,
        ):
            return bool(self.organizer_expires_at and self.organizer_expires_at > timezone.now())
        return False

    def upgrade_site_rank_for_plan(self, plan_key: str):
        new_rank = self.ORGANIZER_PLANS[plan_key]["rank"]
        if self.SITE_RANK_LEVELS.get(new_rank, 0) > self.SITE_RANK_LEVELS.get(self.site_rank, 0):
            self.site_rank = new_rank

    def __str__(self):
        return self.nickname


class TokenTransaction(models.Model):
    class TxType(models.TextChoices):
        ADMIN_GRANT = "admin_grant", "Admin bergan token"
        ADMIN_DEDUCT = "admin_deduct", "Admin yechib olgan token"
        PASS_PURCHASE = "pass_purchase", "Turnir ruxsatnomasi xaridi"
        TOURNAMENT_PRIZE = "tournament_prize", "Turnir sovrini"

    profile = models.ForeignKey(
        PlayerProfile, on_delete=models.CASCADE, related_name="token_transactions"
    )
    tx_type = models.CharField(max_length=24, choices=TxType.choices)
    amount = models.BigIntegerField()
    balance_after = models.PositiveBigIntegerField()
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.profile.nickname}: {self.amount:+} ({self.tx_type})"


class PlayerGameRank(models.Model):
    profile = models.ForeignKey(
        PlayerProfile, on_delete=models.CASCADE, related_name="ranks"
    )
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    rank_label = models.CharField(max_length=40)
    role = models.CharField(max_length=40, blank=True)

    class Meta:
        unique_together = ("profile", "game")


class LFGPost(models.Model):
    class PostType(models.TextChoices):
        NEED_PLAYERS = "need_players", "O'yinchi kerak"
        NEED_TEAM = "need_team", "Jamoa qidiryapman"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lfg_posts"
    )
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="lfg_posts")
    post_type = models.CharField(max_length=20, choices=PostType.choices)
    title = models.CharField(max_length=120)
    rank_requirement = models.CharField(max_length=40, blank=True)
    has_mic = models.BooleanField(default=True)
    play_time = models.CharField(max_length=80)
    slots_needed = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Team(models.Model):
    name = models.CharField(max_length=80)
    tag = models.CharField(max_length=10, blank=True)
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="teams")
    captain = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="captained_teams"
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="TeamMembership", related_name="teams"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("name", "game")


class TeamMembership(models.Model):
    class Role(models.TextChoices):
        CAPTAIN = "captain", "Kapitan"
        PLAYER = "player", "O'yinchi"
        SUB = "sub", "Zaxira"

    team = models.ForeignKey(Team, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.PLAYER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("team", "user")


class TeamMessage(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_messages"
    )
    content = models.TextField(max_length=1000)
    is_censored = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.team.name} - {self.sender.username}: {self.content[:30]}"


class Tournament(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Qoralama"
        REGISTRATION = "registration", "Ro'yxatdan o'tish"
        ONGOING = "ongoing", "Davom etmoqda"
        FINISHED = "finished", "Yakunlangan"

    title = models.CharField(max_length=140)
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="tournaments")
    rules = models.TextField(blank=True)
    prize_info = models.CharField(max_length=160, blank=True)
    prize_tokens = models.PositiveBigIntegerField(default=1_000_000)
    max_teams = models.PositiveSmallIntegerField(default=8)
    starts_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    start_code = models.CharField(max_length=24, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)


class TournamentRegistration(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Kutilmoqda"
        APPROVED = "approved", "Tasdiqlangan"
        REJECTED = "rejected", "Rad etilgan"

    tournament = models.ForeignKey(
        Tournament, on_delete=models.CASCADE, related_name="registrations"
    )
    team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="registrations"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("tournament", "team")


class Match(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Rejalashtirilgan"
        LIVE = "live", "Jonli"
        FINISHED = "finished", "Yakunlangan"

    tournament = models.ForeignKey(
        Tournament, on_delete=models.CASCADE, related_name="matches"
    )
    round_number = models.PositiveSmallIntegerField()
    bracket_slot = models.PositiveSmallIntegerField()
    team_a = models.ForeignKey(
        Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="matches_as_a"
    )
    team_b = models.ForeignKey(
        Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="matches_as_b"
    )
    score_a = models.PositiveSmallIntegerField(default=0)
    score_b = models.PositiveSmallIntegerField(default=0)
    winner = models.ForeignKey(
        Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="won_matches"
    )
    next_match = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="previous_matches"
    )
    match_code = models.CharField(max_length=20, blank=True, default="")
    is_disputed = models.BooleanField(default=False)
    dispute_reason = models.CharField(max_length=240, blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED)
    scheduled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("tournament", "round_number", "bracket_slot")
        ordering = ["round_number", "bracket_slot"]

    def save(self, *args, **kwargs):
        if not self.match_code:
            self.match_code = f"SQGG-{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)


class MatchProof(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="proofs")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="match_proofs")
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    screenshot = models.ImageField(upload_to="match_proofs/", blank=True, null=True)
    file_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    note = models.CharField(max_length=240, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class GlobalChatMessage(models.Model):
    MAX_MESSAGES = 50

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="global_chat_messages",
    )
    content = models.TextField(max_length=1000)
    is_censored = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.sender.username}: {self.content[:30]}"


        