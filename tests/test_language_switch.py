"""Translated text that outlives the interface rebuild follows a language change."""

from types import SimpleNamespace

import pytest

from latency_tester.i18n import LANGUAGE_NAMES
from latency_tester.i18n import translator as tr
from latency_tester.views.preferences import PreferencesView


class Var:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


@pytest.fixture(autouse=True)
def restore_language():
    previous = tr.language
    yield
    tr.set_language(previous)


@pytest.mark.parametrize("status", ["photon.status_ready", "photon.status_separation"])
def test_statuses_are_retranslated(status):
    def text():
        return tr(status, dark=500, bright=501, gap=1, minimum=60)

    tr.set_language("en")
    english = text()
    app = SimpleNamespace(
        settings=SimpleNamespace(set=lambda *_: None),
        mode_var=Var(), state_var=Var(tr("photon.calibrating_state")),
        opt_status_var=Var(text()), optical_ready=lambda: (True, text()),
        rebuild_ui=lambda: None)
    view = SimpleNamespace(app=app, language_display=Var(LANGUAGE_NAMES["ru"]))

    PreferencesView._change_language(view)

    assert app.opt_status_var.get() == text() != english
    assert app.state_var.get() == tr("photon.calibrating_state")
