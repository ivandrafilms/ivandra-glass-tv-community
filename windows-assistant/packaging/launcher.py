"""Punto de entrada del ejecutable (imports absolutos para PyInstaller)."""

import sys

if len(sys.argv) > 1 and sys.argv[1] == "--cli":
    from ivandra_assistant.cli import main as cli_main

    sys.exit(cli_main(sys.argv[2:]))

from ivandra_assistant.gui.app import main

sys.exit(main())
