"""Full Deep Agent run with the model set in .env; results land in workspace/runs/<run id>/."""
from _report import print_report

from deck_generator.agent import generate

if __name__ == "__main__":
    print_report(generate())
