"""Run the prospective Ghost survey-design study."""
import argparse

from canopy.ghost import load_ghost_config
from . import run


def main() -> None:
    """Load the public Ghost configuration and write the design advice artifact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    run(load_ghost_config(args.config))


if __name__ == '__main__':
    main()
