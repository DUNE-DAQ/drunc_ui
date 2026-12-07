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
]

urlpatterns = [
    path("", pages.config_view, name="config_view"),
    path("partials/", include(partial_urlpatterns)),
]
