import sys

from .cli import main

# Prompts are multilingual; Windows consoles default to a legacy code page.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.exit(main())
