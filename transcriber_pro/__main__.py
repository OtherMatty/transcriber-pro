"""Allow `python -m transcriber_pro` as well as the `transcriber-pro` command."""

from transcriber_pro.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
