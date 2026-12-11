"""Compatibility entry point for the Project Zomboid Qt client."""

from modes.zomboid.client_qt import main
from mc_client.ssh import send_action, ssh_args


__all__ = ["send_action", "ssh_args", "main"]


if __name__ == "__main__":
    raise SystemExit(main())
