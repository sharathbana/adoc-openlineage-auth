import logging
import os
import requests
from datetime import datetime, timedelta
from openlineage.client.transport.http import TokenProvider
from airflow.hooks.base import BaseHook

log = logging.getLogger(__name__)

CLIENT_ID = "acceldata-app"
TOKEN_PROVIDER_PATH = "/admin/api/onboarding/token-exchange?grant_type=api_keys"

class AccessKeySecretKeyTokenProvider(TokenProvider):
    _cached_token = None
    _expires_at = None

    def __init__(self, config):
        super().__init__(config)
        self.config = config
        self.access_key = config.get("access_key")
        self.secret_key = config.get("secret_key")
        self.base_url = config.get("url") or os.getenv("ACCELDATA_LINEAGE_URL")
        self._credentials_loaded = False

    def _lazy_load_credentials(self):
        if self._credentials_loaded:
            return
        if not self.access_key or not self.secret_key:
            try:
                conn = BaseHook.get_connection("acceldata_connection")
                self.access_key = self.access_key or conn.login
                self.secret_key = self.secret_key or conn.password
                if not self.base_url:
                    self.base_url = conn.host
            except Exception as e:
                log.warning(f"Could not fetch connection: {e}")
        self._credentials_loaded = True

    @classmethod
    def _is_token_valid(cls):
        if not cls._cached_token or not cls._expires_at:
            return False
        return cls._expires_at > datetime.now()

    def _fetch_token_from_admin_central(self):
        self._lazy_load_credentials()
        if not self.base_url:
            return None, None
        
        token_provider_url = f"{self.base_url.rstrip('/')}{TOKEN_PROVIDER_PATH}"
        headers = {'Content-Type': 'application/json'}
        data = {'clientId': CLIENT_ID, 'secretKey': self.secret_key, 'accessKey': self.access_key}
        
        try:
            proxies = {"http": "", "https": ""}
            response = requests.post(token_provider_url, json=data, headers=headers, timeout=10, proxies=proxies)
            response.raise_for_status()
            token_data = response.json()
            return token_data.get('access_token'), token_data.get('expires_in', 3600) - 60 
        except Exception as e:
            log.error(f"Error fetching token: {e}")
            return None, None

    def refresh_token(self):
        token, expires_in = self._fetch_token_from_admin_central()
        if token and expires_in:
            AccessKeySecretKeyTokenProvider._cached_token = token
            AccessKeySecretKeyTokenProvider._expires_at = datetime.now() + timedelta(seconds=expires_in)

    def get_bearer(self):
        if not self._is_token_valid():
            self.refresh_token()
        if self._cached_token:
            return f"Bearer {self._cached_token}"
        return None