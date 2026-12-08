"""Expire legacy phone-follow-up data while the retention window is open."""
import os

from modules.followup_retention import purge_expired


if __name__ == "__main__":
    database = os.environ.get(
        "MINDMITRA_DB",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "screening.db"),
    )
    purge_expired(database)
    print("Expired follow-up data purged.")
