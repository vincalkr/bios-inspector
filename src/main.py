#!/usr/bin/env python3
"""Punto di avvio di BIOS Inspector.

  python3 src/main.py              app desktop
  python3 src/main.py --cli ...    riga di comando (vedi --cli --help)
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--cli':
        del sys.argv[1]
        from cli import main as cli_main
        return cli_main()
    from gui.app import main as gui_main
    return gui_main()


if __name__ == '__main__':
    sys.exit(main())
