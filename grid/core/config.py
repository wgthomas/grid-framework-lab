"""
Grid Framework - Configuration System

Loads YAML configuration files that define an agent's identity,
backend connection, tools, system prompt, and UI layout.
"""

import os
import yaml
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LLMConfig:
    """LLM inference configuration."""
    endpoint: str = "http://localhost:1234/v1"
    model: str = "default"
    temperature: float = 0.7
    max_tokens: int = 4096
    api_key: str = "not-needed"

    def __post_init__(self):
        self.endpoint = os.environ.get("GRID_LLM_ENDPOINT", self.endpoint)
        self.model = os.environ.get("GRID_LLM_MODEL", self.model)
        self.api_key = os.environ.get("GRID_LLM_API_KEY", self.api_key)


@dataclass
class BackendConfig:
    """Backend API connection configuration."""
    adapter: str = ""
    base_url: str = ""
    auth_type: str = "api_key"
    credentials: dict = field(default_factory=dict)
    verify_ssl: bool = False
    timeout: int = 30
    extra: dict = field(default_factory=dict)

    def __post_init__(self):
        self.base_url = os.environ.get("GRID_BACKEND_URL", self.base_url)
        env_key = os.environ.get("GRID_BACKEND_API_KEY")
        if env_key:
            self.credentials["api_key"] = env_key
        env_user = os.environ.get("GRID_BACKEND_USERNAME")
        if env_user:
            self.credentials["username"] = env_user
        env_pass = os.environ.get("GRID_BACKEND_PASSWORD")
        if env_pass:
            self.credentials["password"] = env_pass


@dataclass
class StatusCheck:
    """A connectivity check shown in the status panel."""
    name: str = ""
    check_type: str = "http"
    target: str = ""
    endpoint: str = ""  # Alias for target (use either one)
    label: str = ""
    timeout: int = 5

    def __post_init__(self):
        # Allow 'endpoint' as alias for 'target'
        if self.endpoint and not self.target:
            self.target = self.endpoint


@dataclass
class UIConfig:
    """Gradio UI configuration."""
    title: str = "Grid Agent"
    description: str = ""
    theme: str = "soft"
    port: int = 7860
    share: bool = False
    status_checks: list = field(default_factory=list)
    accent_color: str = "#FF6B35"
    logo_emoji: str = "🤖"


@dataclass
class AgentIdentity:
    """Who this agent is."""
    name: str = "Grid Agent"
    role: str = "General purpose assistant"
    system_prompt: str = ""
    greeting: str = "Hello! How can I help you today?"
    personality: str = ""


@dataclass
class GridConfig:
    """Complete agent configuration."""
    identity: AgentIdentity = field(default_factory=AgentIdentity)
    llm: LLMConfig = field(default_factory=LLMConfig)
    backend: BackendConfig = field(default_factory=BackendConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    enabled_tools: list = field(default_factory=list)
    disabled_tools: list = field(default_factory=list)

    @classmethod
    def from_yaml(cls, path: str) -> "GridConfig":
        with open(path, "r") as f:
            raw = yaml.safe_load(f)

        config = cls()

        if "identity" in raw:
            config.identity = AgentIdentity(**raw["identity"])

        if "llm" in raw:
            config.llm = LLMConfig(**raw["llm"])

        if "backend" in raw:
            config.backend = BackendConfig(**raw["backend"])

        if "ui" in raw:
            ui_data = dict(raw["ui"])
            checks = []
            for sc in ui_data.pop("status_checks", []):
                checks.append(StatusCheck(**sc))
            config.ui = UIConfig(**ui_data, status_checks=checks)

        config.enabled_tools = raw.get("enabled_tools", [])
        config.disabled_tools = raw.get("disabled_tools", [])

        return config

    @classmethod
    def from_env(cls) -> "GridConfig":
        path = os.environ.get("GRID_CONFIG", "config.yaml")
        return cls.from_yaml(path)

    def build_system_prompt(self) -> str:
        parts = []
        if self.identity.system_prompt:
            parts.append(self.identity.system_prompt)
        if self.identity.personality:
            parts.append(f"\nPersonality notes: {self.identity.personality}")
        return "\n".join(parts)
