from enum import Enum


class PreferencesStartPage(str, Enum):
    AGENTS = "agents"
    ASSETS = "assets"
    DASHBOARD = "dashboard"
    FLOWS = "flows"
    KNOWLEDGE = "knowledge"
    RUNS = "runs"

    def __str__(self) -> str:
        return str(self.value)
