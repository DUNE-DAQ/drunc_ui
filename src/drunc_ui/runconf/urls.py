"""URL configuration for runconf app."""

from django.urls import include, path

from drunc_ui.runconf.views import pages, partials

app_name = "runconf"

partial_urlpatterns = [
    path(
        "configuration_selection/",
        partials.configuration_selection,
        name="configuration_selection",
    ),
    path("create_config/", partials.create_config, name="create_config"),
]

urlpatterns = [
    path("", pages.config_view, name="config_view"),
    path("partials/", include(partial_urlpatterns)),
]
