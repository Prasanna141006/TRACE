import os
from pathlib import Path
from threading import Lock

import firebase_admin
from firebase_admin import firestore
from google.auth.credentials import AnonymousCredentials
from google.auth.exceptions import DefaultCredentialsError
from google.cloud.firestore_v1 import Client

_apps_lock = Lock()

# Keep SDK certificate and Identity Toolkit requests within the API's authentication budget.
AUTH_HTTP_TIMEOUT = 4
# Use per-RPC deadlines and let callers decide when to retry an operation.
FIRESTORE_RPC = {"timeout": 4.0, "retry": None}


class Firebase:
    def __init__(self, project_id: str | None, *, production: bool) -> None:
        self._local_windows = os.name == "nt" and not production
        self.emulator_enabled = any(
            key in os.environ for key in (
                "FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST", "STORAGE_EMULATOR_HOST",
            )
        )
        if self.emulator_enabled and (production or not (project_id or "").startswith("demo-")):
            raise RuntimeError("Firebase emulators require a demo project in development.")

        self._app = self._get_or_create_app(project_id) if project_id else None
        self._lock = Lock()
        self._firestore: Client | None = None

    @staticmethod
    def _get_or_create_app(project_id: str) -> firebase_admin.App:
        name = f"trace-{project_id}"
        with _apps_lock:
            try:
                return firebase_admin.get_app(name)
            except ValueError:
                return firebase_admin.initialize_app(
                    options={"projectId": project_id, "httpTimeout": AUTH_HTTP_TIMEOUT}, name=name,
                )

    @property
    def app(self) -> firebase_admin.App:
        if self._app is None:
            raise RuntimeError("TRACE_FIREBASE_PROJECT_ID is required for Firebase operations.")
        return self._app

    def ensure_local_adc(self) -> None:
        # On a Windows workstation, missing local ADC should not trigger metadata server retries.
        # Production and environments with an explicit metadata endpoint use normal ADC discovery.
        if (
            not self._local_windows or self.emulator_enabled
            or any(os.getenv(name) for name in ("GCE_METADATA_HOST", "GCE_METADATA_IP", "GCE_METADATA_ROOT"))
        ):
            return
        provider_file = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if provider_file:
            # Let the Google SDK validate an explicitly configured file.
            return
        sdk_config = os.getenv("CLOUDSDK_CONFIG")
        if sdk_config:
            config_dir = Path(sdk_config)
        else:
            app_data = os.getenv("APPDATA")
            config_dir = Path(app_data) / "gcloud" if app_data else Path(os.getenv("SystemDrive", "C:") + "/") / "gcloud"
        if not (config_dir / "application_default_credentials.json").is_file():
            raise DefaultCredentialsError("Local Application Default Credentials have not been configured.")

    def database(self) -> Client:
        with self._lock:
            if self._firestore is None:
                if os.getenv("FIRESTORE_EMULATOR_HOST"):
                    self._firestore = Client(
                        project=self.app.project_id, credentials=AnonymousCredentials(), database="(default)"
                    )
                else:
                    self._firestore = firestore.client(app=self.app, database_id="(default)")
            return self._firestore
