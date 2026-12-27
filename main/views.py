import hashlib
from datetime import timedelta

from django.contrib.auth import get_user_model, logout as django_logout
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.generic import TemplateView
from rest_framework import generics, permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .bracket import _advance_winner, generate_single_elimination_bracket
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
from .serializers import (
    BuyOrganizerPassSerializer,
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    GameSerializer,
    GlobalChatMessageSerializer,
    LFGPostSerializer,
    LoginSerializer,
    MatchProofSerializer,
    MatchResultSerializer,
    MatchSerializer,
    PlayerGameRankSerializer,
    PlayerProfileSerializer,
    RegisterSerializer,
    TeamMemberActionSerializer,
    TeamMembershipSerializer,
    TeamMessageSerializer,
    TeamSerializer,
    TokenGrantSerializer,
    TokenTransactionSerializer,
    TournamentApproveInputSerializer,
    TournamentRegisterInputSerializer,
    TournamentRegistrationSerializer,
    TournamentSerializer,
    UserAccountSerializer,
)

User = get_user_model()


class IsAuthorOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.author == request.user or request.user.is_staff


class IsCaptainOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.captain == request.user or request.user.is_staff


class IsAdminOrTournamentOrganizer(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_staff or obj.created_by_id == request.user.id


class IsSuperUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_superuser
        )


