from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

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
from .profanity import mask_profanity

User = get_user_model()


class GameSerializer(serializers.ModelSerializer):
    class Meta:
        model = Game
        fields = ["id", "slug", "name", "team_size"]


class PlayerGameRankSerializer(serializers.ModelSerializer):
    game_name = serializers.CharField(source="game.name", read_only=True)

    class Meta:
        model = PlayerGameRank
        fields = ["id", "game", "game_name", "rank_label", "role"]


class PlayerProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    ranks = PlayerGameRankSerializer(many=True, read_only=True)
    has_active_organizer_pass = serializers.SerializerMethodField()
    site_rank_label = serializers.CharField(source="get_site_rank_display", read_only=True)

    class Meta:
        model = PlayerProfile
        fields = [
            "id",
            "username",
            "nickname",
            "gender",
            "telegram_username",
            "bio",
            "token_balance",
            "organizer_plan",
            "organizer_expires_at",
            "has_active_organizer_pass",
            "site_rank",
            "site_rank_label",
            "ranks",
            "updated_at",
        ]
        read_only_fields = [
            "token_balance",
            "organizer_plan",
            "organizer_expires_at",
            "has_active_organizer_pass",
            "site_rank",
            "site_rank_label",
            "updated_at",
        ]

    def get_has_active_organizer_pass(self, obj):
        return obj.has_active_organizer_pass()


class TokenTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TokenTransaction
        fields = [
            "id",
            "tx_type",
            "amount",
            "balance_after",
            "note",
            "created_at",
        ]


class TokenGrantSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=False)
    username = serializers.CharField(required=False, allow_blank=True, default="")
    amount = serializers.IntegerField(min_value=1, max_value=1_000_000_000)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class BuyOrganizerPassSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=PlayerProfile.OrganizerPlan.choices)


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    nickname = serializers.CharField(max_length=40, required=False, allow_blank=True)
    gender = serializers.ChoiceField(
        choices=PlayerProfile.Gender.choices,
        required=False,
        allow_blank=True,
        default="",
    )
    telegram_username = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    bio = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")

    def validate_username(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Username bo'sh bo'lishi mumkin emas.")
        if User.objects.filter(username__iexact=cleaned).exists():
            raise serializers.ValidationError("Bu username allaqachon band.")
        return cleaned

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        nickname = (attrs.get("nickname") or attrs["username"]).strip()
        if not nickname:
            raise serializers.ValidationError({"nickname": "Nickname bo'sh bo'lishi mumkin emas."})
        if len(nickname) > 40:
            raise serializers.ValidationError({"nickname": "Nickname 40 belgidan oshmasligi kerak."})
        if PlayerProfile.objects.filter(nickname=nickname).exists():
            raise serializers.ValidationError({"nickname": "Bu nickname allaqachon band."})
        attrs["nickname"] = nickname
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        nickname = validated_data.pop("nickname")
        gender = validated_data.pop("gender", "")
        telegram_username = validated_data.pop("telegram_username", "")
        bio = validated_data.pop("bio", "")
        password = validated_data.pop("password")

        user = User.objects.create_user(password=password, **validated_data)
        PlayerProfile.objects.create(
            user=user,
            nickname=nickname,
            gender=gender,
            telegram_username=telegram_username,
            bio=bio,
        )
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            username=attrs.get("username"),
            password=attrs.get("password"),
        )
        if not user:
            raise serializers.ValidationError("Username yoki parol noto'g'ri.")
        if not user.is_active:
            raise serializers.ValidationError("Foydalanuvchi akkaunti faol emas.")
        attrs["user"] = user
        return attrs


