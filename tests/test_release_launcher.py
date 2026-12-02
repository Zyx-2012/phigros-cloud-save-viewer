"""Offline release launcher decisions, without installing a browser."""

from unittest.mock import Mock

from scripts import launch


def test_edge_preferred_when_present(tmp_path, monkeypatch):
    edge = tmp_path / "Microsoft/Edge/Application/msedge.exe"
    edge.parent.mkdir(parents=True)
    edge.touch()
    monkeypatch.setenv("PROGRAMFILES(X86)", str(tmp_path))
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path / "empty"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "empty"))
    assert launch.edge_available()
    install = Mock()
    assert launch.ensure_browser(install=install) == "msedge"
    install.assert_not_called()


def test_missing_edge_installs_chromium(monkeypatch):
    monkeypatch.setattr(launch, "edge_available", lambda: False)
    install = Mock(return_value=True)
    assert launch.ensure_browser(install=install) == "chromium"
    install.assert_called_once()


def test_failed_browser_install_does_not_claim_success(monkeypatch):
    monkeypatch.setattr(launch, "edge_available", lambda: False)
    assert launch.ensure_browser(install=lambda: False) is None


def test_browser_environment_options(monkeypatch):
    from phi_local.reports import browser_launch_options

    monkeypatch.delenv("PHI_BROWSER_CHANNEL", raising=False)
    assert browser_launch_options() == {"channel": "msedge", "headless": True}
    monkeypatch.setenv("PHI_BROWSER_CHANNEL", "chromium")
    assert browser_launch_options() == {"headless": True}
    monkeypatch.setenv("PHI_BROWSER_CHANNEL", "unexpected")
    assert browser_launch_options() == {"channel": "msedge", "headless": True}
