"""View functions for runconf pages."""

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render


@login_required
def config_view(request: HttpRequest) -> HttpResponse:
    """View that renders the configuration editor page, which loads its contents with htmx."""
    return render(request=request, template_name="runconf/config_view.html")
