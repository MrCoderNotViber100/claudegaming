import os
import sys
import tempfile

# Headless pygame for the whole test-suite.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
# never write to the saves of whoever runs the tests
os.environ["DRAGONSPIRE_HOME"] = tempfile.mkdtemp(prefix="dragonspire-tests-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
