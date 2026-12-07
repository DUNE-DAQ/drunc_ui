"""Tests for runconf partial views."""

import html
import json
from http import HTTPStatus

import pytest
from django.test import Client
from django.urls import reverse
from pytest_django.asserts import assertContains, assertNotContains, assertTemplateUsed

from drunc_ui.runconf.runconf_backend_placeholder import (
    ConfigurationInfo,
    MockCatalogue,
    MockRunconfService,
)

from ...utils import LoginRequiredTest

CATALOGUE: MockCatalogue = {
    "apparatus": "np02",
    "default_version": "v1.0.0",
    "sessions": {"v1.0.0": ["first-session", "second-session", "another-session"]},
}
XSS_LABEL = 'café</textarea><script>alert("x")</script>'
SELECTION = {"daq_version": "v1.0.0", "session": "second-session"}


class _Service(MockRunconfService):
    """The mock server, with an excluded entry whose label needs escaping."""

    def get_configuration_info(self) -> ConfigurationInfo:
        info = super().get_configuration_info()
        if info["config_open"]:
            info["config_tree"].append(
                {
                    "label": "segment",
                    "children": [{"label": XSS_LABEL, "state": "EXCLUDED", "children": []}],
                }
            )
        return info


@pytest.fixture(autouse=True)
def service(mocker):
    """Serve each request from a new mock server."""
    return mocker.patch(
        "drunc_ui.runconf.views.partials.get_runconf_service",
        side_effect=lambda: _Service(CATALOGUE),
    )


def _button(content: str, button_id: str) -> str:
    """Return the opening tag attributes of the button with ``button_id``."""
    return content.split(f'id="{button_id}"', 1)[1].split(">", 1)[0]


class TestConfigurationSelectionView(LoginRequiredTest):
    """Test the configuration selection partial view."""

    endpoint = reverse("runconf:configuration_selection")

    def test_renders_partial(self, auth_client: Client) -> None:
        """Render only the selection, which replaces itself on each request."""
        response = auth_client.get(self.endpoint)
        assert response.status_code == HTTPStatus.OK
        assertTemplateUsed(response, "runconf/partials/configuration_selection.html")
        content = response.content.decode()
        assert content.lstrip().startswith('<div id="configuration-selection"')
        assert "<html" not in content

    def test_context_data(self, auth_client: Client) -> None:
        """Provide the dropdowns, with no session or configuration selected yet."""
        response = auth_client.get(self.endpoint)
        context = response.context
        assert "daq_versions" in context
        assert "sessions" in context
        assert "selected_config" in context
        assert len(context["daq_versions"]) > 0
        assert context["sessions"] == []
        assert context["selected_config"] is None

    def test_initial_panels(self, auth_client: Client) -> None:
        """Show empty panels and require a version before enabling sessions."""
        response = auth_client.get(self.endpoint)
        assertContains(response, "Loaded Configuration")
        assertContains(response, "Configuration Editor")
        assertContains(response, "No configuration loaded")
        assertContains(response, "Select a configuration to view its tree.")
        assert 'id="configuration-tree"' not in response.content.decode()
        content = response.content.decode()
        session_select = content.split('id="daqSession"', 1)[1].split(">", 1)[0]
        assert "disabled" in session_select
        assert "required" in session_select

    @pytest.mark.parametrize("version", ["v1.0.0"])
    def test_version_selection(self, auth_client: Client, version: str) -> None:
        """Populate version-specific sessions without loading a configuration."""
        response = auth_client.get(self.endpoint, {"daq_version": version})
        assert response.context["selected_version"] == version
        assert response.context["sessions"]
        assert response.context["selected_session"] == ""
        assert response.context["selected_config"] is None
        content = response.content.decode()
        session_select = content.split('id="daqSession"', 1)[1].split(">", 1)[0]
        assert "disabled" not in session_select
        assertContains(response, "No configuration loaded")
        assert response.context["sessions"] == CATALOGUE["sessions"][version]
        assertContains(response, '<option value="second-session"')

    @pytest.mark.parametrize(
        ("selection", "error"),
        [
            ({"session": "first-session"}, "Select a DAQ version before selecting a session."),
            ({"daq_version": "invalid"}, "Select an available DAQ version."),
            (
                {"daq_version": "invalid", "session": "first-session"},
                "Select an available DAQ version.",
            ),
            (
                {"daq_version": "v1.0.0", "session": json.dumps(["x.data.xml", "first-session"])},
                "Select an available session for this DAQ version.",
            ),
            (
                {"daq_version": "v1.0.0", "session": "invalid"},
                "Select an available session for this DAQ version.",
            ),
        ],
    )
    def test_invalid_selection(
        self, auth_client: Client, selection: dict[str, str], error: str
    ) -> None:
        """Reject invalid selections explicitly without showing stale metadata."""
        response = auth_client.get(self.endpoint, selection)
        assert response.context["selected_config"] is None
        assert response.context["selected_session"] == ""
        assertContains(response, error)
        assertContains(response, "No configuration loaded")

    def test_clearing_session(self, auth_client: Client) -> None:
        """Clear loaded details when the session placeholder is selected."""
        response = auth_client.get(self.endpoint, {"daq_version": "v1.0.0", "session": ""})
        assert response.context["selected_config"] is None
        assert response.context["selection_error"] == ""
        assertContains(response, "No configuration loaded")

    def test_load_selection(self, auth_client: Client) -> None:
        """Open the selected session, and show its configuration tree as JSON read-only."""
        response = auth_client.get(self.endpoint, SELECTION)
        assert response.context["selected_session"] == "second-session"
        assertContains(response, '<th scope="row">Apparatus</th>')
        assertContains(response, "<td>np02</td>")
        assertContains(response, "/mock/prod-configs/second-session.data.xml", count=1)
        assertContains(
            response, "/mock/working-copies/second-session.data.xml", count=2
        )  # card and create modal
        assertContains(response, "<td>second-session</td>")
        textarea = response.content.decode().split('id="configuration-tree"', 1)[1]
        assert "readonly" in textarea.split(">", 1)[0]
        tree = textarea.split(">", 1)[1].split("</textarea>", 1)[0]
        assert json.loads(html.unescape(tree))[-1]["children"][0]["label"] == XSS_LABEL
        assert "&quot;label&quot;: &quot;second-root-segment@Segment&quot;" in tree
        assert "&quot;state&quot;: &quot;EXCLUDED&quot;" in tree
        assert "café&lt;/textarea&gt;&lt;script&gt;" in tree
        assert "alert(" not in response.content.decode().replace(tree, "")

    def test_missing_apparatus(self, auth_client: Client, service) -> None:
        """Say when no apparatus is reported."""
        service.side_effect = lambda: _Service({**CATALOGUE, "apparatus": ""})
        response = auth_client.get(self.endpoint, SELECTION)
        assertContains(response, "<td>Not set</td>")

    def test_options_disabled_without_config(self, auth_client: Client) -> None:
        """Only Help is usable until a configuration is loaded."""
        content = auth_client.get(self.endpoint, {"daq_version": "v1.0.0"}).content.decode()
        assert "disabled" in _button(content, "create-run-config")
        assert "disabled" in _button(content, "reset")
        assert "disabled" not in _button(content, "help")

    def test_options_enabled_with_config(self, auth_client: Client) -> None:
        """Create and Reset become usable once a configuration is loaded."""
        response = auth_client.get(self.endpoint, SELECTION)
        content = response.content.decode()
        for button_id in ("create-run-config", "help", "reset"):
            assert "disabled" not in _button(content, button_id)

    def test_create_modal(self, auth_client: Client) -> None:
        """Confirm creating from the loaded working copy, showing the result in place."""
        content = auth_client.get(self.endpoint, SELECTION).content.decode()
        assert 'id="createConfigModal"' in content
        assert "/mock/working-copies/second-session.data.xml" in content
        confirm = _button(content, "confirm-create-run-config")
        assert f'hx-post="{reverse("runconf:create_config")}"' in confirm
        assert 'hx-target="#create-config-result"' in confirm
        assert "X-CSRFToken" in confirm

    def test_no_create_modal_without_config(self, auth_client: Client) -> None:
        """Leave out the create modal until a configuration is loaded."""
        response = auth_client.get(self.endpoint, {"daq_version": "v1.0.0"})
        assertNotContains(response, 'id="createConfigModal"')

    def test_reset_reloads_selection(self, auth_client: Client) -> None:
        """Reset re-requests the selection with the current version and session."""
        content = auth_client.get(self.endpoint, SELECTION).content.decode()
        reset = _button(content, "reset")
        assert f'hx-get="{self.endpoint}"' in reset
        assert 'hx-include="#daqVersion, #daqSession"' in reset


