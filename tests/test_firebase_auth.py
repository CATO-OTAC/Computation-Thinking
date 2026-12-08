"""Regression coverage for Firebase login and server-side authorization."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.backend.app.api import auth
from src.backend.app.database.json_auth_repository import JsonAuthRepository
from src.backend.main import app


class FirebaseAuthTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = JsonAuthRepository(Path(directory.name) / "auth.json")
        app.dependency_overrides[auth.get_auth_repository] = lambda: self.repo
        self.addCleanup(app.dependency_overrides.pop, auth.get_auth_repository)
        settings = patch.dict(os.environ, {"APP_ENV": "production", "ENABLE_DEMO_LOGIN": "0"})
        settings.start()
        self.addCleanup(settings.stop)
        self.client = TestClient(app)

    def test_register_then_verified_login(self):
        account = {"localId": "firebase-test-uid", "email": "test@example.test"}
        password = "TravelPassword123!"
        with patch.object(auth.firebase_auth, "call", return_value={**account, "idToken": "upstream-token"}) as call:
            response = self.client.post("/api/auth/register", json={
                "name": "Travel Tester", "email": account["email"], "password": password,
                "confirm_password": password,
            })
            self.assertEqual(response.status_code, 201, response.text)
            self.assertTrue(response.json()["verification_sent"])
            self.assertEqual(call.call_args_list[0].args[0], "signUp")
            self.assertEqual(call.call_args_list[1].args[1]["requestType"], "VERIFY_EMAIL")
            profile = self.repo.get_user_by_email(account["email"])
            self.assertNotIn("hashed_password", profile)
            self.assertEqual(profile["firebase_uid"], account["localId"])
            with patch.object(auth.firebase_auth, "account_for_token", return_value=account):
                denied = self.client.post("/api/auth/login", json={"email": account["email"], "password": password})
            self.assertEqual(denied.status_code, 403)
            self.assertEqual(denied.headers["X-Auth-Status"], "email-unverified")
            with patch.object(auth.firebase_auth, "account_for_token", return_value={**account, "emailVerified": True}):
                response = self.client.post("/api/auth/login", json={"email": account["email"], "password": password})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["id"], profile["id"])
        self.assertNotEqual(response.json()["token"], "upstream-token")
        headers = {"Authorization": "Bearer " + response.json()["token"]}
        self.assertEqual(self.client.get("/api/auth/me", headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/manager/pois", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/api/auth/logout", headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me", headers=headers).status_code, 401)

    def test_manager_demo_is_opt_in_and_old_demo_tokens_stop_working(self):
        self.assertEqual(self.client.get("/api/manager/pois").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/demo-manager").status_code, 404)
        with patch.dict(os.environ, {"APP_ENV": "development", "ENABLE_DEMO_LOGIN": "1"}):
            response = self.client.post("/api/auth/demo-manager")
            self.assertEqual(response.status_code, 200)
            headers = {"Authorization": "Bearer " + response.json()["token"]}
            self.assertNotIn(self.client.get("/api/manager/pois", headers=headers).status_code, (401, 403))
        self.assertEqual(self.client.get("/api/manager/pois", headers=headers).status_code, 401)

    def test_password_reset_never_returns_a_token(self):
        email = "test@example.test"
        with patch.object(auth.firebase_auth, "call", return_value={}) as call:
            response = self.client.post("/api/auth/forgot-password", json={"email": email})
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("reset_token", response.json())
            call.assert_called_once_with("sendOobCode", {"requestType": "PASSWORD_RESET", "email": email},
                                         ignore_missing_email=True)

    def test_default_manager_email_keeps_role_on_fresh_database(self):
        account = {
            "localId": "firebase-admin-uid",
            "email": "nba.cato.otac@gmail.com",
            "displayName": "ADMIN",
            "emailVerified": True,
        }
        with patch.object(auth.firebase_auth, "call", return_value={"idToken": "admin-upstream-token"}), \
             patch.object(auth.firebase_auth, "account_for_token", return_value=account):
            response = self.client.post("/api/auth/login", json={
                "email": "NBA.CATO.OTAC@gmail.com",
                "password": "AdminPassword123!",
            })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["role"], "manager")
        headers = {"Authorization": "Bearer " + response.json()["token"]}
        self.assertEqual(self.client.get("/api/auth/me", headers=headers).json()["user"]["role"], "manager")
        self.assertNotIn(self.client.get("/api/manager/pois", headers=headers).status_code, (401, 403))

    def test_existing_traveler_is_promoted_when_listed_in_manager_emails_env(self):
        email = "extra.manager@example.test"
        account = {
            "localId": "firebase-extra-uid",
            "email": email,
            "displayName": "Extra Manager",
            "emailVerified": True,
        }
        # First login without MANAGER_EMAILS -> traveler
        with patch.object(auth.firebase_auth, "call", return_value={"idToken": "tok1"}), \
             patch.object(auth.firebase_auth, "account_for_token", return_value=account):
            login_res = self.client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(login_res.json()["user"]["role"], "traveler")
        headers = {"Authorization": "Bearer " + login_res.json()["token"]}
        self.assertEqual(self.client.get("/api/manager/pois", headers=headers).status_code, 403)

        # When MANAGER_EMAILS includes the email, existing session & stored user automatically sync to manager
        with patch.dict(os.environ, {"MANAGER_EMAILS": f"other@example.test, {email}"}):
            me_res = self.client.get("/api/auth/me", headers=headers)
            self.assertEqual(me_res.status_code, 200)
            self.assertEqual(me_res.json()["user"]["role"], "manager")
            self.assertNotIn(self.client.get("/api/manager/pois", headers=headers).status_code, (401, 403))
        self.assertEqual(self.repo.get_user_by_email(email)["role"], "manager")