class UserAccountSerializer(serializers.ModelSerializer):
    profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "is_staff",
            "is_superuser",
            "date_joined",
            "profile",
        ]
        read_only_fields = ["id", "is_staff", "is_superuser", "date_joined", "profile"]

    def validate_username(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Username bo'sh bo'lishi mumkin emas.")
        qs = User.objects.filter(username__iexact=cleaned)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Bu username allaqachon band.")
        return cleaned

    def get_profile(self, obj):
        try:
            profile = obj.player_profile
        except PlayerProfile.DoesNotExist:
            return None
        return PlayerProfileSerializer(profile).data


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Joriy parol noto'g'ri.")
        return value

    def validate_new_password(self, value):
        validate_password(value, user=self.context["request"].user)
        return value


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(required=False, write_only=True, style={"input_type": "password"})

    def validate_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Parol noto'g'ri.")
        return value


class LFGPostSerializer(serializers.ModelSerializer):
    author_nickname = serializers.SerializerMethodField()
    author_telegram = serializers.SerializerMethodField()
    author_site_rank = serializers.SerializerMethodField()
    game_name = serializers.CharField(source="game.name", read_only=True)

    class Meta:
        model = LFGPost
        fields = [
            "id",
            "author",
            "author_nickname",
            "author_telegram",
            "author_site_rank",
            "game",
            "game_name",
            "post_type",
            "title",
            "rank_requirement",
            "has_mic",
            "play_time",
            "slots_needed",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["author", "created_at"]

    def get_author_nickname(self, obj):
        try:
            return obj.author.player_profile.nickname
        except PlayerProfile.DoesNotExist:
            return obj.author.username

    def get_author_telegram(self, obj):
        try:
            return obj.author.player_profile.telegram_username
        except PlayerProfile.DoesNotExist:
            return ""

    def get_author_site_rank(self, obj):
        try:
            return obj.author.player_profile.get_site_rank_display() or ""
        except PlayerProfile.DoesNotExist:
            return ""


class TeamMembershipSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = TeamMembership
        fields = ["id", "user", "username", "role", "joined_at"]
        read_only_fields = ["joined_at"]


class TeamSerializer(serializers.ModelSerializer):
    captain_username = serializers.CharField(source="captain.username", read_only=True)
    game_name = serializers.CharField(source="game.name", read_only=True)
    memberships = TeamMembershipSerializer(
        source="teammembership_set", many=True, read_only=True
    )

    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "tag",
            "game",
            "game_name",
            "captain",
            "captain_username",
            "memberships",
            "created_at",
        ]
        read_only_fields = ["captain", "created_at"]


class TeamMemberActionSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=False)
    username = serializers.CharField(required=False, allow_blank=False)
    role = serializers.ChoiceField(
        choices=TeamMembership.Role.choices,
        default=TeamMembership.Role.PLAYER,
        required=False,
    )

    def validate(self, attrs):
        if not attrs.get("user_id") and not attrs.get("username"):
            raise serializers.ValidationError("user_id yoki username kiritilishi shart.")
        return attrs


class TeamMessageSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(source="sender.username", read_only=True)
    sender_nickname = serializers.SerializerMethodField()
    was_censored = serializers.SerializerMethodField()

    class Meta:
        model = TeamMessage
        fields = [
            "id",
            "team",
            "sender",
            "sender_username",
            "sender_nickname",
            "content",
            "is_censored",
            "was_censored",
            "created_at",
        ]
        read_only_fields = ["team", "sender", "is_censored", "created_at"]

    def get_sender_nickname(self, obj):
        try:
            return obj.sender.player_profile.nickname
        except PlayerProfile.DoesNotExist:
            return obj.sender.username

    def get_was_censored(self, obj):
        return bool(obj.is_censored)

    def validate_content(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Xabar matni bo'sh bo'lishi mumkin emas.")
        masked, was_masked = mask_profanity(cleaned)
        self._was_masked = was_masked
        return masked

    def create(self, validated_data):
        validated_data["is_censored"] = getattr(self, "_was_masked", False)
        return super().create(validated_data)


class GlobalChatMessageSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(source="sender.username", read_only=True)
    sender_nickname = serializers.SerializerMethodField()
    sender_site_rank = serializers.SerializerMethodField()
    sender_site_rank_label = serializers.SerializerMethodField()
    sender_is_staff = serializers.BooleanField(source="sender.is_staff", read_only=True)
    sender_is_superuser = serializers.BooleanField(source="sender.is_superuser", read_only=True)
    was_censored = serializers.SerializerMethodField()

    class Meta:
        model = GlobalChatMessage
        fields = [
            "id",
            "sender",
            "sender_username",
            "sender_nickname",
            "sender_site_rank",
            "sender_site_rank_label",
            "sender_is_staff",
            "sender_is_superuser",
            "content",
            "is_censored",
            "was_censored",
            "created_at",
        ]
        read_only_fields = ["sender", "is_censored", "created_at"]

    def get_sender_nickname(self, obj):
        try:
            return obj.sender.player_profile.nickname
        except PlayerProfile.DoesNotExist:
            return obj.sender.username

    def get_sender_site_rank(self, obj):
        try:
            return obj.sender.player_profile.site_rank or ""
        except PlayerProfile.DoesNotExist:
            return ""

    def get_sender_site_rank_label(self, obj):
        try:
            return obj.sender.player_profile.get_site_rank_display() or ""
        except PlayerProfile.DoesNotExist:
            return ""

    def get_was_censored(self, obj):
        return bool(obj.is_censored)

    def validate_content(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Xabar matni bo'sh bo'lishi mumkin emas.")
        masked, was_masked = mask_profanity(cleaned)
        self._was_masked = was_masked
        return masked

    @transaction.atomic
    def create(self, validated_data):
        validated_data["is_censored"] = getattr(self, "_was_masked", False)
        msg = super().create(validated_data)
        keep_ids = list(
            GlobalChatMessage.objects.order_by("-id").values_list("id", flat=True)[
                : GlobalChatMessage.MAX_MESSAGES
            ]
        )
        GlobalChatMessage.objects.exclude(id__in=keep_ids).delete()
        return msg


class MatchProofSerializer(serializers.ModelSerializer):
    team_name = serializers.CharField(source="team.name", read_only=True)
    submitted_by_username = serializers.CharField(source="submitted_by.username", read_only=True)

    class Meta:
        model = MatchProof
        fields = [
            "id",
            "match",
            "team",
            "team_name",
            "submitted_by",
            "submitted_by_username",
            "screenshot",
            "file_hash",
            "note",
            "created_at",
        ]
        read_only_fields = ["match", "submitted_by", "file_hash", "created_at"]


class MatchSerializer(serializers.ModelSerializer):
    team_a_name = serializers.CharField(source="team_a.name", read_only=True, default=None)
    team_b_name = serializers.CharField(source="team_b.name", read_only=True, default=None)
    winner_name = serializers.CharField(source="winner.name", read_only=True, default=None)
    proofs = MatchProofSerializer(many=True, read_only=True)

    class Meta:
        model = Match
        fields = [
            "id",
            "tournament",
            "round_number",
            "bracket_slot",
            "match_code",
            "team_a",
            "team_a_name",
            "team_b",
            "team_b_name",
            "score_a",
            "score_b",
            "winner",
            "winner_name",
            "next_match",
            "is_disputed",
            "dispute_reason",
            "proofs",
            "status",
            "scheduled_at",
        ]


class MatchResultSerializer(serializers.Serializer):
    score_a = serializers.IntegerField(min_value=0)
    score_b = serializers.IntegerField(min_value=0)
    winner_id = serializers.IntegerField()


class TournamentRegistrationSerializer(serializers.ModelSerializer):
    team_name = serializers.CharField(source="team.name", read_only=True)

    class Meta:
        model = TournamentRegistration
        fields = ["id", "tournament", "team", "team_name", "status", "created_at"]
        read_only_fields = ["tournament", "status", "created_at"]


class TournamentRegisterInputSerializer(serializers.Serializer):
    team_id = serializers.IntegerField()


class TournamentApproveInputSerializer(serializers.Serializer):
    registration_id = serializers.IntegerField()
    status = serializers.ChoiceField(
        choices=[
            TournamentRegistration.Status.APPROVED,
            TournamentRegistration.Status.REJECTED,
        ]
    )


class TournamentSerializer(serializers.ModelSerializer):
    game_name = serializers.CharField(source="game.name", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, default=None)
    registrations = TournamentRegistrationSerializer(many=True, read_only=True)
    matches = MatchSerializer(many=True, read_only=True)

    class Meta:
        model = Tournament
        fields = [
            "id",
            "title",
            "game",
            "game_name",
            "rules",
            "prize_info",
            "prize_tokens",
            "max_teams",
            "starts_at",
            "status",
            "start_code",
            "created_by",
            "created_by_username",
            "registrations",
            "matches",
            "created_at",
        ]
        read_only_fields = ["start_code", "created_by", "created_at"]
