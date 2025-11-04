from __future__ import annotations

from typing import List

from app.utils.settings_manager import get_setting, set_setting

_CUSTOM_PROJECTS_KEY = "custom_project_names"


def get_custom_projects() -> List[str]:
    """Return a list of custom project names stored in settings."""
    projects = get_setting(_CUSTOM_PROJECTS_KEY, []) or []
    # Ensure we only work with strings and strip whitespace
    cleaned_projects = []
    for name in projects:
        if isinstance(name, str):
            stripped = name.strip()
            if stripped and stripped not in cleaned_projects:
                cleaned_projects.append(stripped)
    if cleaned_projects != projects:
        set_setting(_CUSTOM_PROJECTS_KEY, cleaned_projects)
    return cleaned_projects


def save_custom_projects(project_names: List[str]) -> None:
    """Persist the provided list of project names into settings."""
    unique_names: List[str] = []
    for name in project_names:
        if not isinstance(name, str):
            continue
        stripped = name.strip()
        if stripped and stripped not in unique_names:
            unique_names.append(stripped)
    set_setting(_CUSTOM_PROJECTS_KEY, unique_names)


def add_custom_project(project_name: str) -> bool:
    """Add a custom project name if it does not already exist. Returns True if added."""
    stripped = project_name.strip()
    if not stripped:
        return False
    projects = get_custom_projects()
    if any(name.lower() == stripped.lower() for name in projects):
        return False
    projects.append(stripped)
    save_custom_projects(projects)
    return True


def remove_custom_project(project_name: str) -> None:
    """Remove a custom project name if it exists."""
    stripped = project_name.strip()
    if not stripped:
        return
    projects = get_custom_projects()
    updated = [name for name in projects if name.lower() != stripped.lower()]
    if len(updated) != len(projects):
        save_custom_projects(updated)


def rename_custom_project(old_name: str, new_name: str) -> None:
    """Rename a project if it exists in the custom project list."""
    stripped_old = old_name.strip()
    stripped_new = new_name.strip()
    if not stripped_old or not stripped_new:
        return
    projects = get_custom_projects()
    if not any(name.lower() == stripped_old.lower() for name in projects):
        return
    # Remove any existing entries matching the new name to prevent duplicates
    projects = [name for name in projects if name.lower() not in {stripped_old.lower(), stripped_new.lower()}]
    projects.append(stripped_new)
    save_custom_projects(projects)
