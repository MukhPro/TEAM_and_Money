from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AccountView,
    ChangePasswordView,
    GameListView,
    GlobalChatMessageDeleteView,
    GlobalChatMessageListCreateView,
    LFGPostViewSet,
    LoginView,
    LogoutView,
    MatchDetailView,
    MatchDisputeView,
    MatchListView,
    MatchProofSubmitView,
    MatchResultView,
    MyProfileView,
    MyTokenTransactionsView,
    PlayerGameRankDeleteView,
    PlayerGameRankUpsertView,
    PlayerProfileDetailView,
    RegisterView,
    TeamViewSet,
    TokenDeductView,
    TokenGrantView,
    TokenTransactionDeleteView,
    TournamentViewSet,
    UserSearchView,
)

router = DefaultRouter()
router.register(r"lfg", LFGPostViewSet, basename="lfg")
router.register(r"teams", TeamViewSet, basename="team")
router.register(r"tournaments", TournamentViewSet, basename="tournament")

urlpatterns = [
    # Auth & Account
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/account/", AccountView.as_view(), name="auth-account"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),

    # Profile & Ranks
    path("profile/", MyProfileView.as_view(), name="my-profile"),
    path("profile/ranks/", PlayerGameRankUpsertView.as_view(), name="profile-rank-upsert"),
    path("profile/ranks/<int:pk>/", PlayerGameRankDeleteView.as_view(), name="profile-rank-delete"),
    path("profiles/<int:pk>/", PlayerProfileDetailView.as_view(), name="profile-detail"),

    # Games & Users & Tokens
    path("games/", GameListView.as_view(), name="game-list"),
    path("users/", UserSearchView.as_view(), name="user-search"),
    path("tokens/grant/", TokenGrantView.as_view(), name="token-grant"),
    path("tokens/deduct/", TokenDeductView.as_view(), name="token-deduct"),
    path("tokens/transactions/", MyTokenTransactionsView.as_view(), name="token-transactions"),
    path("tokens/transactions/<int:pk>/", TokenTransactionDeleteView.as_view(), name="token-transaction-delete"),

    # Matches
    path("matches/", MatchListView.as_view(), name="match-list"),
    path("matches/<int:pk>/", MatchDetailView.as_view(), name="match-detail"),
    path("matches/<int:pk>/result/", MatchResultView.as_view(), name="match-result"),
    path("matches/<int:pk>/submit-proof/", MatchProofSubmitView.as_view(), name="match-submit-proof"),
    path("matches/<int:pk>/dispute/", MatchDisputeView.as_view(), name="match-dispute"),

    # Global Chat (rolling 50 messages)
    path("chats/", GlobalChatMessageListCreateView.as_view(), name="global-chat-list"),
    path("chats/<int:pk>/", GlobalChatMessageDeleteView.as_view(), name="global-chat-delete"),

    # Router endpoints (/api/lfg/, /api/teams/, /api/tournaments/)
    path("", include(router.urls)),
]
