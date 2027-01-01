import json
from datetime import date

import pytest

from crossword_engine.config import load_settings
from crossword_engine.creator.creator_agent import CreatorAgent
from crossword_engine.learning.policy import initial_policy
from crossword_engine.llm.offline import OfflineClient
from crossword_engine.news.acquisition import NewsDesk

DAY = date(2026, 12, 26)


@pytest.fixture(scope="session")
def settings(tmp_path_factory):
    cache = str(tmp_path_factory.mktemp("cache"))
    return load_settings(llm={"provider": "offline", "cache_dir": cache}, news={"provider": "fixture", "cache_dir": cache},
                         creator={"layouts": 60, "refine_steps": 20})


@pytest.fixture(scope="session")
def edition(settings):
    return NewsDesk(settings.news).edition(DAY)


@pytest.fixture(scope="session")
def draft(settings, edition):
    return CreatorAgent(OfflineClient("offline"), settings.creator, 1).create("t", edition, initial_policy())


@pytest.fixture
def sample():
    from crossword_engine.config import ROOT
    return json.loads((ROOT / "starter/sample_puzzle.json").read_text())
