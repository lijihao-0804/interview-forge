"""Single source of truth for generated static asset cache versions."""

# Increment this value whenever generated pages reference changed CSS/JS.
# The service worker has its own JavaScript constant because it cannot import
# Python, but the two values intentionally share the same release date.
ASSET_VERSION = "20261112-guest-python"
INTERACTION_VERSION = "20261212-mobile-layout"
SITE_CSS_VERSION = INTERACTION_VERSION
LIBRARY_CSS_VERSION = INTERACTION_VERSION
LIBRARY_DIAGRAM_CSS_VERSION = LIBRARY_CSS_VERSION + "-compact-diagrams"
SOLUTION_PROGRESS_VERSION = "20261118-reader-progress"
SITE_JS_VERSION = "20261222-frame-source"
DELIVERED_ASSET_VERSIONS = {
    "workspace-layout.css": INTERACTION_VERSION,
    "teaching-surface.css": INTERACTION_VERSION,
    "ui.js": INTERACTION_VERSION,
    "site.css": SITE_CSS_VERSION,
    "library.css": LIBRARY_CSS_VERSION,
    "site.js": SITE_JS_VERSION,
    "solution-progress.js": SOLUTION_PROGRESS_VERSION,
    "auth-widget.js": "12",
    "feedback-widget.js": "8",
    "theme-toggle.js": "4",
    "guest-auth.js": "3",
    "coach-math.js": "1",
    "ai-assistant.js": "39",
    "ai-assistant.css": "17",
    "ai-launcher.js": "9",
    "ai-launcher.css": "7",
    "ai-page-context.js": "5",
    "shelf-filters.js": "3",
}
SERVICE_WORKER_VERSION = "hot100-v58-20261212-mobile-layout"


def library_style_version(previous: str) -> str:
    """Keep diagram chapters on their independently updatable stylesheet URL."""
    if previous.endswith("-compact-diagrams"):
        return LIBRARY_DIAGRAM_CSS_VERSION
    return LIBRARY_CSS_VERSION