class TestCreateConfigView(LoginRequiredTest):
    """Test the run configuration creation view."""

    endpoint = reverse("runconf:create_config")

    def test_get_not_allowed(self, auth_client: Client) -> None:
        """Only POST creates a run configuration."""
        response = auth_client.get(self.endpoint, SELECTION)
        assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED

    def test_create(self, auth_client: Client) -> None:
        """Create from the opened configuration and show the result in the modal."""
        response = auth_client.post(self.endpoint, SELECTION)
        assertTemplateUsed(response, "runconf/partials/create_result.html")
        path = "/mock/run-configs/second_20260101T000000.data.xml"
        assert response.context["created_config"] == {
            "path": path,
            "drunc_command": (
                f"drunc-unified-shell ssh-standalone {path} second-session mock-session"
            ),
        }
        assertContains(response, path)
        assertContains(response, "drunc-unified-shell ssh-standalone")

    def test_create_failed(self, auth_client: Client, mocker) -> None:
        """Show the server's message when it fails to create the configuration."""
        mocker.patch.object(
            MockRunconfService,
            "runconf_command",
            return_value={
                "response": {"outcome": "FAIL"},
                "command": "CREATE_QUIT",
            },
        )
        response = auth_client.post(self.endpoint, SELECTION)
        assertContains(response, "Failed to create the run configuration.")
        assert "created_config" not in response.context

    @pytest.mark.parametrize(
        ("selection", "error"),
        [
            ({}, "Select a configuration before creating a run configuration."),
            ({"daq_version": "v1.0.0"}, "Select a configuration before creating"),
            ({"daq_version": "invalid"}, "Select an available DAQ version."),
            (
                {"daq_version": "v1.0.0", "session": "invalid"},
                "Select an available session for this DAQ version.",
            ),
        ],
    )
    def test_invalid_selection(
        self, auth_client: Client, selection: dict[str, str], error: str
    ) -> None:
        """Refuse to create without a valid loaded configuration."""
        response = auth_client.post(self.endpoint, selection)
        assertContains(response, error)
