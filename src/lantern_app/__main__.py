"""`python -m lantern_app`: everything a host needs to do at start, in one command.

Sets up the database, loads the figures in this copy, makes the first admin if there is none, then serves the site.
"""
import sys

from . import database, server


def main():
    if database.main():
        return 1
    try:
        database.first_admin()
    except database.LoadError as e:
        print(e)
        return 1
    return server.serve()


if __name__ == "__main__":
    sys.exit(main())
