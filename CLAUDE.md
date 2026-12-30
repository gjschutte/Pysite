# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Example Django 4.2 site for logging hiking routes: routes with optional GPX tracks, plus comments/scores and photos per hike. UI text is a mix of English and Dutch.

## Commands

Dependencies are managed with uv (`pyproject.toml` and `uv.lock` at the repo root); `manage.py` is one level down in `Pysite/`. From the repo root:

```bash
uv sync                         # create/update .venv from uv.lock
uv add <package>                # add a dependency
cd Pysite                       # all manage.py commands run from here
uv run python manage.py migrate
uv run python manage.py runserver
uv run python manage.py test    # all tests
uv run python manage.py test route.tests.RouteTests.test_create_route   # single test
```

No linter or formatter is configured.

## Architecture

`Pysite/Pysite/` is the project package (settings, root URLconf) and `Pysite/route/` is the only app. `db.sqlite3` and `media/` (uploads) live next to `manage.py` and are gitignored. `Province` and `Type` rows have no UI outside the admin, and creating a route through the form requires one of each.

- **URLs**: `/` redirects permanently to `/route/`, where `route.urls` is mounted. Most of its patterns start with `route/` themselves, so real paths look like `/route/route/<pk>`. Always use `reverse()` / `{% url %}`.
- **Route list**: one view, `RouteListByTypeView`, serves every list. `sel` selects the filter: 1 = all (`pk` ignored, pass 0), 2 = by type, 3 = by province.
- **Route photos in lists**: the index and list views pass querysets through `get_route_info()`, which returns a plain list of routes with a `photo` attribute set to an image or the string `"No pic"`; templates compare against that string.
- **Maps**: `RouteDetailView` and `RouteMapAll` each parse the GPX files on every request and build a `folium.Figure`. Templates embed it in three parts: `map.header.render` in the `header` block, `map.html.render` in the content, and `map.script.render` inside a `<script>`. The detail view leaves `map` out of the context when there is no GPX file or it has no track points. `RouteMapAll` picks line colours by hardcoded `Type` names ("Trage Tocht", "Klompenpad"), and `routemap.html` repeats them as a legend.
- **Create views**: function-based and `@login_required`; `author` (and `route` for comments/photos) is set in the view, not exposed in the form.
- **Templates**: app templates are in `route/templates/`, extending `base_generic.html`; login/logout/password-reset templates are in the project-level `Pysite/templates/registration/`. `includes/bs_form.html` renders a form with Bootstrap classes and validation states via `widget_tweaks`.

## Gotchas

- `RoutePhoto.save()` resizes the saved file in place when its height exceeds 700px.
- Logout is a plain GET link, which Django 5 no longer supports; this matters if the `<5.0` pin is lifted.
- Tests that upload files must override `MEDIA_ROOT`, as `RouteTests.setUp` does, to keep them out of the real `media/` folder.
