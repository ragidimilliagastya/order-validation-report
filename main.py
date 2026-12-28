"""Compatibility launcher; prefer the installed order-report command."""
from order_validation.main import main

if __name__ == "__main__":
    raise SystemExit(main())