class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        user = (
            User.objects.select_related("player_profile")
            .prefetch_related("player_profile__ranks__game")
            .get(pk=user.pk)
        )
        return Response(
            {
                "token": token.key,
                "user": UserAccountSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        PlayerProfile.objects.get_or_create(
            user=user,
            defaults={"nickname": f"{user.username}_{user.pk}"},
        )
        token, _ = Token.objects.get_or_create(user=user)
        user = (
            User.objects.select_related("player_profile")
            .prefetch_related("player_profile__ranks__game")
            .get(pk=user.pk)
        )
        return Response(
            {
                "token": token.key,
                "user": UserAccountSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        django_logout(request)
        return Response(
            {"detail": "Tizimdan muvaffaqiyatli chiqildi."},
            status=status.HTTP_200_OK,
        )


class AccountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def _get_user_with_profile(self, user_id):
        return (
            User.objects.select_related("player_profile")
            .prefetch_related("player_profile__ranks__game")
            .get(pk=user_id)
        )

    def get(self, request):
        user = self._get_user_with_profile(request.user.pk)
        return Response(UserAccountSerializer(user).data)

    def patch(self, request):
        serializer = UserAccountSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        user = self._get_user_with_profile(request.user.pk)
        return Response(UserAccountSerializer(user).data)

    def put(self, request):
        serializer = UserAccountSerializer(request.user, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        user = self._get_user_with_profile(request.user.pk)
        return Response(UserAccountSerializer(user).data)

    @transaction.atomic
    def delete(self, request):
        serializer = DeleteAccountSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        Token.objects.filter(user=user).delete()
        django_logout(request)
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
        return Response(
            {"detail": "Parol muvaffaqiyatli yangilandi.", "token": token.key},
            status=status.HTTP_200_OK,
        )


class UserSearchView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        qs = User.objects.select_related("player_profile").order_by("username")
        if query:
            qs = qs.filter(
                Q(username__icontains=query) | Q(player_profile__nickname__icontains=query)
            )
        users = qs[:20]
        data = []
        for u in users:
            try:
                profile = u.player_profile
                nickname = profile.nickname
                token_balance = profile.token_balance
            except PlayerProfile.DoesNotExist:
                nickname = u.username
                token_balance = 0
            item = {"id": u.id, "username": u.username, "nickname": nickname}
            if request.user.is_superuser:
                item["token_balance"] = token_balance
            data.append(item)
        return Response(data)


def _resolve_token_target_user(request, validated_data):
    """Resolve target user by user_id, username/nickname (with optional @), or default to self."""
    if user_id := validated_data.get("user_id"):
        return get_object_or_404(User, pk=user_id), None
    if raw_name := (validated_data.get("username") or "").strip():
        clean_name = raw_name.lstrip("@").strip()
        target_user = (
            User.objects.filter(username__iexact=clean_name).first()
            or User.objects.filter(player_profile__nickname__iexact=clean_name).first()
        )
        if not target_user:
            return None, Response(
                {"detail": f"Foydalanuvchi topilmadi: '{clean_name}'."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return target_user, None
    return request.user, None


class TokenGrantView(APIView):
    permission_classes = [IsSuperUser]

    @transaction.atomic
    def post(self, request):
        serializer = TokenGrantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        target_user, err_resp = _resolve_token_target_user(request, serializer.validated_data)
        if err_resp:
            return err_resp

        profile, _ = PlayerProfile.objects.select_for_update().get_or_create(
            user=target_user,
            defaults={"nickname": f"{target_user.username}_{target_user.pk}"},
        )
        amount = serializer.validated_data["amount"]
        note = serializer.validated_data.get("note", "").strip() or "Admin tomonidan berilgan token"

        profile.token_balance += amount
        profile.save(update_fields=["token_balance"])

        tx = TokenTransaction.objects.create(
            profile=profile,
            tx_type=TokenTransaction.TxType.ADMIN_GRANT,
            amount=amount,
            balance_after=profile.token_balance,
            note=note,
            created_by=request.user,
        )
        return Response(
            {
                "username": target_user.username,
                "nickname": profile.nickname,
                "token_balance": profile.token_balance,
                "transaction": TokenTransactionSerializer(tx).data,
            },
            status=status.HTTP_200_OK,
        )


class TokenDeductView(APIView):
    permission_classes = [IsSuperUser]

    @transaction.atomic
    def post(self, request):
        serializer = TokenGrantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        target_user, err_resp = _resolve_token_target_user(request, serializer.validated_data)
        if err_resp:
            return err_resp

        profile, _ = PlayerProfile.objects.select_for_update().get_or_create(
            user=target_user,
            defaults={"nickname": f"{target_user.username}_{target_user.pk}"},
        )
        amount = serializer.validated_data["amount"]
        if profile.token_balance < amount:
            return Response(
                {
                    "detail": (
                        f"Balansda yetarli token yo'q (mavjud: {profile.token_balance:,} Token, "
                        f"yechmoqchi bo'lgan: {amount:,} Token)."
                    ),
                    "current_balance": profile.token_balance,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        note = serializer.validated_data.get("note", "").strip() or "Admin tomonidan yechib olingan token"
        profile.token_balance -= amount
        profile.save(update_fields=["token_balance"])

        tx = TokenTransaction.objects.create(
            profile=profile,
            tx_type=TokenTransaction.TxType.ADMIN_DEDUCT,
            amount=-amount,
            balance_after=profile.token_balance,
            note=note,
            created_by=request.user,
        )
        return Response(
            {
                "username": target_user.username,
                "nickname": profile.nickname,
                "token_balance": profile.token_balance,
                "transaction": TokenTransactionSerializer(tx).data,
            },
            status=status.HTTP_200_OK,
        )


class MyTokenTransactionsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        txs = TokenTransaction.objects.filter(profile__user=request.user)[:50]
        return Response(TokenTransactionSerializer(txs, many=True).data)

    def delete(self, request):
        TokenTransaction.objects.filter(profile__user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TokenTransactionDeleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        tx = get_object_or_404(TokenTransaction, pk=pk, profile__user=request.user)
        tx.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class GameListView(generics.ListAPIView):
    queryset = Game.objects.all().order_by("name")
    serializer_class = GameSerializer
    permission_classes = [permissions.AllowAny]


class MyProfileView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = PlayerProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        qs = PlayerProfile.objects.select_related("user").prefetch_related("ranks__game")
        if self.request.method == "DELETE":
            return get_object_or_404(qs, user=self.request.user)
        profile, created = PlayerProfile.objects.get_or_create(
            user=self.request.user,
            defaults={"nickname": f"{self.request.user.username}_{self.request.user.pk}"},
        )
        return qs.get(pk=profile.pk)


class PlayerProfileDetailView(generics.RetrieveAPIView):
    queryset = PlayerProfile.objects.select_related("user").prefetch_related("ranks__game")
    serializer_class = PlayerProfileSerializer
    permission_classes = [permissions.AllowAny]


class PlayerGameRankUpsertView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        profile, _ = PlayerProfile.objects.get_or_create(
            user=request.user,
            defaults={"nickname": f"{request.user.username}_{request.user.pk}"},
        )
        serializer = PlayerGameRankSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        game = serializer.validated_data["game"]
        rank_obj, _ = PlayerGameRank.objects.update_or_create(
            profile=profile,
            game=game,
            defaults={
                "rank_label": serializer.validated_data["rank_label"],
                "role": serializer.validated_data.get("role", ""),
            },
        )
        return Response(PlayerGameRankSerializer(rank_obj).data, status=status.HTTP_200_OK)


class PlayerGameRankDeleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        rank_obj = get_object_or_404(
            PlayerGameRank,
            pk=pk,
            profile__user=request.user,
        )
        rank_obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class LFGPostViewSet(viewsets.ModelViewSet):
    serializer_class = LFGPostSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_queryset(self):
        qs = LFGPost.objects.select_related("author", "author__player_profile", "game")
        params = self.request.query_params

        if game := params.get("game"):
            qs = qs.filter(game__slug=game) if not game.isdigit() else qs.filter(game_id=game)
        if post_type := params.get("post_type"):
            qs = qs.filter(post_type=post_type)
        if has_mic := params.get("has_mic"):
            if has_mic.lower() in ("true", "1"):
                qs = qs.filter(has_mic=True)
            elif has_mic.lower() in ("false", "0"):
                qs = qs.filter(has_mic=False)
        if rank_req := params.get("rank_requirement"):
            qs = qs.filter(rank_requirement__icontains=rank_req)
        if (is_active := params.get("is_active")) is not None:
            qs = qs.filter(is_active=is_active.lower() in ("true", "1"))
        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class TeamViewSet(viewsets.ModelViewSet):
    serializer_class = TeamSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsCaptainOrReadOnly]

    def get_queryset(self):
        return (
            Team.objects.select_related("captain", "game")
            .prefetch_related("teammembership_set__user")
            .order_by("-created_at")
        )

    @transaction.atomic
    def perform_create(self, serializer):
        team = serializer.save(captain=self.request.user)
        TeamMembership.objects.create(
            team=team,
            user=self.request.user,
            role=TeamMembership.Role.CAPTAIN,
        )

    @action(
        detail=True,
        methods=["post"],
        url_path="add-member",
        permission_classes=[permissions.IsAuthenticated],
    )
    def add_member(self, request, pk=None):
        team = self.get_object()
        if team.captain != request.user and not request.user.is_staff:
            return Response({"detail": "Faqat kapitan a'zo qo'sha oladi."}, status=403)

        serializer = TeamMemberActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if user_id := serializer.validated_data.get("user_id"):
            user = get_object_or_404(User, pk=user_id)
        else:
            user = get_object_or_404(User, username=serializer.validated_data["username"])

        membership, created = TeamMembership.objects.get_or_create(
            team=team,
            user=user,
            defaults={"role": serializer.validated_data.get("role", TeamMembership.Role.PLAYER)},
        )
        if not created:
            return Response({"detail": "Foydalanuvchi allaqachon jamoada."}, status=400)
        return Response(TeamMembershipSerializer(membership).data, status=201)

    @action(
        detail=True,
        methods=["post"],
        url_path="remove-member",
        permission_classes=[permissions.IsAuthenticated],
    )
    def remove_member(self, request, pk=None):
        team = self.get_object()
        if team.captain != request.user and not request.user.is_staff:
            return Response({"detail": "Faqat kapitan a'zo o'chira oladi."}, status=403)

        serializer = TeamMemberActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if user_id := serializer.validated_data.get("user_id"):
            target_user_id = user_id
        else:
            target_user = get_object_or_404(User, username=serializer.validated_data["username"])
            target_user_id = target_user.id

        if target_user_id == team.captain_id:
            return Response({"detail": "Kapitanni jamoadan o'chirib bo'lmaydi."}, status=400)

        deleted, _ = TeamMembership.objects.filter(team=team, user_id=target_user_id).delete()
        if not deleted:
            return Response({"detail": "A'zo topilmadi."}, status=404)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True,
        methods=["get", "post", "delete"],
        url_path="messages",
        permission_classes=[permissions.IsAuthenticated],
    )
    def messages(self, request, pk=None):
        team = self.get_object()
        is_cap_or_staff = team.captain_id == request.user.id or request.user.is_staff
        is_member = (
            is_cap_or_staff
            or TeamMembership.objects.filter(team=team, user=request.user).exists()
        )
        if not is_member:
            return Response(
                {"detail": "Jamoa chatidan foydalanish uchun jamoa a'zosi bo'lishingiz kerak."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if request.method == "DELETE":
            if not is_cap_or_staff:
                return Response(
                    {"detail": "Butun chatni faqat jamoa kapitani tozalay oladi."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            team.messages.all().delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        if request.method == "GET":
            qs = team.messages.select_related("sender", "sender__player_profile").filter(
                Q(is_censored=False) | Q(sender=request.user)
            )
            if after_id := request.query_params.get("after"):
                if after_id.isdigit():
                    qs = qs.filter(id__gt=int(after_id))
            else:
                # Return latest 100 visible messages in chronological order
                latest_ids = list(qs.order_by("-id").values_list("id", flat=True)[:100])
                qs = qs.filter(id__in=latest_ids).order_by("created_at", "id")
            return Response(TeamMessageSerializer(qs, many=True).data)

        serializer = TeamMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = serializer.save(team=team, sender=request.user)
        return Response(TeamMessageSerializer(msg).data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["delete"],
        url_path=r"messages/(?P<message_id>\d+)",
        permission_classes=[permissions.IsAuthenticated],
    )
    def delete_message(self, request, pk=None, message_id=None):
        team = self.get_object()
        msg = get_object_or_404(TeamMessage, pk=message_id, team=team)
        if (
            msg.sender_id != request.user.id
            and team.captain_id != request.user.id
            and not request.user.is_staff
        ):
            return Response(
                {"detail": "Faqat xabar muallifi yoki jamoa kapitani o'chira oladi."},
                status=status.HTTP_403_FORBIDDEN,
            )
        msg.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TournamentViewSet(viewsets.ModelViewSet):
    serializer_class = TournamentSerializer

    def get_permissions(self):
        if self.action == "plans":
            return [permissions.AllowAny()]
        if self.action in ["create", "register", "buy_pass"]:
            return [permissions.IsAuthenticated()]
        if self.action in [
            "update",
            "partial_update",
            "destroy",
            "approve_registration",
            "generate_bracket",
            "start",
        ]:
            return [permissions.IsAuthenticated(), IsAdminOrTournamentOrganizer()]
        return [permissions.IsAuthenticatedOrReadOnly()]

    def get_queryset(self):
        return (
            Tournament.objects.select_related("game", "created_by")
            .prefetch_related(
                "registrations__team",
                "matches__team_a",
                "matches__team_b",
                "matches__winner",
                "matches__proofs__team",
                "matches__proofs__submitted_by",
            )
            .order_by("-starts_at")
        )

    def create(self, request, *args, **kwargs):
        if not request.user.is_superuser:
            profile, _ = PlayerProfile.objects.get_or_create(
                user=request.user,
                defaults={"nickname": f"{request.user.username}_{request.user.pk}"},
            )
            if not profile.has_active_organizer_pass():
                return Response(
                    {
                        "code": "pass_required",
                        "detail": (
                            "Turnir yaratish uchun token bilan ruxsatnoma (1 kun, 1 oy, 1 yil "
                            "yoki bir umrlik) sotib oling."
                        ),
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=["get"], permission_classes=[permissions.AllowAny])
    def plans(self, request):
        is_free = bool(request.user.is_authenticated and request.user.is_superuser)
        plans_data = [
            {
                "id": key,
                "label": meta["label"],
                "days": meta["days"],
                "price": 0 if is_free else meta["price"],
                "base_price": meta["price"],
                "rank": meta["rank"],
                "rank_label": meta["rank_label"],
            }
            for key, meta in PlayerProfile.ORGANIZER_PLANS.items()
        ]
        return Response(
            {
                "plans": plans_data,
                "is_free_for_user": is_free,
                "contact_url": "https://mukh.onrender.com",
            }
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="buy-pass",
        permission_classes=[permissions.IsAuthenticated],
    )
    @transaction.atomic
    def buy_pass(self, request):
        serializer = BuyOrganizerPassSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan_key = serializer.validated_data["plan"]
        plan_meta = PlayerProfile.ORGANIZER_PLANS[plan_key]
        is_free = request.user.is_superuser
        price = 0 if is_free else plan_meta["price"]

        profile, _ = PlayerProfile.objects.select_for_update().get_or_create(
            user=request.user,
            defaults={"nickname": f"{request.user.username}_{request.user.pk}"},
        )
        if not is_free and profile.token_balance < price:
            return Response(
                {
                    "detail": (
                        f"Token yetarli emas (kerak: {price:,} Token, sizda: {profile.token_balance:,} Token). "
                        "Token olish uchun https://mukh.onrender.com saytida adminga xabar yozing."
                    ),
                    "needed": price,
                    "current_balance": profile.token_balance,
                    "contact_url": "https://mukh.onrender.com",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if price > 0:
            profile.token_balance -= price

        now = timezone.now()
        if plan_key == PlayerProfile.OrganizerPlan.LIFETIME:
            profile.organizer_plan = PlayerProfile.OrganizerPlan.LIFETIME
            profile.organizer_expires_at = None
        else:
            base_time = (
                profile.organizer_expires_at
                if profile.organizer_expires_at and profile.organizer_expires_at > now
                else now
            )
            profile.organizer_plan = plan_key
            profile.organizer_expires_at = base_time + timedelta(days=plan_meta["days"])

        profile.upgrade_site_rank_for_plan(plan_key)
        profile.save(
            update_fields=[
                "token_balance",
                "organizer_plan",
                "organizer_expires_at",
                "site_rank",
            ]
        )

        TokenTransaction.objects.create(
            profile=profile,
            tx_type=TokenTransaction.TxType.PASS_PURCHASE,
            amount=-price,
            balance_after=profile.token_balance,
            note=(
                f"Superadmin bepul ruxsatnoma: {plan_meta['label']} ({plan_meta['rank_label']})"
                if is_free
                else f"Turnir ruxsatnomasi: {plan_meta['label']} ({plan_meta['rank_label']})"
            ),
            created_by=request.user,
        )
        return Response(PlayerProfileSerializer(profile).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def register(self, request, pk=None):
        tournament = self.get_object()
        if tournament.status != Tournament.Status.REGISTRATION:
            return Response({"detail": "Ro'yxatdan o'tish yopiq."}, status=400)

        serializer = TournamentRegisterInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        team = get_object_or_404(Team, pk=serializer.validated_data["team_id"])

        if team.captain != request.user and not request.user.is_staff:
            return Response({"detail": "Faqat jamoa kapitani ariza bera oladi."}, status=403)
        if team.game_id != tournament.game_id:
            return Response({"detail": "Jamoa o'yini turnir o'yiniga mos emas."}, status=400)

        reg, created = TournamentRegistration.objects.get_or_create(
            tournament=tournament,
            team=team,
        )
        if not created:
            return Response({"detail": "Bu jamoa allaqachon ariza topshirgan."}, status=400)
        return Response(TournamentRegistrationSerializer(reg).data, status=201)

    @action(
        detail=True,
        methods=["post"],
        url_path="approve-registration",
        permission_classes=[permissions.IsAuthenticated, IsAdminOrTournamentOrganizer],
    )
    def approve_registration(self, request, pk=None):
        tournament = self.get_object()
        serializer = TournamentApproveInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        reg = get_object_or_404(
            TournamentRegistration,
            pk=serializer.validated_data["registration_id"],
            tournament=tournament,
        )
        new_status = serializer.validated_data["status"]
        if (
            new_status == TournamentRegistration.Status.APPROVED
            and reg.status != TournamentRegistration.Status.APPROVED
        ):
            approved_count = tournament.registrations.filter(
                status=TournamentRegistration.Status.APPROVED
            ).count()
            if approved_count >= tournament.max_teams:
                return Response(
                    {"detail": "Turnir uchun maksimal jamoalar soniga yetildi."},
                    status=400,
                )

        reg.status = new_status
        reg.save(update_fields=["status"])
        return Response(TournamentRegistrationSerializer(reg).data)

    @action(
        detail=True,
        methods=["post"],
        url_path="generate-bracket",
        permission_classes=[permissions.IsAuthenticated, IsAdminOrTournamentOrganizer],
    )
    def generate_bracket(self, request, pk=None):
        tournament = self.get_object()
        try:
            generate_single_elimination_bracket(tournament)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)

        matches = tournament.matches.select_related("team_a", "team_b", "winner")
        return Response(MatchSerializer(matches, many=True).data, status=201)

    @action(
        detail=True,
        methods=["post"],
        url_path="start",
        permission_classes=[permissions.IsAuthenticated, IsAdminOrTournamentOrganizer],
    )
    @transaction.atomic
    def start(self, request, pk=None):
        tournament = self.get_object()
        if tournament.matches.exists():
            return Response({"detail": "Bu turnir allaqachon boshlangan."}, status=400)

        auto_approve = request.data.get("auto_approve", True)
        if auto_approve:
            approved_count = tournament.registrations.filter(
                status=TournamentRegistration.Status.APPROVED
            ).count()
            slots_left = max(0, tournament.max_teams - approved_count)
            if slots_left > 0:
                pending_regs = list(
                    tournament.registrations.filter(
                        status=TournamentRegistration.Status.PENDING
                    ).order_by("created_at", "id")[:slots_left]
                )
                for reg in pending_regs:
                    reg.status = TournamentRegistration.Status.APPROVED
                    reg.save(update_fields=["status"])

        try:
            generate_single_elimination_bracket(tournament)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)

        tournament = self.get_queryset().get(pk=tournament.pk)
        return Response(TournamentSerializer(tournament).data, status=status.HTTP_200_OK)


class MatchListView(generics.ListAPIView):
    serializer_class = MatchSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        qs = Match.objects.select_related("tournament", "team_a", "team_b", "winner").prefetch_related(
            "proofs__team", "proofs__submitted_by"
        )
        if tournament_id := self.request.query_params.get("tournament"):
            qs = qs.filter(tournament_id=tournament_id)
        return qs


class MatchDetailView(generics.RetrieveAPIView):
    queryset = Match.objects.select_related("tournament", "team_a", "team_b", "winner").prefetch_related(
        "proofs__team", "proofs__submitted_by"
    )
    serializer_class = MatchSerializer
    permission_classes = [permissions.AllowAny]


class MatchProofSubmitView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        match = get_object_or_404(
            Match.objects.select_related("tournament", "team_a", "team_b"),
            pk=pk,
        )
        if match.status == Match.Status.FINISHED:
            return Response({"detail": "Bu match allaqachon yakunlangan."}, status=400)
        if not match.team_a or not match.team_b:
            return Response(
                {"detail": "Match ishtirokchilari hali to'liq aniqlanmagan."},
                status=400,
            )

        team_id = request.data.get("team_id")
        eligible_teams = [t for t in (match.team_a, match.team_b) if t is not None]
        if team_id:
            target_team = next((t for t in eligible_teams if str(t.id) == str(team_id)), None)
            if not target_team:
                return Response({"detail": "Tanlangan jamoa bu matchda qatnashmayapti."}, status=400)
        else:
            captained = [t for t in eligible_teams if t.captain_id == request.user.id]
            if len(captained) == 1:
                target_team = captained[0]
            elif request.user.is_staff or request.user.is_superuser:
                target_team = eligible_teams[0]
            else:
                return Response({"detail": "Jamoani tanlang (team_id)."}, status=400)

        if not (
            request.user.is_staff
            or request.user.is_superuser
            or target_team.captain_id == request.user.id
        ):
            return Response(
                {"detail": "Faqat jamoa kapitani dalil (screenshot) yuklay oladi."},
                status=status.HTTP_403_FORBIDDEN,
            )

        screenshot = request.FILES.get("screenshot")
        if not screenshot:
            return Response({"detail": "Screenshot rasm faylini yuklang."}, status=400)

        hasher = hashlib.sha256()
        for chunk in screenshot.chunks():
            hasher.update(chunk)
        file_hash = hasher.hexdigest()
        screenshot.seek(0)

        if MatchProof.objects.filter(file_hash=file_hash).exists():
            return Response(
                {
                    "detail": (
                        "Bu screenshot avval ishlatilgan! Eski yoki takroriy rasm "
                        "qabul qilinmaydi."
                    )
                },
                status=400,
            )

        proof = MatchProof.objects.create(
            match=match,
            team=target_team,
            submitted_by=request.user,
            screenshot=screenshot,
            file_hash=file_hash,
            note=(request.data.get("note") or "").strip()[:240],
        )
        return Response(MatchProofSerializer(proof).data, status=status.HTTP_201_CREATED)


class MatchDisputeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        match = get_object_or_404(
            Match.objects.select_related("team_a", "team_b"),
            pk=pk,
        )
        is_captain = any(
            t and t.captain_id == request.user.id for t in (match.team_a, match.team_b)
        )
        if not (is_captain or request.user.is_staff or request.user.is_superuser):
            return Response(
                {"detail": "Faqat ushbu match jamoa kapitanlari e'tiroz bildira oladi."},
                status=status.HTTP_403_FORBIDDEN,
            )
        reason = (request.data.get("reason") or "").strip()[:240] or "Screenshot / natija bo'yicha e'tiroz"
        match.is_disputed = True
        match.dispute_reason = reason
        match.save(update_fields=["is_disputed", "dispute_reason"])
        return Response(MatchSerializer(match).data, status=status.HTTP_200_OK)


class MatchResultView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        match = get_object_or_404(
            Match.objects.select_related("tournament", "team_a", "team_b", "next_match"),
            pk=pk,
        )
        if not (request.user.is_staff or match.tournament.created_by_id == request.user.id):
            return Response(
                {"detail": "Faqat admin yoki turnir tashkilotchisi natija kirita oladi."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if match.status == Match.Status.FINISHED:
            return Response(
                {"detail": "Bu match allaqachon yakunlangan."},
                status=400,
            )
        if not match.team_a or not match.team_b:
            return Response(
                {"detail": "Match ishtirokchilari hali to'liq aniqlanmagan."},
                status=400,
            )

        serializer = MatchResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        winner_id = serializer.validated_data["winner_id"]
        valid_ids = {match.team_a_id, match.team_b_id}
        if winner_id not in valid_ids:
            return Response(
                {"detail": "G'olib shu match'dagi jamoalardan biri bo'lishi kerak."},
                status=400,
            )

        winner_team = match.team_a if match.team_a_id == winner_id else match.team_b
        match.score_a = serializer.validated_data["score_a"]
        match.score_b = serializer.validated_data["score_b"]
        match.winner = winner_team
        match.status = Match.Status.FINISHED
        match.save(update_fields=["score_a", "score_b", "winner", "status"])

        if match.next_match:
            _advance_winner(match, winner_team)
        else:
            match.tournament.status = Tournament.Status.FINISHED
            match.tournament.save(update_fields=["status"])
            if match.tournament.prize_tokens > 0:
                member_ids = list(
                    TeamMembership.objects.filter(team=winner_team)
                    .order_by("id")
                    .values_list("user_id", flat=True)
                )
                if winner_team.captain_id not in member_ids:
                    member_ids.append(winner_team.captain_id)

                for member_user in User.objects.filter(pk__in=member_ids):
                    member_profile, _ = PlayerProfile.objects.select_for_update().get_or_create(
                        user=member_user,
                        defaults={"nickname": f"{member_user.username}_{member_user.pk}"},
                    )
                    member_profile.token_balance += match.tournament.prize_tokens
                    member_profile.save(update_fields=["token_balance"])
                    TokenTransaction.objects.create(
                        profile=member_profile,
                        tx_type=TokenTransaction.TxType.TOURNAMENT_PRIZE,
                        amount=match.tournament.prize_tokens,
                        balance_after=member_profile.token_balance,
                        note=f"Turnir g'olibi: {match.tournament.title} ({winner_team.name})",
                        created_by=request.user,
                    )

        return Response(MatchSerializer(match).data)


class GlobalChatMessageListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get(self, request):
        qs = GlobalChatMessage.objects.select_related("sender", "sender__player_profile")
        if after_id := request.query_params.get("after"):
            if after_id.isdigit():
                qs = qs.filter(id__gt=int(after_id))
        latest_ids = list(
            qs.order_by("-id").values_list("id", flat=True)[: GlobalChatMessage.MAX_MESSAGES]
        )
        messages = GlobalChatMessage.objects.select_related(
            "sender", "sender__player_profile"
        ).filter(id__in=latest_ids).order_by("created_at", "id")
        return Response(GlobalChatMessageSerializer(messages, many=True).data)

    @transaction.atomic
    def post(self, request):
        serializer = GlobalChatMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = serializer.save(sender=request.user)
        return Response(GlobalChatMessageSerializer(msg).data, status=status.HTTP_201_CREATED)

    def delete(self, request):
        if not request.user.is_authenticated or not request.user.is_staff:
            return Response(
                {"detail": "Butun chatni faqat admin tozalay oladi."},
                status=status.HTTP_403_FORBIDDEN,
            )
        GlobalChatMessage.objects.all().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class GlobalChatMessageDeleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        msg = get_object_or_404(GlobalChatMessage, pk=pk)
        if msg.sender_id != request.user.id and not request.user.is_staff:
            return Response(
                {"detail": "Faqat xabar muallifi yoki admin o'chira oladi."},
                status=status.HTTP_403_FORBIDDEN,
            )
        msg.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

