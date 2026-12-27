import io
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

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

User = get_user_model()


class AuthAccountProfileTests(APITestCase):
    def setUp(self):
        self.cs2 = Game.objects.get(slug="cs2")
        self.pubg = Game.objects.get(slug="pubg")

    def test_register_login_logout_account_lifecycle(self):
        # Register
        reg_resp = self.client.post(
            reverse("auth-register"),
            {
                "username": "sardor",
                "password": "StrongPassword123!",
                "email": "sardor@example.com",
                "nickname": "SardorGG",
                "gender": "male",
                "telegram_username": "sardor_tg",
            },
            format="json",
        )
        self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
        token = reg_resp.data["token"]
        self.assertEqual(reg_resp.data["user"]["username"], "sardor")
        self.assertEqual(reg_resp.data["user"]["profile"]["nickname"], "SardorGG")
        self.assertEqual(reg_resp.data["user"]["profile"]["gender"], "male")

        # Duplicate username rejected (exact and case-insensitive)
        dup_resp = self.client.post(
            reverse("auth-register"),
            {"username": "Sardor", "password": "StrongPassword123!", "nickname": "OtherNick"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Another user cannot rename their account to an existing username (case-insensitive)
        other_user = User.objects.create_user(username="bekzod", password="StrongPassword123!")
        self.client.force_authenticate(user=other_user)
        rename_dup = self.client.patch(
            reverse("auth-account"),
            {"username": "SARDOR"},
            format="json",
        )
        self.assertEqual(rename_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(user=None)

        # Logout invalidates token
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        logout_resp = self.client.post(reverse("auth-logout"))
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        me_after_logout = self.client.get(reverse("auth-account"))
        self.assertEqual(me_after_logout.status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.credentials()

        # Login returns new working token
        login_resp = self.client.post(
            reverse("auth-login"),
            {"username": "sardor", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        new_token = login_resp.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {new_token}")

        # Update account
        patch_acc = self.client.patch(
            reverse("auth-account"),
            {"first_name": "Sardor", "email": "new@example.com"},
            format="json",
        )
        self.assertEqual(patch_acc.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_acc.data["first_name"], "Sardor")
        self.assertEqual(patch_acc.data["email"], "new@example.com")

        # Change password
        pw_resp = self.client.post(
            reverse("auth-change-password"),
            {
                "current_password": "StrongPassword123!",
                "new_password": "EvenStrongerPassword456!",
            },
            format="json",
        )
        self.assertEqual(pw_resp.status_code, status.HTTP_200_OK)
        rotated_token = pw_resp.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {rotated_token}")

        # Delete account with wrong password fails
        bad_del = self.client.delete(
            reverse("auth-account"),
            {"password": "WrongPassword!"},
            format="json",
        )
        self.assertEqual(bad_del.status_code, status.HTTP_400_BAD_REQUEST)

        # Delete account with valid password succeeds
        del_resp = self.client.delete(
            reverse("auth-account"),
            {"password": "EvenStrongerPassword456!"},
            format="json",
        )
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(username="sardor").exists())

    def test_profile_crud_and_game_ranks(self):
        user = User.objects.create_user(username="ali", password="StrongPassword123!")
        self.client.force_authenticate(user=user)

        # GET auto-creates profile
        get_resp = self.client.get(reverse("my-profile"))
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)

        # PATCH updates profile
        patch_resp = self.client.patch(
            reverse("my-profile"),
            {"nickname": "AliPro", "telegram_username": "alipro", "bio": "Rifler"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["nickname"], "AliPro")

        # Upsert rank (create then update same game)
        rank_create = self.client.post(
            reverse("profile-rank-upsert"),
            {"game": self.cs2.id, "rank_label": "Faceit 7", "role": "Entry"},
            format="json",
        )
        self.assertEqual(rank_create.status_code, status.HTTP_200_OK)
        rank_id = rank_create.data["id"]

        rank_update = self.client.post(
            reverse("profile-rank-upsert"),
            {"game": self.cs2.id, "rank_label": "Faceit 9", "role": "IGL"},
            format="json",
        )
        self.assertEqual(rank_update.status_code, status.HTTP_200_OK)
        self.assertEqual(rank_update.data["id"], rank_id)
        self.assertEqual(rank_update.data["rank_label"], "Faceit 9")
        self.assertEqual(PlayerGameRank.objects.filter(profile__user=user).count(), 1)

        # Delete rank
        del_rank = self.client.delete(reverse("profile-rank-delete", args=[rank_id]))
        self.assertEqual(del_rank.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(PlayerGameRank.objects.filter(profile__user=user).count(), 0)

        # Delete profile
        del_profile = self.client.delete(reverse("my-profile"))
        self.assertEqual(del_profile.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(PlayerProfile.objects.filter(user=user).exists())


class GameAndLFGTests(APITestCase):
    def setUp(self):
        self.cs2 = Game.objects.get(slug="cs2")
        self.pubg = Game.objects.get(slug="pubg")
        self.u1 = User.objects.create_user(username="player1", password="Password123!")
        self.u2 = User.objects.create_user(username="player2", password="Password123!")
        PlayerProfile.objects.create(user=self.u1, nickname="P1", telegram_username="p1_tg")

        self.post1 = LFGPost.objects.create(
            author=self.u1,
            game=self.cs2,
            post_type=LFGPost.PostType.NEED_PLAYERS,
            title="Need 2 CS2 players",
            rank_requirement="Global Elite",
            has_mic=True,
            play_time="20:00-23:00",
            slots_needed=2,
            is_active=True,
        )
        self.post2 = LFGPost.objects.create(
            author=self.u2,
            game=self.pubg,
            post_type=LFGPost.PostType.NEED_TEAM,
            title="PUBG squad qidiryapman",
            rank_requirement="Ace",
            has_mic=False,
            play_time="18:00-21:00",
            slots_needed=1,
            is_active=False,
        )

    def test_seeded_games_list(self):
        health_resp = self.client.get("/api/health/")
        self.assertEqual(health_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(health_resp.json()["status"], "ok")

        page_checks = [
            ("/", "home.css", "home.js"),
            ("/lfg/", "lfg.css", "lfg.js"),
            ("/teams/", "teams.css", "teams.js"),
            ("/tournaments/", "tournaments.css", "tournaments.js"),
            ("/chats/", "chats.css", "chats.js"),
            ("/auth/", "auth.css", "auth.js"),
            ("/profile/", "profile.css", "profile.js"),
        ]
        for path, css_file, js_file in page_checks:
            page_resp = self.client.get(path)
            self.assertEqual(page_resp.status_code, status.HTTP_200_OK)
            html = page_resp.content.decode("utf-8")
            self.assertIn(css_file, html)
            self.assertIn(js_file, html)
            if path == "/tournaments/":
                self.assertIn("Turnirlar", html)

        resp = self.client.get(reverse("game-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        slugs = {g["slug"] for g in resp.data}
        self.assertEqual(
            slugs,
            {"roblox", "pubg", "cs2", "cs-1-6", "csgo", "minecraft"},
        )

    def test_lfg_filters(self):
        url = reverse("lfg-list")
        # Filter by game slug + has_mic + is_active
        resp = self.client.get(url, {"game": "cs2", "has_mic": "true", "is_active": "true"})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]["id"], self.post1.id)

        # Filter by post_type & rank_requirement
        resp2 = self.client.get(url, {"post_type": "need_team", "rank_requirement": "ace"})
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp2.data), 1)
        self.assertEqual(resp2.data[0]["id"], self.post2.id)

    def test_lfg_permissions_author_only(self):
        detail_url = reverse("lfg-detail", args=[self.post1.id])

        # Another user cannot patch or delete
        self.client.force_authenticate(user=self.u2)
        self.assertEqual(
            self.client.patch(detail_url, {"title": "Hacked"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_403_FORBIDDEN)

        # Author can patch and delete
        self.client.force_authenticate(user=self.u1)
        patch_resp = self.client.patch(detail_url, {"is_active": False}, format="json")
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(patch_resp.data["is_active"])
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_204_NO_CONTENT)


class TeamTests(APITestCase):
    def setUp(self):
        self.cs2 = Game.objects.get(slug="cs2")
        self.captain = User.objects.create_user(username="cap", password="Password123!")
        self.member = User.objects.create_user(username="mem", password="Password123!")
        self.stranger = User.objects.create_user(username="stranger", password="Password123!")

    def test_create_team_and_manage_members_captain_only(self):
        self.client.force_authenticate(user=self.captain)
        create_resp = self.client.post(
            reverse("team-list"),
            {"name": "Tashkent Tigers", "tag": "TT", "game": self.cs2.id},
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        team_id = create_resp.data["id"]
        self.assertTrue(
            TeamMembership.objects.filter(
                team_id=team_id, user=self.captain, role=TeamMembership.Role.CAPTAIN
            ).exists()
        )

        # Non-captain cannot add member or update team
        self.client.force_authenticate(user=self.stranger)
        self.assertEqual(
            self.client.post(
                reverse("team-add-member", args=[team_id]),
                {"user_id": self.member.id},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                reverse("team-detail", args=[team_id]),
                {"name": "Stolen"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Captain adds member
        self.client.force_authenticate(user=self.captain)
        add_resp = self.client.post(
            reverse("team-add-member", args=[team_id]),
            {"user_id": self.member.id, "role": TeamMembership.Role.PLAYER},
            format="json",
        )
        self.assertEqual(add_resp.status_code, status.HTTP_201_CREATED)

        # Duplicate add fails
        dup_add = self.client.post(
            reverse("team-add-member", args=[team_id]),
            {"user_id": self.member.id},
            format="json",
        )
        self.assertEqual(dup_add.status_code, status.HTTP_400_BAD_REQUEST)

        # Cannot remove captain
        rem_cap = self.client.post(
            reverse("team-remove-member", args=[team_id]),
            {"user_id": self.captain.id},
            format="json",
        )
        self.assertEqual(rem_cap.status_code, status.HTTP_400_BAD_REQUEST)

        # Captain removes member
        rem_mem = self.client.post(
            reverse("team-remove-member", args=[team_id]),
            {"user_id": self.member.id},
            format="json",
        )
        self.assertEqual(rem_mem.status_code, status.HTTP_204_NO_CONTENT)

        # User search and add-member by username
        search_resp = self.client.get(reverse("user-search"), {"q": "mem"})
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(any(u["username"] == "mem" for u in search_resp.data))

        add_by_username = self.client.post(
            reverse("team-add-member", args=[team_id]),
            {"username": "mem", "role": TeamMembership.Role.SUB},
            format="json",
        )
        self.assertEqual(add_by_username.status_code, status.HTTP_201_CREATED)

    def test_team_chat_permissions_polling_and_profanity_masking(self):
        team = Team.objects.create(name="Chat Squad", tag="CS", game=self.cs2, captain=self.captain)
        TeamMembership.objects.create(team=team, user=self.captain, role=TeamMembership.Role.CAPTAIN)
        TeamMembership.objects.create(team=team, user=self.member, role=TeamMembership.Role.PLAYER)
        chat_url = reverse("team-messages", args=[team.id])

        # Stranger cannot read or post in team chat
        self.client.force_authenticate(user=self.stranger)
        self.assertEqual(self.client.get(chat_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post(chat_url, {"content": "Salom"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Member sends message with forbidden words & similar variants -> masked with ###
        self.client.force_authenticate(user=self.member)
        bad_msg = (
            "Salom dnx, din dinax dinaxuy onangni onani onagi oneni onengni "
            "onenniii skiy sikey siktir xxxx poshol pashol naxuy nahuy naxuyyy nx "
            "blyat dalbayob! (dinamo)"
        )
        post1 = self.client.post(chat_url, {"content": bad_msg}, format="json")
        self.assertEqual(post1.status_code, status.HTTP_201_CREATED)
        self.assertTrue(post1.data["was_censored"])
        self.assertTrue(post1.data["is_censored"])
        self.assertEqual(
            post1.data["content"],
            "Salom ###, ### ### ### ### ### ### ### ### "
            "### ### ### ### ### ### ### ### ### ### ### "
            "### ###! (dinamo)",
        )

        # Sender sees their own censored message in chat
        member_view = self.client.get(chat_url)
        self.assertEqual(member_view.status_code, status.HTTP_200_OK)
        self.assertEqual(len(member_view.data), 1)
        self.assertEqual(member_view.data[0]["id"], post1.data["id"])

        # Captain (other teammate) does NOT see censored message
        self.client.force_authenticate(user=self.captain)
        captain_before = self.client.get(chat_url)
        self.assertEqual(captain_before.status_code, status.HTTP_200_OK)
        self.assertEqual(len(captain_before.data), 0)

        # Captain sends clean message -> both see it, ?after= polling works
        post2 = self.client.post(chat_url, {"content": "Bugun 21:00 da o'ynaymiz"}, format="json")
        self.assertEqual(post2.status_code, status.HTTP_201_CREATED)
        self.assertFalse(post2.data["was_censored"])

        poll_resp = self.client.get(chat_url, {"after": post1.data["id"]})
        self.assertEqual(poll_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(poll_resp.data), 1)
        self.assertEqual(poll_resp.data[0]["id"], post2.data["id"])
        self.assertEqual(TeamMessage.objects.filter(team=team).count(), 2)

        # Non-captain cannot clear entire chat or delete captain's message
        self.client.force_authenticate(user=self.member)
        self.assertEqual(self.client.delete(chat_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.delete(
                reverse("team-delete-message", args=[team.id, post2.data["id"]])
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Sender can delete their own message
        del_own = self.client.delete(
            reverse("team-delete-message", args=[team.id, post1.data["id"]])
        )
        self.assertEqual(del_own.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(TeamMessage.objects.filter(team=team).count(), 1)

        # Captain can clear all team chat messages
        self.client.force_authenticate(user=self.captain)
        clear_resp = self.client.delete(chat_url)
        self.assertEqual(clear_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(TeamMessage.objects.filter(team=team).count(), 0)


class TournamentAndBracketTests(APITestCase):
    def setUp(self):
        self.cs2 = Game.objects.get(slug="cs2")
        self.roblox = Game.objects.get(slug="roblox")
        self.admin = User.objects.create_user(
            username="organizer", password="Password123!", is_staff=True
        )
        self.superadmin = User.objects.create_user(
            username="superadmin", password="Password123!", is_staff=True, is_superuser=True
        )
        self.captains = [
            User.objects.create_user(username=f"cap{i}", password="Password123!")
            for i in range(1, 6)
        ]
        self.teams = []
        for idx, cap in enumerate(self.captains, start=1):
            team = Team.objects.create(name=f"Team {idx}", tag=f"T{idx}", game=self.cs2, captain=cap)
            TeamMembership.objects.create(team=team, user=cap, role=TeamMembership.Role.CAPTAIN)
            self.teams.append(team)

        self.tournament = Tournament.objects.create(
            title="Tashkent Open Cup",
            game=self.cs2,
            max_teams=8,
            starts_at=timezone.now() + timedelta(days=2),
            status=Tournament.Status.REGISTRATION,
            created_by=self.admin,
        )

    def test_registration_permissions_and_duplicates(self):
        reg_url = reverse("tournament-register", args=[self.tournament.id])

        # Non-captain cannot register someone else's team
        self.client.force_authenticate(user=self.captains[1])
        resp_forbidden = self.client.post(reg_url, {"team_id": self.teams[0].id}, format="json")
        self.assertEqual(resp_forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Wrong game team rejected
        wrong_team = Team.objects.create(
            name="Roblox Squad", game=self.roblox, captain=self.captains[0]
        )
        self.client.force_authenticate(user=self.captains[0])
        resp_wrong_game = self.client.post(reg_url, {"team_id": wrong_team.id}, format="json")
        self.assertEqual(resp_wrong_game.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid registration
        resp_ok = self.client.post(reg_url, {"team_id": self.teams[0].id}, format="json")
        self.assertEqual(resp_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp_ok.data["status"], TournamentRegistration.Status.PENDING)

        # Duplicate registration rejected
        resp_dup = self.client.post(reg_url, {"team_id": self.teams[0].id}, format="json")
        self.assertEqual(resp_dup.status_code, status.HTTP_400_BAD_REQUEST)

    def test_bracket_generation_with_byes_and_match_progression(self):
        # Register & approve 5 teams (non-power-of-2 -> bracket_size=8, 3 BYEs)
        regs = []
        for idx, team in enumerate(self.teams):
            self.client.force_authenticate(user=self.captains[idx])
            r = self.client.post(
                reverse("tournament-register", args=[self.tournament.id]),
                {"team_id": team.id},
                format="json",
            )
            self.assertEqual(r.status_code, status.HTTP_201_CREATED)
            regs.append(r.data["id"])

        # Non-admin cannot approve or generate bracket
        self.assertEqual(
            self.client.post(
                reverse("tournament-approve-registration", args=[self.tournament.id]),
                {"registration_id": regs[0], "status": "approved"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                reverse("tournament-generate-bracket", args=[self.tournament.id])
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Admin approves all 5 teams
        self.client.force_authenticate(user=self.admin)
        for reg_id in regs:
            app_resp = self.client.post(
                reverse("tournament-approve-registration", args=[self.tournament.id]),
                {"registration_id": reg_id, "status": TournamentRegistration.Status.APPROVED},
                format="json",
            )
            self.assertEqual(app_resp.status_code, status.HTTP_200_OK)

        # Generate bracket
        gen_resp = self.client.post(
            reverse("tournament-generate-bracket", args=[self.tournament.id])
        )
        self.assertEqual(gen_resp.status_code, status.HTTP_201_CREATED)
        self.tournament.refresh_from_db()
        self.assertEqual(self.tournament.status, Tournament.Status.ONGOING)

        # 8-slot bracket -> 4 + 2 + 1 = 7 matches total
        all_matches = list(self.tournament.matches.order_by("round_number", "bracket_slot"))
        self.assertEqual(len(all_matches), 7)

        r1_matches = [m for m in all_matches if m.round_number == 1]
        r2_matches = [m for m in all_matches if m.round_number == 2]
        final_match = [m for m in all_matches if m.round_number == 3][0]

        # Every Round 1 match must have at least team_a (never None vs None)
        for m in r1_matches:
            self.assertIsNotNone(m.team_a)

        # Exactly 3 BYE matches auto-finished in Round 1 and 1 playable match
        finished_r1 = [m for m in r1_matches if m.status == Match.Status.FINISHED]
        scheduled_r1 = [m for m in r1_matches if m.status == Match.Status.SCHEDULED]
        self.assertEqual(len(finished_r1), 3)
        self.assertEqual(len(scheduled_r1), 1)

        # Play the only Round 1 real match
        play_r1 = scheduled_r1[0]
        res1 = self.client.post(
            reverse("match-result", args=[play_r1.id]),
            {"score_a": 16, "score_b": 10, "winner_id": play_r1.team_a_id},
            format="json",
        )
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertEqual(res1.data["status"], Match.Status.FINISHED)

        # Now both Round 2 semifinals must have both teams populated!
        for sf in r2_matches:
            sf.refresh_from_db()
            self.assertIsNotNone(sf.team_a)
            self.assertIsNotNone(sf.team_b)

            # Play semifinal
            sf_res = self.client.post(
                reverse("match-result", args=[sf.id]),
                {"score_a": 2, "score_b": 1, "winner_id": sf.team_a_id},
                format="json",
            )
            self.assertEqual(sf_res.status_code, status.HTTP_200_OK)

        # Final must now have both finalists
        final_match.refresh_from_db()
        self.assertIsNotNone(final_match.team_a)
        self.assertIsNotNone(final_match.team_b)

        # Play Final -> tournament status becomes finished
        final_res = self.client.post(
            reverse("match-result", args=[final_match.id]),
            {"score_a": 2, "score_b": 0, "winner_id": final_match.team_b_id},
            format="json",
        )
        self.assertEqual(final_res.status_code, status.HTTP_200_OK)

        self.tournament.refresh_from_db()
        self.assertEqual(self.tournament.status, Tournament.Status.FINISHED)

        # Tournament detail returns registrations & matches
        detail_resp = self.client.get(reverse("tournament-detail", args=[self.tournament.id]))
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail_resp.data["registrations"]), 5)
        self.assertEqual(len(detail_resp.data["matches"]), 7)

        # Winning team captain receives 1,000,000 prize tokens
        final_match.refresh_from_db()
        winner_captain = final_match.winner.captain
        winner_captain.player_profile.refresh_from_db()
        self.assertEqual(winner_captain.player_profile.token_balance, 1_000_000)

    def test_token_grant_organizer_pass_tiers_and_user_tournament_creation(self):
        regular = self.captains[0]
        PlayerProfile.objects.create(user=regular, nickname="OrganizerUser")

        # Plans endpoint exposes 4 tiers, prices, site ranks, and mukh.onrender.com link
        plans_resp = self.client.get(reverse("tournament-plans"))
        self.assertEqual(plans_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(plans_resp.data["contact_url"], "https://mukh.onrender.com")
        self.assertFalse(plans_resp.data["is_free_for_user"])
        plans_map = {p["id"]: p for p in plans_resp.data["plans"]}
        self.assertEqual(plans_map["daily"]["price"], 5_000)
        self.assertEqual(plans_map["daily"]["rank"], "askar")
        self.assertEqual(plans_map["monthly"]["price"], 25_000)
        self.assertEqual(plans_map["monthly"]["rank"], "qomondon")
        self.assertEqual(plans_map["yearly"]["price"], 1_000_000)
        self.assertEqual(plans_map["yearly"]["rank"], "general")
        self.assertEqual(plans_map["lifetime"]["price"], 7_000_000)
        self.assertEqual(plans_map["lifetime"]["rank"], "imperator")

        # Regular user without pass cannot create tournament
        self.client.force_authenticate(user=regular)
        no_pass_resp = self.client.post(
            reverse("tournament-list"),
            {
                "title": "User Cup",
                "game": self.cs2.id,
                "max_teams": 4,
                "starts_at": (timezone.now() + timedelta(days=1)).isoformat(),
                "status": Tournament.Status.REGISTRATION,
            },
            format="json",
        )
        self.assertEqual(no_pass_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(no_pass_resp.data["code"], "pass_required")

        # Buying pass with 0 tokens fails with contact_url
        low_bal = self.client.post(
            reverse("tournament-buy-pass"),
            {"plan": "daily"},
            format="json",
        )
        self.assertEqual(low_bal.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(low_bal.data["contact_url"], "https://mukh.onrender.com")

        # Non-superuser (even staff) cannot grant or deduct tokens -> only superadmin
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.post(
                reverse("token-grant"),
                {"username": regular.username, "amount": 5_000},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                reverse("token-deduct"),
                {"username": regular.username, "amount": 100},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Superadmin gets passes & tournaments for FREE and can grant/deduct tokens
        self.client.force_authenticate(user=self.superadmin)
        free_plans = self.client.get(reverse("tournament-plans"))
        self.assertTrue(free_plans.data["is_free_for_user"])
        self.assertTrue(all(p["price"] == 0 for p in free_plans.data["plans"]))

        free_buy = self.client.post(
            reverse("tournament-buy-pass"),
            {"plan": "lifetime"},
            format="json",
        )
        self.assertEqual(free_buy.status_code, status.HTTP_200_OK)
        self.assertEqual(free_buy.data["token_balance"], 0)
        self.assertEqual(free_buy.data["site_rank"], "imperator")

        self_grant = self.client.post(
            reverse("token-grant"),
            {"amount": 5_000_000, "note": "Superadmin self top-up"},
            format="json",
        )
        self.assertEqual(self_grant.status_code, status.HTTP_200_OK)
        self.assertEqual(self_grant.data["token_balance"], 5_000_000)

        self_deduct = self.client.post(
            reverse("token-deduct"),
            {"amount": 1_000_000, "note": "Self deduct"},
            format="json",
        )
        self.assertEqual(self_deduct.status_code, status.HTTP_200_OK)
        self.assertEqual(self_deduct.data["token_balance"], 4_000_000)

        over_deduct = self.client.post(
            reverse("token-deduct"),
            {"amount": 99_000_000},
            format="json",
        )
        self.assertEqual(over_deduct.status_code, status.HTTP_400_BAD_REQUEST)

        # Grant enough tokens for daily + monthly + yearly + lifetime upgrades (5k + 25k + 1M + 7M = 8,030,000)
        grant_resp = self.client.post(
            reverse("token-grant"),
            {"username": f"@{regular.player_profile.nickname}", "amount": 9_030_000, "note": "mukh.onrender.com"},
            format="json",
        )
        self.assertEqual(grant_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(grant_resp.data["token_balance"], 9_030_000)

        # Deduct 1,000,000 -> 8,030,000 remaining
        user_deduct = self.client.post(
            reverse("token-deduct"),
            {"username": regular.username, "amount": 1_000_000, "note": "Adjustment"},
            format="json",
        )
        self.assertEqual(user_deduct.status_code, status.HTTP_200_OK)
        self.assertEqual(user_deduct.data["token_balance"], 8_030_000)

        # 1) Buy daily (5,000) -> Askar, persists even after expiry!
        self.client.force_authenticate(user=regular)
        buy_daily = self.client.post(reverse("tournament-buy-pass"), {"plan": "daily"}, format="json")
        self.assertEqual(buy_daily.status_code, status.HTTP_200_OK)
        self.assertEqual(buy_daily.data["site_rank"], "askar")
        self.assertEqual(buy_daily.data["token_balance"], 8_025_000)

        # Simulate daily pass expiration -> pass inactive, yet site_rank stays askar
        prof = regular.player_profile
        prof.organizer_expires_at = timezone.now() - timedelta(hours=1)
        prof.save(update_fields=["organizer_expires_at"])
        prof.refresh_from_db()
        self.assertFalse(prof.has_active_organizer_pass())
        self.assertEqual(prof.site_rank, "askar")

        # 2) Buy monthly (25,000) -> Qo'mondon
        buy_monthly = self.client.post(reverse("tournament-buy-pass"), {"plan": "monthly"}, format="json")
        self.assertEqual(buy_monthly.status_code, status.HTTP_200_OK)
        self.assertEqual(buy_monthly.data["site_rank"], "qomondon")

        # 3) Buy yearly (1,000,000) -> General
        buy_yearly = self.client.post(reverse("tournament-buy-pass"), {"plan": "yearly"}, format="json")
        self.assertEqual(buy_yearly.status_code, status.HTTP_200_OK)
        self.assertEqual(buy_yearly.data["site_rank"], "general")

        # 4) Buy lifetime (7,000,000) -> IMPERATOR
        buy_life = self.client.post(reverse("tournament-buy-pass"), {"plan": "lifetime"}, format="json")
        self.assertEqual(buy_life.status_code, status.HTTP_200_OK)
        self.assertEqual(buy_life.data["token_balance"], 0)
        self.assertTrue(buy_life.data["has_active_organizer_pass"])
        self.assertEqual(buy_life.data["site_rank"], "imperator")

        # Now regular user can create a 1,000,000 token tournament and manage it
        create_resp = self.client.post(
            reverse("tournament-list"),
            {
                "title": "Community 1M Token Cup",
                "game": self.cs2.id,
                "prize_tokens": 1_000_000,
                "max_teams": 4,
                "starts_at": (timezone.now() + timedelta(days=1)).isoformat(),
                "status": Tournament.Status.REGISTRATION,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_resp.data["prize_tokens"], 1_000_000)

        # User can delete a single token history item and clear remaining history
        tx_list = self.client.get(reverse("token-transactions")).data
        self.assertGreaterEqual(len(tx_list), 2)
        del_one = self.client.delete(reverse("token-transaction-delete", args=[tx_list[0]["id"]]))
        self.assertEqual(del_one.status_code, status.HTTP_204_NO_CONTENT)
        clear_all = self.client.delete(reverse("token-transactions"))
        self.assertEqual(clear_all.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(TokenTransaction.objects.filter(profile__user=regular).count(), 0)

    def test_match_code_unique_proof_hash_and_dispute(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                match = Match.objects.create(
                    tournament=self.tournament,
                    round_number=1,
                    bracket_slot=1,
                    team_a=self.teams[0],
                    team_b=self.teams[1],
                )
                self.assertTrue(match.match_code.startswith("SQGG-"))

                buf = io.BytesIO()
                Image.new("RGB", (32, 32), color="cyan").save(buf, format="PNG")
                img_bytes = buf.getvalue()

                self.client.force_authenticate(user=self.captains[0])
                proof_url = reverse("match-submit-proof", args=[match.id])
                upload1 = self.client.post(
                    proof_url,
                    {
                        "team_id": self.teams[0].id,
                        "screenshot": SimpleUploadedFile("win.png", img_bytes, content_type="image/png"),
                        "note": f"Kod {match.match_code} chatda",
                    },
                    format="multipart",
                )
                self.assertEqual(upload1.status_code, status.HTTP_201_CREATED)
                self.assertEqual(MatchProof.objects.filter(match=match).count(), 1)

                # Re-using the same old screenshot is rejected by SHA-256 hash check
                self.client.force_authenticate(user=self.captains[1])
                upload_dup = self.client.post(
                    proof_url,
                    {
                        "team_id": self.teams[1].id,
                        "screenshot": SimpleUploadedFile("old.png", img_bytes, content_type="image/png"),
                    },
                    format="multipart",
                )
                self.assertEqual(upload_dup.status_code, status.HTTP_400_BAD_REQUEST)

                # Captain can dispute a match
                dispute_resp = self.client.post(
                    reverse("match-dispute", args=[match.id]),
                    {"reason": "Raqib eski screenshot yukladi"},
                    format="json",
                )
                self.assertEqual(dispute_resp.status_code, status.HTTP_200_OK)
                self.assertTrue(dispute_resp.data["is_disputed"])

    def test_superadmin_start_tournament_code_and_all_team_members_get_tokens(self):
        # Create a 2-team tournament with a teammate inside Team 0
        teammate = User.objects.create_user(username="teammate_win", password="Password123!")
        TeamMembership.objects.create(
            team=self.teams[0], user=teammate, role=TeamMembership.Role.PLAYER
        )

        tour = Tournament.objects.create(
            title="Start Button Cup",
            game=self.cs2,
            prize_tokens=1_000_000,
            max_teams=4,
            starts_at=timezone.now() + timedelta(days=1),
            status=Tournament.Status.REGISTRATION,
            created_by=self.superadmin,
        )
        TournamentRegistration.objects.create(tournament=tour, team=self.teams[0])
        TournamentRegistration.objects.create(tournament=tour, team=self.teams[1])

        # Non-organizer cannot start
        self.client.force_authenticate(user=self.captains[2])
        self.assertEqual(
            self.client.post(reverse("tournament-start", args=[tour.id]), {}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Superadmin clicks Start -> auto-approves pending teams, sets start_code, builds final match
        self.client.force_authenticate(user=self.superadmin)
        start_resp = self.client.post(
            reverse("tournament-start", args=[tour.id]),
            {"auto_approve": True},
            format="json",
        )
        self.assertEqual(start_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(start_resp.data["status"], Tournament.Status.ONGOING)
        self.assertTrue(start_resp.data["start_code"].startswith("SQGG-"))
        self.assertEqual(len(start_resp.data["matches"]), 1)

        final_match_id = start_resp.data["matches"][0]["id"]
        fin_resp = self.client.post(
            reverse("match-result", args=[final_match_id]),
            {"score_a": 16, "score_b": 8, "winner_id": self.teams[0].id},
            format="json",
        )
        self.assertEqual(fin_resp.status_code, status.HTTP_200_OK)

        # BOTH captain and teammate in winning team receive 1,000,000 tokens
        self.captains[0].player_profile.refresh_from_db()
        teammate.player_profile.refresh_from_db()
        self.assertEqual(self.captains[0].player_profile.token_balance, 1_000_000)
        self.assertEqual(teammate.player_profile.token_balance, 1_000_000)


class GlobalChatTests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username="player_a", password="Password123!")
        self.user_b = User.objects.create_user(username="player_b", password="Password123!")
        self.admin = User.objects.create_user(
            username="chat_admin", password="Password123!", is_staff=True
        )
        PlayerProfile.objects.create(
            user=self.user_a,
            nickname="AlphaGamer",
            site_rank=PlayerProfile.SiteRank.GENERAL,
        )
        PlayerProfile.objects.create(user=self.user_b, nickname="BetaGamer")
        self.url = reverse("global-chat-list")

    def test_guest_can_read_but_only_authenticated_users_can_post(self):
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post(self.url, {"content": "Salom hammaga"}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.user_a)
        res = self.client.post(self.url, {"content": "Salom hammaga!"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["sender_nickname"], "AlphaGamer")
        self.assertEqual(res.data["sender_site_rank"], PlayerProfile.SiteRank.GENERAL)

        # Guest and other users can read the message
        self.client.force_authenticate(user=None)
        guest_read = self.client.get(self.url)
        self.assertEqual(guest_read.status_code, status.HTTP_200_OK)
        self.assertEqual(len(guest_read.data), 1)
        self.assertEqual(guest_read.data[0]["content"], "Salom hammaga!")

    def test_rolling_50_messages_fifo_eviction(self):
        # User A sends the 1st message
        self.client.force_authenticate(user=self.user_a)
        first_resp = self.client.post(
            self.url, {"content": "Mening birinchi xabarim"}, format="json"
        )
        self.assertEqual(first_resp.status_code, status.HTTP_201_CREATED)
        first_id = first_resp.data["id"]

        # 49 more messages are posted after User A (total = 50): User A's message still exists
        self.client.force_authenticate(user=self.user_b)
        second_id = None
        for i in range(1, 50):
            resp = self.client.post(
                self.url, {"content": f"Xabar #{i}"}, format="json"
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
            if i == 1:
                second_id = resp.data["id"]

        self.assertEqual(GlobalChatMessage.objects.count(), 50)
        self.assertTrue(GlobalChatMessage.objects.filter(pk=first_id).exists())

        # 50th message after User A (51st overall): 1st message must be deleted, count remains 50
        msg_50_after = self.client.post(
            self.url, {"content": "50-chi keyingi xabar"}, format="json"
        )
        self.assertEqual(msg_50_after.status_code, status.HTTP_201_CREATED)
        self.assertEqual(GlobalChatMessage.objects.count(), 50)
        self.assertFalse(GlobalChatMessage.objects.filter(pk=first_id).exists())
        self.assertTrue(GlobalChatMessage.objects.filter(pk=second_id).exists())

        # One more message added -> oldest remaining (#second_id) is deleted, keeping 50
        msg_51_after = self.client.post(
            self.url, {"content": "51-chi keyingi xabar"}, format="json"
        )
        self.assertEqual(msg_51_after.status_code, status.HTTP_201_CREATED)
        self.assertEqual(GlobalChatMessage.objects.count(), 50)
        self.assertFalse(GlobalChatMessage.objects.filter(pk=second_id).exists())

        # API returns all 50 in chronological order ending with the newest message
        list_resp = self.client.get(self.url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data), 50)
        self.assertEqual(list_resp.data[0]["content"], "Xabar #2")
        self.assertEqual(list_resp.data[-1]["content"], "51-chi keyingi xabar")

    def test_profanity_masking_and_delete_permissions(self):
        self.client.force_authenticate(user=self.user_a)
        res = self.client.post(self.url, {"content": "Salom blyat!"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data["is_censored"])
        self.assertTrue(res.data["was_censored"])
        self.assertEqual(res.data["content"], "Salom ###!")
        msg_id = res.data["id"]

        # Another normal user cannot delete someone else's message or clear chat
        self.client.force_authenticate(user=self.user_b)
        self.assertEqual(
            self.client.delete(reverse("global-chat-delete", args=[msg_id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.delete(self.url).status_code, status.HTTP_403_FORBIDDEN)

        # Author can delete their own message
        self.client.force_authenticate(user=self.user_a)
        self.assertEqual(
            self.client.delete(reverse("global-chat-delete", args=[msg_id])).status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertEqual(GlobalChatMessage.objects.count(), 0)

        # Staff can clear all chat messages
        self.client.post(self.url, {"content": "Test 1"}, format="json")
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.delete(self.url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(GlobalChatMessage.objects.count(), 0)

