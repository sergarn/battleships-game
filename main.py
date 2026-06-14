"""
main.py — Entry point for Морський Бій (Battleship).

Run this file to start the game:

    python main.py

No command-line arguments are required.  All configuration lives in
config.py.  The application uses a standard Tkinter main-loop so it
works on Windows, macOS, and Linux without additional dependencies.
"""

from ui import App


def main() -> None:
    """Create and launch the application."""
    app = App()
    app.run()


if __name__ == "__main__":
    main()
