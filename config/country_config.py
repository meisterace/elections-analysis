from enum import Enum


class Country(Enum):
    GHANA = "GHANA"
    # Add more countries as needed


# Country-specific configuration
COUNTRY_CONFIG = {

    Country.GHANA: {
        "div_one_title": "region",
        "div_two_title": "constituency",
        "div_three_title": "electoral area",
        "div_three_exists": True,
        "register_years": ["2020", "2024"]
    }
    # Add configurations for other countries
}
