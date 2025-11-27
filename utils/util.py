import time
from pathlib import Path
from typing import Union
from config.country_config import Country, COUNTRY_CONFIG
from core.exceptions import InvalidParameterValue

last_timestamp = 0
counter = 0


def find_project_root(marker='api.finder'):
    """
    Finds the absolute path of the root folder of a Python project, including the marker.
    :param marker: A file or directory that indicates the project root (e.g., '.git', 'pyproject.toml').
    :return: The absolute path to the project root directory, including the marker.
    """
    # Start from the directory of the current script
    current_dir = Path(__file__).resolve().parent

    # Traverse up the directory tree
    while True:
        # Check if the marker exists in the current directory
        marker_path = current_dir / marker
        if marker_path.exists():
            return marker_path  # Return the path including the marker

        # Move up to the parent directory
        parent_dir = current_dir.parent

        # Stop if we've reached the filesystem root
        if parent_dir == current_dir:
            raise FileNotFoundError(f"Could not find project root with marker '{marker}'.")

        # Update the current directory
        current_dir = parent_dir


def get_country_config(country: Union[Country, str]) -> dict:
    """
    Returns the configuration for a given country.

    The function accepts either a Country enum member or a string.
    If a string is provided, it is converted to the corresponding Country enum member
    (case-insensitive). If the country is not found in the configuration, an empty
    dictionary is returned.
    """
    # Convert string input to a Country enum
    if isinstance(country, str):
        try:
            # Convert the string to uppercase and then to the enum member by name
            country = Country[country.upper()]
        except KeyError:
            raise InvalidParameterValue(parameter_name='country', parameter_value=country)

    # Return the configuration if available, else an empty dictionary
    return COUNTRY_CONFIG.get(country, {})


def unique_timestamp():
    global last_timestamp, counter
    timestamp = int(time.time() * 1000)  # Convert to milliseconds
    if timestamp == last_timestamp:
        counter += 1
    else:
        counter = 0
    last_timestamp = timestamp
    return f"{timestamp}_{counter}"
