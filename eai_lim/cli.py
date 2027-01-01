"""Unified CLI. Existing module entrypoints remain supported."""
import importlib
import sys
from . import __version__

COMMANDS={"crosscheck":"eai_lim.crosscheck","observe":"eai_lim.observe","route":"eai_lim.route","review":"eai_lim.review","demo":"eai_lim.demo","vector":"lim_vector","coordinates":"coordinate_index","semantics":"semantic_adapter",
          "suggest":"minilm_suggest","ingest":"ingestion","project":"eai_lim.project"}

def main():
    args=sys.argv[1:]
    if args in (["--version"],["version"]):
        print(__version__);return 0
    if not args or args[0] in ("-h","--help"):
        print("eai-lim "+__version__+"\nCommands: crosscheck, observe, route, demo, review, project, vector, coordinates, semantics, suggest, ingest\nUse <command> --help for options.")
        return 0
    if args[0] not in COMMANDS:
        print("Unknown command. Use eai-lim --help.",file=sys.stderr);return 2
    original=sys.argv
    try:
        sys.argv=[original[0]+" "+args[0],*args[1:]]
        importlib.import_module(COMMANDS[args[0]]).main()
    finally:sys.argv=original
    return 0
