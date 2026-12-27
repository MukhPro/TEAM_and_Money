from django.contrib import admin

from .models import (
    Game,
    GlobalChatMessage,
    LFGPost,
    Match,
    MatchProof,
    PlayerGameRank,
    PlayerProfile,
    Team,
    TeamMembership,
    TeamMessage,
    TokenTransaction,
    Tournament,
    TournamentRegistration,
)


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "team_size")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(PlayerProfile)
class PlayerProfileAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "nickname",
        "site_rank",
        "token_balance",
        "organizer_plan",
        "organizer_expires_at",
        "updated_at",
    )
    search_fields = ("nickname", "user__username", "telegram_username")
    list_filter = ("site_rank", "organizer_plan", "gender")

    def get_readonly_fields(self, request, obj=None):
        if request.user.is_superuser:
            return ("updated_at",)
        return ("token_balance", "site_rank", "organizer_plan", "organizer_expires_at", "updated_at")


@admin.register(TokenTransaction)
class TokenTransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "profile", "tx_type", "amount", "balance_after", "note", "created_at")
    list_filter = ("tx_type",)
    search_fields = ("profile__nickname", "profile__user__username", "note")

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(PlayerGameRank)
class PlayerGameRankAdmin(admin.ModelAdmin):
    list_display = ("id", "profile", "game", "rank_label", "role")
    list_filter = ("game",)


@admin.register(LFGPost)
class LFGPostAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "author", "game", "post_type", "has_mic", "is_active", "created_at")
    list_filter = ("game", "post_type", "has_mic", "is_active")
    search_fields = ("title", "rank_requirement", "author__username")


class TeamMembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "tag", "game", "captain", "created_at")
    list_filter = ("game",)
    search_fields = ("name", "tag", "captain__username")
    inlines = [TeamMembershipInline]


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ("id", "team", "user", "role", "joined_at")
    list_filter = ("role",)


@admin.register(TeamMessage)
class TeamMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "team", "sender", "content", "is_censored", "created_at")
    list_filter = ("team", "is_censored")
    search_fields = ("content", "sender__username")


@admin.register(GlobalChatMessage)
class GlobalChatMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "sender", "content", "is_censored", "created_at")
    list_filter = ("is_censored",)
    search_fields = ("content", "sender__username")


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "game", "prize_tokens", "status", "max_teams", "starts_at")
    list_filter = ("game", "status")
    search_fields = ("title",)


@admin.register(TournamentRegistration)
class TournamentRegistrationAdmin(admin.ModelAdmin):
    list_display = ("id", "tournament", "team", "status", "created_at")
    list_filter = ("status", "tournament")


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "match_code",
        "tournament",
        "round_number",
        "bracket_slot",
        "team_a",
        "team_b",
        "score_a",
        "score_b",
        "winner",
        "is_disputed",
        "status",
    )
    list_filter = ("tournament", "round_number", "status", "is_disputed")


@admin.register(MatchProof)
class MatchProofAdmin(admin.ModelAdmin):
    list_display = ("id", "match", "team", "submitted_by", "file_hash", "created_at")
    list_filter = ("match__tournament",)
