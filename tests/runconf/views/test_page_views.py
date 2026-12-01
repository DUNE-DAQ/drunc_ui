"""Tests for runconf page views."""

from http import HTTPStatus

from django.test import Client
from django.urls import reverse
from pytest_django.asserts import assertRedirects, assertTemplateUsed

from ...utils import LoginRequiredTest


class TestConfigView(LoginRequiredTest):
    """Test the configuration editor page."""

    endpoint = reverse("runconf:config_view")

    def test_config_view_authenticated_user(self, auth_client: Client) -> None:
        """Test that authenticated user can access config view."""
        response = auth_client.get(self.endpoint)
        assert response.status_code == HTTPStatus.OK

    def test_config_view_unauthenticated_user(self, client: Client) -> None:
        """Test that an unauthenticated user is redirected to the login page."""
        response = client.get(self.endpoint)
        assertRedirects(response, reverse("main:login") + f"?next={self.endpoint}")

    def test_config_view_uses_correct_template(self, auth_client: Client) -> None:
        """Test that config view uses the correct template."""
        response = auth_client.get(self.endpoint)
        assertTemplateUsed(response, "runconf/config_view.html")

    def test_loads_selection(self, auth_client: Client) -> None:
        """Load the configuration selection partial once the page has loaded."""
        content = auth_client.get(self.endpoint).content.decode()
        selection = content.split('id="configuration-selection"', 1)[1].split(">", 1)[0]
        assert f'hx-get="{reverse("runconf:configuration_selection")}"' in selection
        assert 'hx-trigger="load"' in selection

    def test_modals_rendered(self, auth_client: Client) -> None:
        """Render the help modal and the create confirmation modal."""
        content = auth_client.get(self.endpoint).content.decode()
        assert 'id="createConfigModal"' in content
        assert 'id="helpModal"' in content
        assert "Welcome to the Run Configuration Editor" in content
        confirm = content.split('id="confirm-create-run-config"', 1)[1].split(">", 1)[0]
        assert f'hx-post="{reverse("runconf:create_config")}"' in confirm
        assert 'hx-target="#configuration-selection"' in confirm
        assert "X-CSRFToken" in confirm
